# -*- coding: utf-8 -*-
"""
AI 助手「联网检索层」——把公开网页信息补充进 RAG

为什么这样设计
--------------
1. 零新增 pip 依赖：只用 urllib / json / xml.etree / re / threading，
   迁移到实验室服务器不需要重新 pip install。
2. 默认开箱即用：内置免 Key 的必应 RSS 搜索（国内可访问，返回中文摘要），
   RSS 偶发空结果时自动改用必应网页解析，最后再试中文维基百科。
   也支持配置 Bocha（国内）/ Tavily / Serper 的搜索 API Key 提升稳定性。
3. 绝不拖垮对话：全局时间预算 + 单次短超时 + 查询级缓存 + 失败静默降级。
   外网不通时 AI 仍会用「本系统知识 + 自身常识」正常作答。
4. 不伪装：没检索到就如实告诉前端「本次未取到网络信息」，绝不编造网页来源。

对外接口（ai_chat.py 使用）
--------------------------
  web_enabled()         -> bool   是否开启联网
  web_key_configured()  -> bool   是否配置了搜索 API Key
  should_search(q)      -> bool   本次提问是否需要联网
  retrieve(q)           -> {"context", "sources", "meta"}
  empty_result(reason)  -> 空的 retrieve 结果
"""

import html as html_lib
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from django.conf import settings

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


def _setting(name, default):
    return getattr(settings, name, default)


def web_enabled():
    return bool(_setting("AI_WEB_ENABLED", True))


def get_web_key():
    """搜索 API Key：环境变量优先于 settings.py，方便部署时不把 Key 写进代码。"""
    key = os.environ.get("AI_WEB_SEARCH_API_KEY", "").strip()
    if key:
        return key
    return str(_setting("AI_WEB_SEARCH_API_KEY", "")).strip()


def web_key_configured():
    return bool(get_web_key())


# =====================================================================
# 触发判断与检索词构造
# =====================================================================
_TOUR_WORDS = (
    "旅游", "旅行", "攻略", "景点", "路线", "线路", "行程", "门票", "天气",
    "签证", "住宿", "交通", "度假", "游玩", "自由行", "自驾", "季节", "日游",
    "去哪", "好玩", "穿搭", "美食", "海岛", "古镇",
)
_FRESH_WORDS = (
    "最新", "今年", "近期", "现在", "网上", "新闻", "天气", "门票", "开放时间",
    "价格", "政策", "签证", "高铁", "航班", "注意事项", "实时", "几月", "几月份",
)
_SYSTEM_WORDS = (
    "系统", "功能", "怎么用", "如何使用", "登录", "注册", "密码", "个人中心",
    "后台", "词云", "知识图谱", "预约流程", "页面",
)


def should_search(question):
    """只问「本系统怎么用」或纯打招呼时不必联网，省时间也避免无关信息干扰。"""
    if not web_enabled():
        return False
    q = (question or "").strip()
    if len(q) < 4:
        return False
    if (any(w in q for w in _SYSTEM_WORDS)
            and not any(w in q for w in _TOUR_WORDS + _FRESH_WORDS)):
        return False
    return True


