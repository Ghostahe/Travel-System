# -*- coding: utf-8 -*-
"""
AI 助手「系统知识检索层」—— 轻量 RAG（Retrieval-Augmented Generation）

为什么不是向量数据库式 RAG
--------------------------
DeepSeek 官方 API 不提供 embedding 接口，做稠密向量检索需要额外引入
本地 embedding 模型（数百 MB）与向量数据库，会给实验室服务器带来
安装、迁移与运维负担。而本系统的知识是「结构化短文本 + 明确目的地标签」，
BM25 这类稀疏检索在中文短文本上检索准确、结果可解释、零成本、
且完全不需要新增 pip 依赖。

三段式 RAG
----------
  Retrieval    : 倒排索引 + BM25，从本系统 12112 条真实路线中检索相关条目
  Augmentation : 叠加系统统计、系统功能指南、当前登录用户的行为画像
  Generation   : 由 ai_chat.py 把上下文注入 DeepSeek 的 system prompt

设计约束
--------
1. jieba 为「可选增强」：装了用中文分词，没装自动退化到二元切分，
   保证实验室服务器即使缺包也能正常运行。
2. 索引懒加载 + 进程内缓存（TTL 可配），构建过程加锁，线程安全。
3. 对外只暴露 retrieve()，任何异常都降级为「无检索结果」，
   绝不因为检索失败而阻断 AI 对话。
"""

import math
import re
import threading
import time
from collections import Counter, defaultdict

from django.conf import settings

# ---- jieba 可选：缺包时自动降级，不影响主流程 ----
try:
    import jieba
    jieba.setLogLevel(60)          # 屏蔽首次加载的日志刷屏
    _HAS_JIEBA = True
except Exception:                  # pragma: no cover
    jieba = None
    _HAS_JIEBA = False


# 无检索区分度的常见词（敬语、疑问词、泛动词），过滤以提升准确率
STOPWORDS = set("""
的 了 吗 呢 吧 啊 呀 哦 嗯 请 您 你 我 他 她 它 们 是 在 有 和 与 及 或
就 都 也 很 更 最 想 要 能 会 可以 可否 请问 麻烦 烦请 一下 一个 一些
什么 怎么 怎样 如何 哪些 哪个 多少 为何 为 给 帮 帮我 为我 给我 替 向
推荐 建议 介绍 告诉 说说 看看 谢谢 感谢 以及 关于 对于 这个 那个 适合
需要 是否 还有 现在 今天 明天 最近 比较 非常 特别 一点 有点 之类
可以 能否 麻烦 劳烦 请教 想问 请问 一下 呢 么 之 其 此 该 各 每
""".split())

# 系统功能知识（手写，来自本系统真实页面与路由）
SYSTEM_GUIDE = """【本系统功能指南】
本系统全称为「基于知识图谱的个性化旅游推荐系统」，主要模块：
1. 登录页 /users/login/：用户与管理员两个标签页，账号为下拉选择，密码登录；可注册新用户。
2. 主页：顶部导航、目的地主展示图轮播、搜索框（可按目的地/景点/游记/问答检索 /route/search/）。
3. 用户画像：/users/get_user_stylecloud/ 生成词云，依据用户浏览路线自动提炼偏好关键词。
4. 知识图谱：主页以 D3.js 可视化展示用户与路线、目的地之间的关联。
5. 为你推荐：主页根据个人浏览行为生成个性化路线推荐，可点「换一换」刷新。
6. 热门推荐 /users/popular-routes/：按累计点击数展示全站热门路线。
7. 路线详情页：点击任意路线卡片即可查看名称、目的地、关键词、图片，并可预约。
8. 个人中心 /profile/：查看资料、修改密码、管理我的预约；/profile/change-password/ 修改密码。
9. 管理员后台 /users/admin/：用户与路线管理、热力图、词云等数据统计。
10. AI 旅行推荐助手：页面右下角悬浮窗，即当前与用户对话的这个助手。
使用建议：想找路线可直接在主页搜索框输入目的地；想看个性化推荐请先登录；
点击任意路线卡片可进入详情页并预约。"""


