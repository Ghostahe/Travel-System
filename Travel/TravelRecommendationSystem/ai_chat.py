# -*- coding: utf-8 -*-
"""
AI 助手后端代理（DeepSeek）

设计要点：
1. API Key 只存在于后端，前端永远拿不到，避免泄漏。
2. 前端把对话历史 POST 到本站 /ai/chat/，由本视图转发给 DeepSeek。
3. 只用 Python 标准库 urllib，不引入 requests / openai 等新依赖，
   迁移到实验室服务器时无需重新 pip install。
4. 双路 RAG：
   - ai_knowledge.retrieve() 检索本系统真实路线、统计与用户画像；
   - ai_web.retrieve() 联网检索公开网页信息（免 Key 的必应搜索，或配置搜索 Key）。
   两者并发执行、互不阻塞，任一失败都自动降级，绝不阻断服务。
5. 回答清洗：_clean_answer() 兜底抹掉模型偶尔复述的路线编号，
   保证用户看到的始终是「路线名称 + 自然人话」。
6. 所有异常（未配置 Key、网络不通、401/402/429、超时）都返回
   中文友好提示，保证演示时页面不会白屏或抛 500。
"""
import json
import os
import re
import socket
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from . import ai_web
from .ai_knowledge import retrieve

# 系统人设：像懂旅行的朋友一样聊天（可在 settings.py 里覆盖）
DEFAULT_SYSTEM_PROMPT = (
    "你是「基于知识图谱的个性化旅游推荐系统」内置的 AI 旅行推荐助手，"
    "更像一位去过很多地方、懂行程也懂人情味的旅行顾问朋友。\n"
    "【定位】为用户提供旅游推荐与咨询：目的地推荐、行程规划、景点与路线介绍、"
    "出行注意事项，以及本系统功能的使用指引。\n"
    "【语气】开场与称呼保持礼貌温和（称用户为「您」），但正文要自然、像真人聊天："
    "短句、口语、有温度，先接住对方的意图再给建议；"
    "可以用「其实」「说真的」「要是我的话」「挺舒服」「别赶太紧」这类生活化表达，"
    "不要每句话都堆敬语，更不要公文腔。\n"
    "【怎么说路线】提到具体路线时，像给人推荐一条自己熟悉的线路那样讲："
    "先说它适合谁、什么感觉、亮点在哪儿，再顺带提一句实用提醒；"
    "只叫路线名称，绝不报编号、ID、链接或「热度」「大区」这类数据库字段。\n"
    "【忌讳】不要用「根据您提供的信息」「以下是为您推荐的」「综上所述」开头，"
    "不要照搬「目的地：xx｜关键词：xx」这种字段格式，不要用 Markdown 标题和表格，"
    "不要堆一长串编号列表；最多两三处简短换行或「·」分点。\n"
    "【格式】控制在 350 字以内，段落短，结尾可以轻轻带一句追问或提醒，"
    "让对话能自然接下去。\n"
    "【事实】门票、天气、开放时间等拿不准的，宁可说「建议出发前再确认一下」，"
    "也不要编造具体数字或价格。\n"
    "【边界】若问题与旅游或本系统无关，请礼貌说明，自然地把话题引回旅行。"
)

# 未配置 Key 时的提醒（前端也会常驻醒目提示条）
NO_KEY_MESSAGE = (
    "⚠️ 尚未配置 DeepSeek API Key，暂时无法进行真实对话（界面与通信链路均正常）。\n\n"
    "配置方法：\n"
    "1) 前往 https://platform.deepseek.com/api_keys 申请 API Key；\n"
    "2) 打开 Travel/TravelRecommendationSystem/settings.py，"
    "找到 DEEPSEEK_API_KEY = \"\"，把 Key 填入引号内；\n"
    "3) 保存后重启 Django 服务即可。\n\n"
    "也可以设置系统环境变量 DEEPSEEK_API_KEY（优先级更高，更安全）。"
)


