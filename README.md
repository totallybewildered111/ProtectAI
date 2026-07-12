# ProtectAI

ProtectAI 是面向创作者的 AI 图片发布前防护平台。项目通过内容自适应扰动、频域水印、可见版权标识和压缩适配，为公开发布的图片增加可追溯信息并提高未经授权复用的成本，同时尽量维持视觉质量。项目用于 TRAE AI 创造力大赛初赛 Demo。

> **能力边界**：ProtectAI 不承诺绝对阻止 Stable Diffusion 等模型训练、图片抓取或盗用。当前版本是保护思路与交互流程的工程原型，效果会受到模型、训练流程、二次处理方式和参数设置影响。

## 在线体验

**Demo 地址**：http://124.71.18.202/protectai/

**GitHub 仓库**：https://github.com/totallybewildered111/ProtectAI

## 当前版本

- 应用版本：`v0.4.0-dev`
- GitHub 版本：`v0.4.0-dev`
- 版本来源：正式版本以 GitHub tag / Release 为准；尚未建立 tag 的开发版本使用 `dev@短提交号` 标记。
- 页面右上角版本号可打开更新内容；每个新版本首次访问时会自动显示一次更新弹窗。

每次发布都应同步更新前端 `APP_RELEASE` 中的版本号、日期、GitHub 引用和更新条目，并创建同名 GitHub tag / Release，避免页面版本与仓库版本不一致。

## 功能亮点

- **多层保护算法**：内容自适应扰动 + DCT 频域隐形水印 + 可见版权层 + 压缩适配
- **增强版 DCT 水印**：8 对低频系数嵌入、CRC-16 校验、重复编码 6x、自适应 margin
- **水印提取验证**：支持上传图片验证是否含 ProtectAI 水印，确认版权归属
- **客观质量评估**：实时显示 PSNR（峰值信噪比）和 SSIM（结构相似性）指标
- **三档保护强度**：轻度 / 标准 / 强保护，创作者可根据发布场景灵活选择
- **批量处理工作流**：支持一次选择多张图片，逐张显示处理状态、结果和质量指标
- **可解释保护评分**：随保护强度展示可见保护、频域水印、压缩后保留、观感影响和综合评分
- **处理过程可视化**：中央进度窗口显示当前文件、完成比例、已用时间和动态预计剩余时间
- **任务中断与错误诊断**：可停止当前浏览器请求并跳过剩余任务；错误信息包含 HTTP 状态、服务器原因和处理建议
- **预览生命周期管理**：选择新批次或清空列表时同步清除前端结果预览，不删除服务器输出文件
- **鲁棒性测试套件**：18 项攻击测试（JPEG 压缩、缩放、模糊、裁剪、噪声、旋转）
- **Web 在线使用**：无需安装，浏览器直接上传处理
- **Qt 桌面版 GUI**：PySide6 桌面应用，本地选择图片并预览
- **输出管理工具**：提供 Web 管理后台和 Qt 输出图片管理器
- **运行与上传日志**：旋转记录服务事件、请求 ID、处理耗时、质量指标和上传结果

## Web 使用流程

1. 选择或拖入一批 JPG、PNG、WebP 图片。
2. 选择轻度、标准或强保护，并查看对应保护效果评分。
3. 点击“批量生成保护图”，在中央进度窗口查看当前文件、进度和预计时间。
4. 处理过程中可点击“中断当前处理”；已完成结果会保留，未开始任务会跳过。
5. 在结果区查看 PSNR / SSIM、放大预览，并单张或批量下载。
6. 选择新一批图片或点击“清空列表”会清除浏览器中的旧预览，但不会删除服务器 `outputs/` 文件。

### 保护效果评分

| 模式  | 可见保护 | 频域水印 | 压缩后保留 | 观感影响 | 综合评分     |
| --- | ---- | ---- | ----- | ---- | --------:|
| 轻度  | 较低   | 较低   | 中     | 很低   | 58 / 100 |
| 标准  | 中    | 中    | 较高    | 低    | 72 / 100 |
| 强保护 | 高    | 较高   | 高     | 中    | 86 / 100 |