# =====================================================================
# 分词
# =====================================================================
_CN = "\u4e00-\u9fff"


def _fallback_tokens(text):
    """无 jieba 时的中文二元切分（bigram），保证检索仍可工作。"""
    out = []
    for seg in re.findall(r"[%s]+|[a-zA-Z0-9]+" % _CN, text):
        if re.match(r"[%s]" % _CN, seg):
            if len(seg) == 1:
                out.append(seg)
            else:
                for i in range(len(seg) - 1):
                    out.append(seg[i:i + 2])
        else:
            out.append(seg.lower())
    return out


def tokenize(text):
    """把文本切成检索用 term：过滤停用词、单字噪声、标点。"""
    text = (text or "").lower()
    raw = jieba.lcut(text) if _HAS_JIEBA else _fallback_tokens(text)
    terms = []
    for w in raw:
        w = w.strip()
        if not w or w in STOPWORDS:
            continue
        if w.isdigit() and len(w) < 2:      # 单独的数字噪声
            continue
        if re.fullmatch(r"[%s]" % _CN, w) and len(w) < 2:
            continue                        # 中文单字
        if not re.search(r"[%s\w]" % _CN, w):
            continue                        # 纯标点
        terms.append(w)
    return terms


# =====================================================================
# 索引
# =====================================================================
class KnowledgeIndex:
    """路线知识库：倒排索引 + BM25 + 系统统计。"""

    def __init__(self):
        self.docs = []                  # [{id, name, dest, large, kw, clicks}]
        self.inverted = defaultdict(list)   # term -> [(doc_idx, tf), ...]
        self.doc_len = []
        self.avgdl = 1.0
        self.dest_stats = []            # [(dest, route_count, total_clicks)]
        self.large_stats = []           # [(large, route_count)]
        self.hot_routes = []            # 按 click_sum 排序的 doc_idx
        self.dest_set = set()           # 全部真实目的地（用于实体识别）
        self.large_set = set()          # 全部真实大区
        self.hot_by_dest = {}           # dest -> 该目的地内按热度排序的 doc_idx
        self.total_routes = 0
        self.built_at = 0.0

    def build(self):
        """从数据库一次性载入全部路线并构建索引（延迟导入，避免 app 未就绪）。"""
        from route.models import Route

        # 先一次性取出所有行：这样能在「分词建索引之前」把真实目的地
        # 注入 jieba 词典，避免「普吉岛」被切成「普吉/岛」而检索不到。
        rows = list(Route.objects.all().values_list(
            "route_id", "destination", "destinationLarge",
            "route_name", "keywords", "click_sum",
        ))
        known_words = {
            (d or "").strip() for _, d, _, _, _, _ in rows
        } | {
            (l or "").strip() for _, _, l, _, _, _ in rows
        }
        known_words.discard("")
        if _HAS_JIEBA:
            for w in known_words:
                if len(w) >= 2:
                    try:
                        jieba.add_word(w, freq=1000)
                    except Exception:
                        pass

        docs, inverted, doc_len = [], defaultdict(list), []
        dest_count, dest_clicks, large_count = Counter(), Counter(), Counter()

        for rid, dest, large, name, kw, clicks in rows:
            dest = (dest or "").strip()
            large = (large or "").strip()
            name = (name or "").strip()
            kw = (kw or "").replace("、", " ").strip()
            try:
                clicks = int(clicks or 0)
            except (TypeError, ValueError):
                clicks = 0

            idx = len(docs)
            docs.append({
                "id": rid, "name": name, "dest": dest,
                "large": large, "kw": kw, "clicks": clicks,
            })
            if dest:
                dest_count[dest] += 1
                dest_clicks[dest] += clicks
            if large:
                large_count[large] += 1

            # 目的地重复两次 → 提高该字段在 BM25 中的权重
            text = " ".join([dest, dest, large, name, kw])
            tf = Counter(tokenize(text))
            for term, n in tf.items():
                inverted[term].append((idx, n))
            doc_len.append(sum(tf.values()) or 1)

        self.docs = docs
        self.inverted = dict(inverted)
        self.doc_len = doc_len
        self.avgdl = (sum(doc_len) / len(doc_len)) if doc_len else 1.0
        self.total_routes = len(docs)
        self.dest_stats = sorted(
            ((d, c, dest_clicks[d]) for d, c in dest_count.items()),
            key=lambda x: -x[2],
        )
        self.large_stats = large_count.most_common()
        self.dest_set = set(dest_count)
        self.large_set = set(large_count)
        self.hot_routes = sorted(
            range(len(docs)), key=lambda i: -docs[i]["clicks"]
        )
        by_dest = defaultdict(list)
        for i in self.hot_routes:
            by_dest[docs[i]["dest"]].append(i)
        self.hot_by_dest = dict(by_dest)
        self.built_at = time.time()

    # -----------------------------------------------------------------
    def entities_in(self, query):
        """识别提问中点名的真实目的地/大区，长词优先且去掉被包含的短词。"""
        q = query or ""
        cand = [w for w in (self.dest_set | self.large_set)
                if len(w) >= 2 and w in q]
        cand.sort(key=len, reverse=True)
        kept = []
        for w in cand:
            if any(w in k for k in kept):      # 已被更长的实体覆盖
                continue
            kept.append(w)
        return kept

    def search(self, query, top_k=6, prefer_dests=None):
        """
        BM25 + 目的地实体加权 + 热度 + 用户偏好。

        单靠 BM25 会被「三天」「首次」这类稀有词主导（它们 IDF 极高），
        导致问「云南三日游」却召回港澳含「三天」的路线。因此：
          1) IDF 截断上限，抑制稀有噪声词；
          2) 提问里点名的真实目的地/大区额外加权，确保实体优先。
        """
        if not self.docs:
            return []
        entities = self.entities_in(query)
        terms = set(tokenize(query))
        n_docs = len(self.docs)
        k1, b = 1.5, 0.75
        scores = defaultdict(float)

        for term in terms:
            postings = self.inverted.get(term)
            if not postings:
                continue
            df = len(postings)
            idf = min(5.0, math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5)))
            for idx, tf in postings:
                dl = self.doc_len[idx]
                scores[idx] += idf * tf * (k1 + 1) / (
                    tf + k1 * (1 - b + b * dl / self.avgdl)
                )

        # 实体优先：提问点名的目的地，其路线必须排在泛词命中之前
        if entities:
            dest_hit = set(entities) & self.dest_set
            large_hit = set(entities) & self.large_set
            for i, doc in enumerate(self.docs):
                if doc["dest"] in dest_hit:
                    scores[i] += 12.0
                elif doc["large"] in large_hit:
                    scores[i] += 7.0

        # 完全没命中 → 优先用「该用户偏好目的地」的热门路线兜底
        if not scores:
            if prefer_dests:
                cand, seen = [], set()
                for d in prefer_dests[:3]:
                    for i in self.hot_by_dest.get(d, [])[:4]:
                        if i not in seen:
                            seen.add(i)
                            cand.append((self.docs[i], 0.0))
                            if len(cand) >= top_k:
                                return cand
                if cand:
                    return cand
            return [(self.docs[i], 0.0) for i in self.hot_routes[:top_k]]

        prefer = {}
        if prefer_dests:
            for rank, d in enumerate(prefer_dests[:5]):
                prefer[d] = 1.0 - rank * 0.15

        for idx in list(scores.keys()):
            doc = self.docs[idx]
            scores[idx] += 0.12 * math.log1p(max(0, doc["clicks"]))
            if doc["dest"] in prefer:
                scores[idx] += 1.6 * prefer[doc["dest"]]

        ranked = sorted(scores.items(), key=lambda kv: -kv[1])[:top_k]
        return [(self.docs[i], round(s, 3)) for i, s in ranked]