# 常见旅游目的地：用来把「请问首次去云南要注意什么」收敛成「云南旅游攻略」。
# 实测必应 RSS 对「地名+旅游攻略」这种紧凑搜索串召回最好，整句提问反而会返回
# 百科/政府首页和汉语词典。可用 settings.AI_WEB_DESTINATIONS 追加本系统自有目的地。
_DESTINATIONS = (
    "云南", "大理", "丽江", "昆明", "西双版纳", "香格里拉", "泸沽湖", "三亚", "海口",
    "海南", "厦门", "鼓浪屿", "桂林", "阳朔", "北海", "张家界", "凤凰古城", "九寨沟",
    "成都", "重庆", "西安", "北京", "上海", "杭州", "苏州", "南京", "青岛", "大连",
    "威海", "西藏", "拉萨", "新疆", "喀纳斯", "伊犁", "青海", "青海湖", "敦煌",
    "呼伦贝尔", "贵州", "贵阳", "荔波", "长沙", "武汉", "洛阳", "泰山", "平遥",
    "黄山", "宏村", "婺源", "庐山", "武夷山", "广州", "深圳", "珠海", "乌镇",
    "千岛湖", "稻城亚丁", "峨眉山", "乐山", "普吉岛", "清迈", "曼谷", "东京",
    "京都", "大阪", "首尔", "济州岛", "新加坡", "巴厘岛", "芽庄", "吴哥窟",
    "巴黎", "瑞士", "马尔代夫",
)
_FOCUS_WORDS = (
    "天气", "穿搭", "注意事项", "门票", "交通", "美食", "住宿", "签证", "亲子",
    "自驾", "避坑", "季节", "几月", "行程", "景点", "路线", "价格",
)
_RELEVANCE_WORDS = (
    "攻略", "旅游", "旅行", "景点", "行程", "路线", "线路", "游玩", "自由行",
    "注意事项", "天气", "穿搭", "门票", "美食", "住宿", "交通", "几月", "季节",
    "推荐", "打卡", "避坑", "玩法",
)
# 这些站点对「怎么玩」帮助很小，候选充足时优先剔除
_LOW_VALUE_SITES = (
    "baike.baidu.com", ".gov.cn", "zdic.net", "hanyuguoxue.com", "hgcha.com",
    "dictionary.cambridge.org", "music.163.com",
)


def _destinations():
    extra = _setting("AI_WEB_DESTINATIONS", "")
    if isinstance(extra, (list, tuple)):
        return tuple(_DESTINATIONS) + tuple(str(x) for x in extra)
    if isinstance(extra, str) and extra.strip():
        return tuple(_DESTINATIONS) + tuple(
            x.strip() for x in extra.replace("，", ",").split(",") if x.strip()
        )
    return _DESTINATIONS


def _find_destination(q):
    found = ""
    for d in _destinations():
        if len(d) >= 2 and d in q and len(d) > len(found):
            found = d
    return found


def _focus_of(q):
    return [w for w in _FOCUS_WORDS if w in q]


def _build_query(question):
    """
    返回 (检索词, 关注点列表)。

    关键经验：必应 RSS 遇到长句会走「实体首页」逻辑，返回百科/政府/词典；
    只有「地名+旅游攻略」这类紧凑串才稳定返回真实攻略网页。
    因此这里不再把整句丢给搜索引擎，只抽地名 + 固定模板，
    再用 -site: 把百科、政府、词典站排除掉。
    """
    q = re.sub(r"\s+", " ", (question or "").strip())
    dest = _find_destination(q)
    if dest:
        main = dest + "旅游攻略"
    elif any(w in q for w in ("路线", "线路", "行程", "日游", "推荐", "去哪", "安排", "三日", "两天")):
        main = "旅游路线推荐 攻略"
    else:
        main = "旅游攻略 实用建议"

    excluded = str(_setting(
        "AI_WEB_EXCLUDE_SITES",
        "baike.baidu.com,gov.cn,zdic.net,hanyuguoxue.com,dictionary.cambridge.org",
    ))
    neg = " ".join("-site:" + s.strip()
                   for s in excluded.replace("，", ",").split(",") if s.strip())
    return (main + (" " + neg if neg else "")).strip()[:140], _focus_of(q)


def _clean(text, limit=240):
    text = html_lib.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\[\d+\]", "", text)           # 去掉百科正文里的 [292] 引用标记
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def _low_value(item):
    text = (item.get("url", "") + " " + item.get("site", "")).lower()
    return any(s in text for s in _LOW_VALUE_SITES)


def _relevance(item, focus=()):
    text = item.get("title", "") + " " + item.get("snippet", "")
    score = sum(1 for w in _RELEVANCE_WORDS if w in text)
    score += 2 * sum(1 for w in focus if w in text)   # 问天气就优先留讲天气的网页
    return score


def _site_of(url):
    try:
        host = urllib.parse.urlparse(url).netloc.lower()
        return (host[4:] if host.startswith("www.") else host)[:40]
    except Exception:
        return ""


