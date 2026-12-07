# 基于知识图谱的个性化旅游推荐系统

Django + MySQL 实现的旅游推荐系统，包含用户注册登录、路线搜索、知识图谱推荐、用户画像、热门推荐、路线详情与预约、管理后台，以及基于 DeepSeek 的 AI 旅行推荐助手。

## 1. 仓库包含什么

```text
Travel-System/
├─ README.md                     本说明文件
├─ requirements.txt              Python 依赖清单
├─ data.sql                      初始化数据库脚本
├─ .gitignore                    Git 忽略规则
└─ Travel/                       Django 项目根目录
   ├─ manage.py                  Django 管理入口
   ├─ TravelRecommendationSystem/ 项目配置、AI、RAG、联网检索
   ├─ users/                     用户、管理员、登录注册、个人中心
   ├─ route/                     路线数据模型与详情页
   ├─ recommendations/           推荐逻辑
   ├─ templates/                 页面模板
   └─ static/                    CSS、JS、页面静态图片
```

出于体积和安全考虑，仓库中**不包含**：

- `env/`：Python 虚拟环境；
- `media/`：约 28GB 的路线图片素材；
- `staticfiles/`：`collectstatic` 生成目录；
- `local_settings.py`：本机私有配置，尤其是 API Key；
- `__pycache__/`、`*.pyc` 等缓存文件。

如需展示路线大图，请从原始素材中单独复制 `media/` 文件夹到 `Travel/media/`。

## 2. 运行环境

- Python 3.12
- Django 6.0.4
- MySQL 8.0.11 及以上（Django 6 不再兼容 MySQL 5.7）
- Windows 下建议保留 MySQL 5.7 的 3306 端口给其他课程项目，本系统使用 3307 端口

## 3. 快速开始

### 3.1 安装依赖

在项目根目录打开 PowerShell：

```powershell
python -m venv env
.\env\Scripts\Activate.ps1
pip install -r requirements.txt
```

如果 PowerShell 禁止运行激活脚本，可执行：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### 3.2 初始化数据库

先启动 MySQL，并创建数据库：

```sql
CREATE DATABASE travel DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
```

导入数据：

```powershell
mysql -uroot -p -P3307 travel < data.sql
```

如果你的 MySQL 使用 3306 端口，请修改 `Travel/TravelRecommendationSystem/settings.py` 中 `DATABASES` 的 `PORT`。

管理员账号：

```text
admin / 123456
```

普通用户数据由 `data.sql` 提供，演示密码统一为 `123456`。

### 3.3 启动系统

```powershell
cd Travel
python manage.py check
python manage.py runserver 127.0.0.1:8000
```

浏览器访问：

```text
http://127.0.0.1:8000
```

注意：浏览器永远使用 `127.0.0.1:8000`，不要使用 `0.0.0.0:8000`。`0.0.0.0` 只是服务器监听地址，不是浏览器访问地址。

## 4. AI 旅行推荐助手

页面右下角的悬浮按钮可打开 AI 助手。助手具备以下能力：

- 结合系统内真实路线数据进行 RAG 推荐；
- 使用公开网页信息补充攻略、天气、避坑与近期信息；
- 按登录用户的浏览与预约偏好进行个性化回答；
- 回答不输出路线编号，改用自然口吻描述路线；
- 未联网、无 Key、余额不足、限流等情况下均有友好提示，不会影响主站运行。

### 4.1 配置 DeepSeek Key

AI 功能需要 DeepSeek API Key，但 Key 绝不能提交到 GitHub。

推荐方式：复制示例文件并填写 Key。

```powershell
copy Travel\TravelRecommendationSystem\local_settings.example.py Travel\TravelRecommendationSystem\local_settings.py
```

编辑 `local_settings.py`：

```python
DEEPSEEK_API_KEY = "你的DeepSeek Key"
```

`local_settings.py` 已被 `.gitignore` 忽略，只保留在你本机。

也可以使用系统环境变量，优先级高于 `local_settings.py`：

```powershell
$env:DEEPSEEK_API_KEY = "你的DeepSeek Key"
```

服务器长期配置可在“此电脑 → 属性 → 高级系统设置 → 环境变量”中新建用户变量或系统变量。

### 4.2 关闭 AI 或调整行为

在 `settings.py` 的 AI 配置区：

```python
AI_ASSISTANT_ENABLED = False   # 关闭悬浮窗
AI_RAG_ENABLED = False         # 关闭系统知识检索
AI_WEB_ENABLED = False         # 关闭联网检索
AI_TEMPERATURE = 0.85          # 回答自由度
AI_MAX_TOKENS = 900            # 单次回答长度上限
```

## 5. 系统功能

- 登录页账号栏支持输入与候选列表；
- 用户注册、登录、忘记密码页面；
- 首页、未登录首页、路线详情、搜索结果；
- 用户画像、热门推荐、个人中心；
- 管理后台；
- 路线图片扩展名兜底：数据库记录为 `.jpg` 时，自动尝试同名 `.png` 等格式；
- 登录页与主页图片路径修复。

## 6. 常见问题

**Q：启动后浏览器打不开？**  
确认命令行窗口保持打开，且访问 `http://127.0.0.1:8000`。

**Q：提示 MySQL 连接失败？**  
确认 MySQL 已启动，端口与 `settings.py` 一致。本机如需 MySQL 8 与 5.7 并存，请让本系统使用 3307。

**Q：页面没有 AI 悬浮窗？**  
确认 `AI_ASSISTANT_ENABLED = True`，并重启 Django。`runserver` 对 `settings.py` 的改动建议手动重启。

**Q：AI 提示未配置 Key？**  
说明后端没有读取到 `DEEPSEEK_API_KEY`。检查 `local_settings.py` 是否位于 `Travel/TravelRecommendationSystem/`，或检查环境变量是否已在启动 Django 的窗口中生效。

**Q：路线图片不显示？**  
仓库未包含 `media/` 大文件。请把原始 `media/` 目录放到 `Travel/media/`。

**Q：能否用 GitHub Pages 运行？**  
不能。GitHub Pages 只托管静态页面，无法运行 Django 和 MySQL。GitHub 仓库用于下载源码和版本管理。

## 7. 说明文件整合

原先分散的 `本地启动说明.txt`、`AI助手配置说明.txt`、`RAG配置说明.txt`、`联网检索与口吻优化说明.txt`、`主页图片修复说明.txt` 与部署 PDF 的内容，已整合进本 `README.md`。历史细节可通过 Git 提交记录查看。