# ---- 进程内单例缓存 ----
_INDEX = None
_LOCK = threading.Lock()


def get_index():
    """懒加载索引；超过 TTL 后自动重建，保证数据更新能反映到 AI 回答。"""
    global _INDEX
    ttl = int(getattr(settings, "AI_RAG_CACHE_TTL", 1800))
    now = time.time()
    idx = _INDEX
    if idx is not None and idx.docs and (now - idx.built_at) < ttl:
        return idx
    with _LOCK:
        idx = _INDEX
        if idx is not None and idx.docs and (now - idx.built_at) < ttl:
            return idx
        fresh = KnowledgeIndex()
        fresh.build()
        _INDEX = fresh
        return fresh


# =====================================================================
# 用户画像（个性化 Augmentation）
# =====================================================================
def get_user_profile(request):
    """读取当前登录用户的浏览偏好与预约记录，供 AI 做个性化推荐。"""
    empty = {"logged_in": False, "username": "", "prefer_dests": [],
             "keywords": [], "viewed": [], "ordered": []}
    if request is None:
        return empty
    try:
        uid = request.session.get("user_id")
        utype = request.session.get("user_type")
        uname = request.session.get("username") or ""
    except Exception:
        return empty
    if not uid or utype == "admin":       # 管理员不做个性化推荐
        return empty

    profile = dict(empty)
    profile["logged_in"] = True
    profile["username"] = str(uname)

    try:
        from route.models import UserRouteClean, UserOrder, Route

        clicks = list(
            UserRouteClean.objects.filter(user_id=uid)
            .order_by("-click_count")
            .values_list("route_id", "click_count")[:20]
        )
        rid_list = [r for r, _ in clicks]
        routes = {
            r.route_id: r for r in
            Route.objects.filter(route_id__in=rid_list)
            .only("route_id", "route_name", "destination", "keywords")
        }

        dest_weight = Counter()
        kw_weight = Counter()
        for rid, cnt in clicks:
            r = routes.get(rid)
            if not r:
                continue
            w = 1 + math.log1p(max(0, int(cnt or 0)))
            if r.destination:
                dest_weight[r.destination] += w
            for k in re.split(r"[、,，\s]+", r.keywords or ""):
                k = k.strip()
                if len(k) >= 2:
                    kw_weight[k] += w

        profile["prefer_dests"] = [d for d, _ in dest_weight.most_common(5)]
        profile["keywords"] = [k for k, _ in kw_weight.most_common(8)]
        profile["viewed"] = [
            {"id": rid,
             "name": (routes[rid].route_name or "")[:40],
             "dest": routes[rid].destination or ""}
            for rid in rid_list[:5] if rid in routes
        ]

        orders = list(
            UserOrder.objects.filter(user_id=uid)
            .order_by("-booking_time").values_list("route_id", "num_people")[:5]
        )
        o_rids = [r for r, _ in orders]
        o_routes = {
            r.route_id: r for r in
            Route.objects.filter(route_id__in=o_rids).only("route_id", "route_name")
        }
        profile["ordered"] = [
            {"id": rid, "name": (o_routes[rid].route_name or "")[:40]}
            for rid in o_rids if rid in o_routes
        ]
    except Exception:
        pass                                # 画像失败不影响主流程
    return profile