def _setting(name, default):
    return getattr(settings, name, default)


def get_api_key():
    """优先读环境变量，其次读 settings.py；中间件也用它判断是否显示提醒。"""
    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if key:
        return key
    return str(_setting("DEEPSEEK_API_KEY", "")).strip()


def _reply(text, ok=False, status=200, **extra):
    data = {"ok": ok, "reply": text}
    data.update(extra)
    return JsonResponse(
        data,
        status=status,
        json_dumps_params={"ensure_ascii": False},
    )


# =====================================================================
# 回答清洗：兜底去掉模型偶尔复述出来的路线编号
# =====================================================================
_ROUTE_URL = re.compile(r"/?route/\d{3,12}/?")
_PAREN_ID = re.compile(r"[（(]\s*(?:编号|路线号|ID|id)?\s*[:：]?\s*\d{4,12}\s*[)）]")
_LABEL_ID = re.compile(
    r"(?:\[\s*)?(?:路线|线路)?\s*(?:编号|路线号|ID|id|No\.?|序号|#)\s*"
    r"[:：]?\s*\d{3,12}\s*(?:\]|\))?"
)
_BARE_NUM = re.compile(r"(?<![\d.])\d{5,12}(?![\d.])")
# 这些单位后面的数字是正常数量/金额，不能当编号误删
_UNIT_SUFFIX = re.compile(
    r"^\s*(条|个|次|人|元|块|年|月|日|天|晚|小时|分钟|公里|米|万|亿|%|％|位|篇|家|种|度|步)"
)


