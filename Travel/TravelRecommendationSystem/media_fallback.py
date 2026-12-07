"""
媒体文件服务：兼容数据库中 .jpg 路径与磁盘上 .png 实际文件。

问题背景
--------
本项目 data.sql 里 route.picture 记录形如 ``/media/6992.jpg``（共 12112 条），
但 media/ 目录中实际生成的图片是 ``6992.png``（同样 12112 张，文件名与
route_id 一一对应），只是扩展名不同。因此所有路线图片请求都会 404。

解决思路
--------
不改数据库（服务器上的 media 可能真的是 jpg，改库会弄坏另一套环境），
也不改模板（全站 5 个模板、几十处引用，改动面大且易漏）。
改为在文件服务层做兜底：请求的文件不存在时，自动尝试同名其他图片扩展名。
这样 .jpg 与 .png 两种素材环境都能正常显示，且迁移服务器只需同步本文件 + urls.py。
"""

import os

from django.conf import settings
from django.http import HttpResponseForbidden
from django.views.static import serve

# 回退时依次尝试的扩展名（把 png 放首位，与本项目实际素材一致）
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif")


def serve_media(request, path, document_root=None, show_indexes=False):
    """服务 media/ 下的文件，找不到时自动尝试同名的其他图片格式。"""
    root = os.path.normpath(str(document_root or settings.MEDIA_ROOT))
    requested = os.path.normpath(os.path.join(root, path))

    # 目录穿越防护：拒绝跳出 document_root 的请求
    if requested != root and not requested.startswith(root + os.sep):
        return HttpResponseForbidden("Forbidden")

    if not os.path.isfile(requested):
        stem, ext = os.path.splitext(path)
        for candidate in IMAGE_EXTS:
            if candidate == ext.lower():
                continue
            alt = stem + candidate
            if os.path.isfile(os.path.normpath(os.path.join(root, alt))):
                path = alt
                break

    return serve(request, path, document_root=root, show_indexes=show_indexes)