# =====================================================================
# 意图识别 & 上下文组装
# =====================================================================
_INTENT = {
    "system": ("系统", "功能", "怎么用", "如何使用", "页面", "登录", "注册",
               "密码", "个人中心", "用户画像", "知识图谱", "词云", "预约",
               "订单", "后台", "导航", "搜索框"),
    "personal": ("我的", "为我", "给我", "适合我", "根据我", "我喜欢",
                 "偏好", "之前看", "浏览过", "订过", "预约过", "猜我"),
    "travel": ("推荐", "路线", "线路", "行程", "景点", "目的地", "去哪", "度假",
               "旅游", "游玩", "日游", "攻略", "注意事项", "好玩", "签证",
               "出游", "亲子", "自由行", "跟团"),
}


def detect_intents(question):
    q = question or ""
    return {k for k, words in _INTENT.items() if any(w in q for w in words)}


def _fmt_route(doc, i):
    """
    用「人话」描述一条路线，而不是把数据库字段贴给模型看。

    这里刻意不输出路线编号：模型看不到 ID 就不会复述 ID；
    编号只保留在 sources 里，供前端生成可点击卡片使用。
    """
    kw = (doc["kw"] or "").replace(" ", "、")[:60]
    name = "《%s》" % (doc["name"] or "一条未命名路线")
    where = "、".join(x for x in (doc["dest"], doc["large"]) if x) or "未标注目的地"
    clicks = doc["clicks"]
    if clicks > 1000:
        pop = "站内人气很高"
    elif clicks > 200:
        pop = "站内挺受欢迎"
    else:
        pop = "站内相对小众"
    text = "- %s，在%s一带" % (name, where)
    if kw and kw != "无":
        text += "，主打%s" % kw
    return "%s，%s。" % (text, pop)