# =====================================================================
# HTTP / 时间预算 / 缓存
# =====================================================================
class _Budget:
    """一次检索的总时间预算，避免多个源串行失败时把对话拖到十几秒。"""

    def __init__(self, total):
        self.end = time.time() + max(1.0, float(total))
        self.per = max(1.0, float(_setting("AI_WEB_TIMEOUT", 6)))

    def left(self):
        rest = self.end - time.time()
        if rest <= 0.3:
            raise TimeoutError("web search time budget exhausted")
        return min(self.per, rest)


def _http(url, budget, data=None, headers=None):
    hdr = {"User-Agent": _UA, "Accept-Language": "zh-CN,zh;q=0.9"}
    if headers:
        hdr.update(headers)
    payload = None
    if data is not None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        hdr.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(
        url, data=payload, headers=hdr,
        method="POST" if payload is not None else "GET",
    )
    with urllib.request.urlopen(req, timeout=budget.left()) as resp:
        return resp.read(300 * 1024)          # 限制响应体积，防止异常页面吃内存


_CACHE = {}
_CACHE_LOCK = threading.Lock()


def _cache_get(key):
    with _CACHE_LOCK:
        hit = _CACHE.get(key)
    if hit and (time.time() - hit[0]) < hit[1]:
        return hit[2]
    return None


def _cache_put(key, value, ttl):
    with _CACHE_LOCK:
        if len(_CACHE) > 200:
            _CACHE.clear()
        _CACHE[key] = (time.time(), ttl, value)


# =====================================================================
# 各检索源
# =====================================================================
def _collect_json_items(node, out, depth=0):
    """宽松解析：Bocha / Tavily / Serper 的响应结构不同，递归找含 url+title 的对象。"""
    if depth > 8 or len(out) >= 12:
        return
    if isinstance(node, dict):
        url = node.get("url") or node.get("link") or node.get("href")
        title = node.get("title") or node.get("name") or node.get("headline")
        if (isinstance(url, str) and url.startswith(("http://", "https://"))
                and isinstance(title, str) and title.strip()):
            snippet = (node.get("content") or node.get("snippet")
                       or node.get("summary") or node.get("description") or "")
            out.append({
                "title": _clean(title, 90),
                "url": url.strip(),
                "snippet": _clean(snippet, 240),
                "site": _clean(node.get("siteName") or node.get("source") or "", 30)
                        or _site_of(url),
            })
            return
        for v in node.values():
            _collect_json_items(v, out, depth + 1)
    elif isinstance(node, list):
        for v in node:
            _collect_json_items(v, out, depth + 1)


def _json_provider(url, body, headers, budget, top_k):
    raw = _http(url, budget, data=body, headers=headers)
    data = json.loads(raw.decode("utf-8", "replace"))
    out = []
    _collect_json_items(data, out)
    return out[:top_k]


def _search_bocha(query, key, top_k, budget):
    """博查 AI 搜索（国内可访问，有免费额度）。"""
    return _json_provider(
        "https://api.bochaai.com/v1/web-search",
        {"query": query, "count": top_k, "summary": True, "freshness": "noLimit"},
        {"Authorization": "Bearer " + key},
        budget, top_k,
    )


def _search_tavily(query, key, top_k, budget):
    return _json_provider(
        "https://api.tavily.com/search",
        {"api_key": key, "query": query, "topic": "general",
         "search_depth": "basic", "max_results": top_k},
        {}, budget, top_k,
    )


def _search_serper(query, key, top_k, budget):
    return _json_provider(
        "https://google.serper.dev/search",
        {"q": query, "gl": "cn", "hl": "zh-cn", "num": top_k},
        {"X-API-KEY": key}, budget, top_k,
    )


_KEY_PROVIDERS = {
    "bocha": _search_bocha,
    "tavily": _search_tavily,
    "serper": _search_serper,
}