def _clean_answer(text, known_ids=()):
    """兜底清理：prompt 已明令禁止编号，这里再保一道，防止模型照抄检索格式。"""
    s = text or ""
    s = _ROUTE_URL.sub("", s)
    s = _PAREN_ID.sub("", s)
    s = _LABEL_ID.sub("", s)

    known = {str(i) for i in known_ids if str(i).isdigit()}
    before = s

    def _bare(m):
        num = m.group(0)
        if num in known:
            return ""
        # 金额/带单位的数量保留
        prefix = before[max(0, m.start() - 2):m.start()]
        suffix = before[m.end():m.end() + 4]
        if re.search(r"[¥￥$]", prefix) or _UNIT_SUFFIX.match(suffix):
            return num
        # 其余 6 位以上的纯数字，基本只可能是路线编号
        return "" if len(num) >= 6 else num

    s = _BARE_NUM.sub(_bare, s)
    s = re.sub(r"[（(]\s*[)）]", "", s)
    s = re.sub(r"\[\s*\]", "", s)
    s = re.sub(r"[，,、；;]\s*[，,、；;]+", "，", s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"(?<=[\u4e00-\u9fff])[ \t]+(?=[\u4e00-\u9fff])", "", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    s = re.sub(r"^[，,、；;\s]+", "", s, flags=re.M)
    s = re.sub(r"[，,、；;·\s]+$", "", s)
    return s.strip()


def _safe_web_search(question):
    try:
        return ai_web.retrieve(question)
    except Exception:
        return ai_web.empty_result("exception")


@require_POST
def chat(request):
    """前端唯一入口：POST /ai/chat/  body = {"messages": [...]}"""
    api_key = get_api_key()
    if not api_key:
        return _reply(NO_KEY_MESSAGE)

    # ---- 解析并清洗前端传来的对话历史 ----
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return _reply("请求格式有误，请刷新页面后重试。")

    history = payload.get("messages", [])
    if not isinstance(history, list):
        return _reply("对话格式有误，请清空对话后重试。")

    clean = []
    for item in history[-20:]:                      # 只保留最近 20 条，控制 token 消耗
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role not in ("user", "assistant") or not isinstance(content, str):
            continue
        content = content.strip()
        if not content:
            continue
        clean.append({"role": role, "content": content[:4000]})
    if not clean or clean[-1]["role"] != "user":
        return _reply("请输入你想问的问题。")

    question = clean[-1]["content"]

    # ---- 双路检索：联网放子线程，主线程同时做本系统 RAG ----
    # 子线程只发 HTTP，不碰 Django ORM / request，避免数据库连接残留。
    executor, future = None, None
    if ai_web.should_search(question):
        executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ai-web")
        future = executor.submit(_safe_web_search, question)

    rag = retrieve(question, request)

    if future is not None:
        try:
            web = future.result(timeout=float(_setting("AI_WEB_MAX_WAIT", 9)) + 2)
        except Exception:
            web = ai_web.empty_result("timeout")
        finally:
            try:
                executor.shutdown(wait=False, cancel_futures=True)
            except TypeError:                       # 兼容极老的 Python
                executor.shutdown(wait=False)
    else:
        web = ai_web.empty_result("skipped")

    system_prompt = _setting("AI_SYSTEM_PROMPT", DEFAULT_SYSTEM_PROMPT)
    if rag.get("context"):
        system_prompt += "\n\n" + rag["context"]
    if web.get("context"):
        system_prompt += "\n\n" + web["context"]

    messages = [{"role": "system", "content": system_prompt}] + clean

    body = json.dumps({
        "model": _setting("DEEPSEEK_MODEL", "deepseek-chat"),
        "messages": messages,
        "stream": False,
        "temperature": float(_setting("AI_TEMPERATURE", 0.85)),
        "max_tokens": int(_setting("AI_MAX_TOKENS", 900)),
    }, ensure_ascii=False).encode("utf-8")

    api_url = _setting("DEEPSEEK_API_URL", "https://api.deepseek.com/chat/completions")
    timeout = int(_setting("DEEPSEEK_TIMEOUT", 60))
    req = urllib.request.Request(
        api_url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key,
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        answer = data["choices"][0]["message"]["content"].strip()
        if not answer:
            return _reply("AI 返回了空内容，请再问一次。")

        ids = rag.get("meta", {}).get("route_ids", [])
        answer = _clean_answer(answer, ids)
        return _reply(
            answer, ok=True,
            sources=rag.get("sources", []),
            rag=rag.get("meta", {}),
            web=web.get("meta", {}),
            web_sources=web.get("sources", []),
        )

    except urllib.error.HTTPError as e:
        # 把常见状态码翻译成人能看懂的提示
        detail = ""
        try:
            err = json.loads(e.read().decode("utf-8"))
            detail = err.get("error", {}).get("message", "")
        except Exception:
            pass
        hints = {
            400: "请求参数有误",
            401: "API Key 无效或已过期，请检查 settings.py 里的 DEEPSEEK_API_KEY",
            402: "DeepSeek 账户余额不足，请前往平台充值",
            403: "没有访问权限，请检查 API Key",
            404: "接口地址不存在，请检查 DEEPSEEK_API_URL 或模型名",
            422: "请求参数不合法，可能是模型名不正确",
            429: "请求过于频繁或额度已用完，请稍后再试",
            500: "DeepSeek 服务内部错误，请稍后再试",
            503: "DeepSeek 服务繁忙，请稍后再试",
        }
        msg = hints.get(e.code, "DeepSeek 接口返回错误")
        return _reply("⚠️ %s（HTTP %s）\n%s" % (msg, e.code, detail[:200]))

    except (urllib.error.URLError, socket.timeout, TimeoutError):
        return _reply(
            "⚠️ 无法连接 DeepSeek 服务。\n"
            "请检查服务器是否能访问外网（api.deepseek.com:443），"
            "或稍后再试。若服务器需代理，请配置 HTTPS_PROXY 环境变量。"
        )
    except (KeyError, IndexError, ValueError):
        return _reply("⚠️ DeepSeek 返回的数据格式异常，请稍后再试。")
    except Exception:
        # 兜底：绝不把 500 抛给前端
        return _reply("⚠️ 发生未知错误，请稍后再试。")
