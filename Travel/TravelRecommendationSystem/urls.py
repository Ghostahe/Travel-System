"""
URL configuration for TravelRecommendationSystem project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import path, include, re_path
from django.shortcuts import redirect
from django.shortcuts import render
import users.views as users_views
from django.conf import settings
from django.conf.urls.static import static
from TravelRecommendationSystem import ai_chat
from TravelRecommendationSystem.media_fallback import serve_media
import re

def index(request):
    # 主页面视图，暂时重定向到登录页
    if request.session.get('is_authenticated'):
        # 用户已登录，可以显示主页面
        return render(request, 'index.html')  # 您可以稍后创建这个页面
    else:
        # 未登录，重定向到登录页
        return redirect('users:login')


urlpatterns = [
    path('admin/', admin.site.urls),
    path('users/', include('users.urls')),
    path('', users_views.home, name='home'),  # 使用别名函数
    path('route/', include('route.urls')),  # 添加路线相关页面
    path('profile/', users_views.profile_view, name='profile'),
    path('profile/change-password/', users_views.change_password_view, name='change_password'),
    path('ai/chat/', ai_chat.chat, name='ai_chat'),  # AI 助手后端代理
]


# 媒体文件：使用带「扩展名兜底」的视图。
# 数据库里 picture 记为 <id>.jpg，而 media/ 里实际是 <id>.png，
# serve_media 会在文件不存在时自动尝试同名的其他图片格式。
# 这里始终注册（不依赖 DEBUG），保证 runserver 演示时图片可用。
_media_prefix = re.escape(settings.MEDIA_URL.strip("/"))
urlpatterns += [
    re_path(
        r"^%s/(?P<path>.*)$" % _media_prefix,
        serve_media,
        {"document_root": settings.MEDIA_ROOT},
        name="media",
    ),
]

# 静态文件：DEBUG 模式下 runserver 会通过 staticfiles 自动提供，
# 下面这行保留原有兼容配置。
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)