def _search_bing_rss(query, top_k, budget):
    """免 Key 主源：必应 RSS，返回标准 XML，摘要是中文，质量较好。"""
    enc = urllib.parse.quote(query)
    urls = [
        "https://cn.bing.com/search?format=rss&q=" + enc + "&setlang=zh-CN",
        "https://www.bing.com/search?format=rss&q=" + enc + "&setlang=zh-CN&cc=CN",
    ]
    for u in urls:
        try:
            raw = _http(u, budget,
                        headers={"Accept": "application/rss+xml, application/xml, */*"})
            root = ET.fromstring(raw)
            items = []
            for node in root.findall("./channel/item"):
                link = (node.findtext("link") or "").strip()
                title = _clean(node.findtext("title") or "", 90)
                if not link.startswith("http") or not title:
                    continue
                items.append({
                    "title": title,
                    "url": link,
                    "snippet": _clean(node.findtext("description") or "", 240),
                    "site": _site_of(link),
                })
            if items:
                return items[:top_k]
        except Exception:
            continue
    return []


def _search_bing_html(query, top_k, budget):
    """RSS 偶发返回空 channel 时的兜底：解析必应结果页 b_algo 区块。"""
    url = "https://cn.bing.com/search?q=" + urllib.parse.quote(query) + "&ensearch=0"
    text = _http(url, budget, headers={"Accept": "text/html, */*"}).decode(
        "utf-8", "replace")
    out = []
    for block in re.findall(r'<li\s+class="b_algo"[\s\S]*?</li>', text)[:top_k * 3]:
        m = re.search(r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', block)
        if not m:
            continue
        link, title = m.group(1).strip(), _clean(m.group(2), 90)
        if not link.startswith("http") or not title:
            continue
        p = re.search(r"<p[^>]*>([\s\S]*?)</p>", block)
        out.append({
            "title": title,
            "url": link,
            "snippet": _clean(p.group(1), 240) if p else "",
            "site": _site_of(link),
        })
        if len(out) >= top_k:
            break
    return out


def _search_wikipedia(query, top_k, budget):
    """最后兜底：中文维基百科公开 API（境外网络环境下更可用）。"""
    url = ("https://zh.wikipedia.org/w/api.php?action=query&list=search&srsearch="
           + urllib.parse.quote(query)
           + "&format=json&utf8=1&srlimit=" + str(top_k))
    data = json.loads(_http(url, budget).decode("utf-8", "replace"))
    out = []
    for it in data.get("query", {}).get("search", [])[:top_k]:
        title = _clean(it.get("title"), 90)
        if not title:
            continue
        out.append({
            "title": title,
            "url": "https://zh.wikipedia.org/wiki/"
                   + urllib.parse.quote(title.replace(" ", "_")),
            "snippet": _clean(it.get("snippet"), 240),
            "site": "zh.wikipedia.org",
        })
    return out


def _dedup(items):
    seen, out = set(), []
    for it in items:
        u = it.get("url", "")
        if not u.startswith(("http://", "https://")) or u in seen:
            continue
        if not it.get("title"):
            continue
        seen.add(u)
        out.append(it)
    return out


def _run_search(query, top_k, budget):
    """按配置选源；返回 (items, provider_name)。"""
    provider = str(_setting("AI_WEB_PROVIDER", "auto")).strip().lower()
    if provider == "off":
        return [], "off"

    key = get_web_key()
    # -site: 是必应语法，其他搜索服务不认识，传干净的检索词
    plain = re.split(r"\s+-site:", query)[0].strip()
    if provider in _KEY_PROVIDERS:
        if not key:
            return [], "no_key"
        return _KEY_PROVIDERS[provider](plain, key, top_k, budget), provider
    if provider == "bing":
        return (_search_bing_rss(query, top_k, budget)
                or _search_bing_html(query, top_k, budget)), "bing"
    if provider == "wikipedia":
        return _search_wikipedia(plain, top_k, budget), "wikipedia"

    # auto：有 Key 先用 Key 源，失败再退回免 Key 源
    if key:
        chosen = str(_setting("AI_WEB_SEARCH_PROVIDER", "auto")).strip().lower()
        if chosen == "auto":
            if key.startswith("tvly-"):
                chosen = "tavily"
            elif re.fullmatch(r"[0-9a-fA-F]{32}", key):
                chosen = "serper"
            else:
                chosen = "bocha"
        fn = _KEY_PROVIDERS.get(chosen, _search_bocha)
        try:
            items = fn(plain, key, top_k, budget)
            if items:
                return items, chosen
        except Exception:
            pass

    for fn, name in ((_search_bing_rss, "bing_rss"),
                     (_search_bing_html, "bing_html"),
                     (_search_wikipedia, "wikipedia")):
        try:
            items = fn(query, top_k, budget)
            if items:
                return items, name
        except Exception:
            continue
    return [], "failed"


# =====================================================================
# 上下文组装
# =====================================================================
def _make_context(query, items):
    display = re.split(r"\s+-site:", query)[0].strip()
    lines = [
        "【网络公开信息（本次实时检索自公开网页，仅作补充参考）】",
        "检索方向：" + display,
    ]
    for i, it in enumerate(items, 1):
        site = it.get("site") or _site_of(it["url"])
        lines.append("%d. 《%s》（%s）：%s"
                     % (i, it["title"], site, (it.get("snippet") or "")[:180]))
    lines += [
        "",
        "【网络信息使用规则】",
        "1. 这些内容来自第三方网页，可能过时或不准确；涉及天气、门票、开放时间、"
        "交通、签证与政策，请顺口提醒用户出发前以官方渠道再确认，不要当成确定结论。",
        "2. 网络信息只用来补充季节、玩法、出行常识与注意事项；"
        "与本系统路线数据冲突时，以本系统数据为准，不要说成「本系统有」。",
        "3. 务必用自己的话自然转述，禁止输出网址、网页编号、"
        "「搜索结果第 N 条」「根据网页显示」这类字样，也不要整段照抄网页原文。",
        "4. 与本次提问明显无关的内容请直接忽略，不要为了用而用。",
    ]
    return "\n".join(lines)


def _empty(reason="skipped", attempted=False):
    return {
        "context": "",
        "sources": [],
        "meta": {"web": False, "hits": 0, "provider": "", "query": "",
                 "cached": False, "attempted": attempted, "reason": reason},
    }


def empty_result(reason="skipped"):
    return _empty(reason)


def retrieve(question):
    """对外唯一入口：任何异常都降级为空结果，绝不阻断 AI 对话。"""
    if not web_enabled():
        return _empty("disabled")
    if not should_search(question):
        return _empty("skipped")

    query, focus = _build_query(question)
    top_k = max(1, min(8, int(_setting("AI_WEB_TOP_K", 4))))
    cache_key = "web:" + query
    hit = _cache_get(cache_key)
    if hit is not None:
        meta = dict(hit["meta"])
        meta["cached"] = True
        return {"context": hit["context"], "sources": hit["sources"], "meta": meta}

    budget = _Budget(float(_setting("AI_WEB_MAX_WAIT", 9)))
    try:
        # 多取几条再按「是否真的在讲旅游」重排，避免百科/政府首页占位
        items, provider = _run_search(query, min(top_k + 4, 10), budget)
    except Exception as e:
        items, provider = [], type(e).__name__

    items = _dedup(items)
    good = [it for it in items if not _low_value(it)]
    if len(good) >= top_k:                         # 候选够多才剔除百科/词典/政府首页
        items = good
    items.sort(key=lambda x: (1 if _low_value(x) else 0, -_relevance(x, focus)))
    items = [it for it in items if it.get("snippet") or it.get("title")][:top_k]
    if not items:
        result = _empty("no_result", attempted=True)
        result["meta"]["provider"] = provider
        _cache_put(cache_key, result, 30)      # 失败短缓存，避免离线时反复等待
        return result

    sources = [{
        "title": it["title"],
        "url": it["url"],
        "site": it.get("site") or _site_of(it["url"]),
        "snippet": (it.get("snippet") or "")[:110],
    } for it in items]
    result = {
        "context": _make_context(query, items),
        "sources": sources,
        "meta": {"web": True, "hits": len(sources), "provider": provider,
                 "query": query, "cached": False, "attempted": True,
                 "reason": ""},
    }
    _cache_put(cache_key, result, int(_setting("AI_WEB_CACHE_TTL", 300)))
    return result