def _fmt_count(n):
    """大数字写成「约 1.2 万」，避免模型把 12112 当成路线编号复述出来。"""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return str(n)
    if n >= 10000:
        return "约 %.1f 万" % (n / 10000.0)
    return str(n)


def _empty_result(reason=""):
    return {"context": "", "sources": [],
            "meta": {"rag": False, "hits": 0, "personalized": False,
                     "route_ids": [], "reason": reason}}


def retrieve(question, request=None):
    """
    对外唯一入口：检索系统知识并生成可注入 prompt 的上下文。

    返回 {
      "context": 注入 system prompt 的文本,
      "sources": 前端可点击的路线引用 [{id, name, dest, url}],
      "meta":    {rag, hits, personalized, ...}
    }
    任何异常都返回空结果，AI 对话照常进行。
    """
    if not getattr(settings, "AI_RAG_ENABLED", True):
        return _empty_result("disabled")

    try:
        idx = get_index()
        if not idx.docs:
            return _empty_result("empty_index")

        top_k = int(getattr(settings, "AI_RAG_TOP_K", 6))
        intents = detect_intents(question)
        profile = (get_user_profile(request)
                   if getattr(settings, "AI_RAG_PERSONALIZE", True)
                   else {"logged_in": False, "prefer_dests": [],
                         "keywords": [], "viewed": [], "ordered": []})

        # 纯「系统功能/如何使用」类提问不做路线检索：
        # 「功能」「使用」等词会误召回路线名里含「可使用」的无关条目。
        entities = idx.entities_in(question)
        route_words = ("路线", "线路", "景点", "目的地", "行程", "日游", "去哪")
        pure_system = ("system" in intents and not entities
                       and not any(w in question for w in route_words))
        hits = ([] if pure_system else
                idx.search(question, top_k=top_k,
                           prefer_dests=profile.get("prefer_dests")))

        # ---------- 组装上下文 ----------
        parts = ["【本系统实时知识库（检索自本系统数据库，非模型记忆）】"]
        parts.append(
            "系统共收录 %s 条真实旅游路线，覆盖 %d 个目的地、%d 个大区。"
            % (_fmt_count(idx.total_routes), len(idx.dest_stats), len(idx.large_stats))
        )
        if idx.dest_stats:
            hot = "、".join("%s(%d条)" % (d, c) for d, c, _ in idx.dest_stats[:8])
            parts.append("站内比较热门的目的地：" + hot + "。")
        if idx.hot_routes:
            d = idx.docs[idx.hot_routes[0]]
            parts.append("目前站内最常被点开的是《%s》，%s方向。"
                         % ((d["name"] or "一条热门路线")[:40],
                            d["dest"] or "未标注目的地"))

        if hits:
            parts.append("")
            parts.append("【与您本次提问相关的系统路线（只列名称，不列编号）】")
            for i, (doc, _score) in enumerate(hits, 1):
                parts.append(_fmt_route(doc, i))

        # ---------- 个性化 Augmentation ----------
        if profile.get("logged_in") and (
            "personal" in intents or profile.get("prefer_dests")
        ):
            parts.append("")
            parts.append("【当前登录用户的画像（个性化推荐依据）】")
            parts.append("用户：%s" % (profile.get("username") or "已登录用户"))
            if profile.get("prefer_dests"):
                parts.append("常浏览的目的地/大区：" +
                             "、".join(profile["prefer_dests"][:5]))
            if profile.get("keywords"):
                parts.append("偏好关键词：" + "、".join(profile["keywords"][:8]))
            if profile.get("viewed"):
                parts.append("最近常看的路线：" + "、".join(
                    "《%s》" % v["name"] for v in profile["viewed"][:3]
                ))
            if profile.get("ordered"):
                parts.append("已经预约过的路线：" + "、".join(
                    "《%s》" % v["name"] for v in profile["ordered"][:3]
                ))
            parts.append("请结合这些偏好给出更贴合的建议，随口说说为什么合适就好，"
                         "不要罗列画像字段；若偏好与本次提问无关，以提问为准。")

        if "system" in intents:
            parts.append("")
            parts.append(SYSTEM_GUIDE)

        parts.append("")
        parts.append("【怎么使用上面这些系统知识（重要）】")
        parts.append(
            "1. 提到具体路线时，请直呼路线名称，像给朋友推荐一条熟悉的线路那样说，"
            "严禁输出路线编号、ID、链接，也不要出现「热度」「大区」「关键词：」"
            "这类数据库字段；不要编造上面没列出的路线、价格或数据。"
        )
        parts.append(
            "2. 若上面列出的路线与问题关系不大，就别硬塞，"
            "可以凭常识和网络信息自然作答，但不要声称「本系统有」未列出的路线。"
        )
        parts.append(
            "3. 请用自己的话把信息揉进句子里，不要照抄字段格式，"
            "不要写 Markdown 标题、表格或一长串编号列表；若同时提供了网络公开信息，"
            "把它当作补充的出行常识，别当成系统数据。"
        )
        parts.append(
            "4. 语气像真人聊天，短句、有温度，称「您」但不必句句敬语，"
            "回答控制在 350 字以内。"
        )
        if profile.get("logged_in"):
            parts.append("5. 该用户当前已登录本系统，请勿再建议其「先登录」"
                         "或「注册账号」；可直接提示其看看「为你推荐」模块。")

        parts.append("")
        parts.append("【口吻示例（体会语气即可，不要照抄内容）】")
        parts.append(
            "「要是想轻松点，我会先推那条慢节奏的洱海线路，早晚在海边走走特别舒服，"
            "不用把每天排得满满的。您要是带长辈一起，索道留到第二天更稳妥～」"
        )

        sources = [
            {"id": doc["id"], "name": (doc["name"] or "未命名路线")[:46],
             "dest": doc["dest"] or "", "url": "/route/%s/" % doc["id"]}
            for doc, _ in hits
        ]
        return {
            "context": "\n".join(parts),
            "sources": sources,
            "meta": {"rag": True, "hits": len(sources),
                     "personalized": bool(profile.get("logged_in")),
                     "intents": sorted(intents),
                     "entities": entities,
                     "pure_system": pure_system,
                     "total_routes": idx.total_routes,
                     "route_ids": [str(s["id"]) for s in sources],
                     "jieba": _HAS_JIEBA},
        }
    except Exception as e:                 # 绝不因检索失败而中断对话
        return _empty_result(type(e).__name__)