评分是基于当前算法层级和预设参数的解释性指标，用于展示强度之间的相对差异，不代表第三方认证或绝对防护概率。

## 鲁棒性测试结果

| 攻击场景     | light   | standard | strong  |
| -------- |:-------:|:--------:|:-------:|
| JPEG Q85 | 通过      | 通过       | 通过      |
| JPEG Q75 | 通过      | 通过       | 通过      |
| JPEG Q50 | -       | 通过       | 通过      |
| JPEG Q30 | -       | -        | 通过      |
| 缩放 0.50x | 通过      | 通过       | 通过      |
| 模糊 7x7   | 通过      | 通过       | 通过      |
| 噪声 σ=50  | -       | 通过       | 通过      |
| **通过率**  | **56%** | **67%**  | **72%** |
| PSNR     | 30.5 dB | 29.6 dB  | 28.2 dB |
| SSIM     | 0.910   | 0.839    | 0.732   |

## 项目结构

```text
.
├─ index.html                       # 单文件离线 HTML Demo
├─ ProtectAI_报名展示.html          # 比赛报名展示页
├─ ProtectAI.icon.png               # 应用图标源文件
└─ protectai-backend
   ├─ app                           # FastAPI Web 服务与保护算法
   │  ├─ main.py                    # API 路由（/protect, /watermark/embed, /watermark/extract）
   │  ├─ image_processor.py          # 多层保护算法核心
   │  ├─ core/
   │  │  ├─ watermark.py             # 增强版 DCT 水印（嵌入 + 提取）
   │  │  └─ quality.py               # PSNR / SSIM 质量评估
   │  └─ templates/
   │     ├─ index.html               # 批量处理 Web 前端
   │     └─ admin.html               # 保护图管理后台
   ├─ tests/
   │  └─ test_watermark_robustness.py # 18 项鲁棒性测试
   ├─ assets                        # 桌面版图标资源
   ├─ desktop_gui.py                # Qt 桌面版 GUI（PySide6）
   ├─ output_manager.py             # Qt 输出图片管理工具
   ├─ Dockerfile                    # Docker 部署配置
   ├─ docker-compose.yml            # 容器编排
   ├─ requirements-server.txt       # 服务器部署依赖
   ├─ build_desktop_exe.bat         # Windows exe 打包脚本
   ├─ run_desktop_gui.bat           # 桌面版运行脚本
   └─ README.md                     # 后端与桌面版详细说明
├─ server-handover-operations-guide.md # 服务器交接与运维说明
└─ README.md                        # 项目总览
```

## 快速运行

### Web 版（本地开发）

```powershell
cd protectai-backend
.\venv\Scripts\uvicorn.exe app.main:app --reload
```

浏览器访问：http://127.0.0.1:8000

### 桌面版

```powershell
cd protectai-backend
.\venv\Scripts\python.exe desktop_gui.py
```

### 鲁棒性测试

```powershell
cd protectai-backend
# 标准强度测试
.\venv\Scripts\python.exe -m tests.test_watermark_robustness --strength standard --size 512
# 三档强度对比
.\venv\Scripts\python.exe -m tests.test_watermark_robustness --strength all --size 512
```

### 服务器部署

```powershell
cd protectai-backend
docker compose up -d
```

## API 接口

| 接口                             | 方法     | 功能                                 |
| ------------------------------ | ------ | ---------------------------------- |
| `/`                            | GET    | Web 前端页面                           |
| `/protect`                     | POST   | 多层保护处理，返回保护图 + X-PSNR / X-SSIM 响应头 |
| `/watermark/embed`             | POST   | 增强版 DCT 水印嵌入，返回 JSON 含质量指标         |
| `/watermark/extract`           | POST   | 增强版 DCT 水印提取，返回版权信息与置信度            |
| `/admin`                       | GET    | 输出图片管理页面，需要管理令牌                    |
| `/admin/api/files`             | GET    | 列出服务器输出图片，需要管理令牌                   |
| `/admin/api/file/{filename}`   | GET    | 下载指定输出图片，需要管理令牌                    |
| `/admin/api/delete/{filename}` | DELETE | 删除指定输出图片，需要管理令牌                    |
| `/admin/api/clear`             | DELETE | 清空输出图片，需要管理令牌                      |

