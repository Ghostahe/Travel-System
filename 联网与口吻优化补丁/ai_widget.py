# -*- coding: utf-8 -*-
"""
AI 悬浮窗自动注入中间件

作用：在所有 HTML 页面的 </body> 前插入悬浮窗片段，
      因此 11 个业务模板一个字都不用改，全站（含登录页）自动生效。

只在满足条件时注入：
  - settings.AI_ASSISTANT_ENABLED 为 True
  - 响应 Content-Type 是 text/html
  - 非流式响应、非 admin 后台、非本功能自身接口
  - 响应体中确实存在 </body>
"""
from django.conf import settings
from django.template.loader import render_to_string
from django.middleware.csrf import get_token


class AIWidgetMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if not getattr(settings, "AI_ASSISTANT_ENABLED", False):
            return response

        # 后台管理、AI 接口本身不注入
        path = request.path or ""
        if path.startswith("/admin/") or path.startswith("/ai/"):
            return response

        # 只处理普通 HTML 响应
        if "text/html" not in response.get("Content-Type", "").lower():
            return response
        if getattr(response, "streaming", False):
            return response
        if not hasattr(response, "content"):
            return response

        try:
            charset = response.charset or "utf-8"
            html = response.content.decode(charset)
        except (UnicodeDecodeError, LookupError, AttributeError):
            return response

        # 防重复注入
        if "id=\"ai-assistant-widget\"" in html:
            return response

        idx = html.lower().rfind("</body>")
        if idx == -1:
            return response

        # 确保 csrftoken cookie 被下发，前端 POST 才能通过 CSRF 校验
        get_token(request)
        try:
            # 延迟导入，避免与 urls.py 的加载顺序产生耦合
            from .ai_chat import get_api_key
            from . import ai_web
            try:
                web_on = ai_web.web_enabled()
                web_key = ai_web.web_key_configured()
            except Exception:
                web_on, web_key = False, False
            ctx = {
                "ai_key_configured": bool(get_api_key()),
                "ai_web_enabled": web_on,
                "ai_web_key_configured": web_key,
            }
            snippet = render_to_string("ai_assistant/widget.html", ctx, request=request)
        except Exception:
            return response

        html = html[:idx] + snippet + html[idx:]
        response.content = html.encode(charset)
        # 内容长度变了，必须同步更新，否则浏览器可能截断响应
        if "Content-Length" in response:
            response["Content-Length"] = str(len(response.content))
        return response