## 批处理与中断说明

Web 端按顺序提交每张图片，因此进度百分比以“已完成文件数 / 本批文件数”计算。首张图片完成后，页面会根据当前批次平均耗时动态估算剩余时间；不同尺寸和内容复杂度会造成估算波动。

“中断当前处理”使用浏览器 `AbortController` 取消当前 HTTP 等待并停止后续任务。如果服务器已经进入 OpenCV / DCT 计算阶段，断开浏览器请求不一定能立即终止服务器 CPU 计算，服务端任务可能仍需短暂时间结束。

## 技术栈

- **后端框架**：FastAPI + Uvicorn
- **图像处理**：OpenCV、NumPy
- **质量评估**：PSNR、SSIM
- **桌面 GUI**：PySide6 (Qt 6)
- **模板引擎**：Jinja2
- **部署**：Docker、Caddy 反向代理、systemd
- **前端**：HTML、CSS、原生 JavaScript

## 多层保护算法

1. **内容自适应扰动层**：基于 Canny 边缘和局部纹理强度，在纹理/边缘区域增强扰动，平坦区域减弱。B/G/R 三通道采用不同扰动方向。
2. **DCT 频域隐形水印层**：YCrCb 空间 Y 通道 8x8 分块 DCT，选择 8 对低频系数嵌入版权 hash bit，重复编码 6 次，CRC-16 校验。
3. **可见版权层**：角落水印 + 斜向重复水印 + 强保护边缘提示条。
4. **压缩适配层**：模拟 JPEG 质量 85 压缩，提高社交平台发布后稳定性。

## 服务器运行与安全

- 在线服务由 FastAPI + Uvicorn 运行，Caddy 将 `/protectai/` 反向代理到服务端口 `8000`。
- 上传文件最大 10 MB；超大图片会按最大边长 3000 px、总像素约 9 MP 自动缩放。
- 上传临时文件在请求结束后清理；上传和输出目录按时间及数量执行自动清理。
- `logs/protectai.log` 记录通用运行信息，`logs/uploads.log` 记录可解析的上传与处理事件；运行日志不会提交到 Git。
- 管理后台必须通过环境变量 `PROTECTAI_ADMIN_TOKEN` 设置随机强令牌，不应依赖源码默认值，也不要把令牌写入 README、日志或 Git。
- 当前 1.7 GiB 内存服务器曾在大图处理时出现 OOM，生产使用前仍需继续降低中间数组峰值并限制并发。

## 版本与分支

- `main`：稳定展示版本。
- `dev`：当前开发与服务器验证分支，包含批量处理界面、进度与预计时间、中断、详细错误、管理后台和日志增强。
- 推荐流程：在 `dev` 完成测试后创建 Pull Request 合并到 `main`，发布版本时使用 Git tag / GitHub Release 标记。

线上部署目录应记录对应 Git 提交号，并在覆盖文件前创建备份，确保可以按版本回退。

## 参赛说明

ProtectAI 面向创作者在公开发布图片前的防护场景。随着 AIGC 和爬虫抓取能力增强，摄影、插画、设计图等原创图片可能被未经授权传播或用于模型训练。ProtectAI 提供低门槛、可视化的发布前防护流程，通过可见标识与可提取水印增强版权提示和追溯能力，并探索内容扰动对未经授权训练流程的影响。

项目定位不是替代法律版权保护，而是作为创作者版权意识和发布前处理流程的工具原型。

## 后续计划

- 优化大图处理的内存占用，加入服务端任务队列和真正的计算任务取消机制。
- 将批处理改为任务 API，通过 WebSocket 或 SSE 返回阶段级真实进度。
- 增强 DCT 水印提取、攻击测试和自动化回归报告。
- 增加版权文本、用户 ID、输出格式和 JPEG/WebP 质量配置。
- 完善账号、权限、限流、HTTPS 和管理令牌配置。
- 为 Windows 桌面版提供签名安装包和 GitHub Release 下载。
