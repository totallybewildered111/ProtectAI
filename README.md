# ProtectAI

ProtectAI 是面向创作者的 AI 图片发布前防护平台，通过多层保护算法在图片中嵌入不可见水印，干扰 Stable Diffusion 等 AI 绘画模型的训练数据质量，同时保持图片视觉质量。项目用于 TRAE AI 创造力大赛。

## 在线体验

**Demo 地址**：http://124.71.18.202/protectai/

**GitHub 仓库**：https://github.com/totallybewildered111/ProtectAI

## 功能亮点

- **多层保护算法**：内容自适应扰动 + DCT 频域隐形水印 + 可见版权层 + 压缩适配
- **增强版 DCT 水印**：8 对低频系数嵌入、CRC-16 校验、重复编码 6x、自适应 margin
- **水印提取验证**：支持上传图片验证是否含 ProtectAI 水印，确认版权归属
- **客观质量评估**：实时显示 PSNR（峰值信噪比）和 SSIM（结构相似性）指标
- **三档保护强度**：轻度 / 标准 / 强保护，创作者可根据发布场景灵活选择
- **鲁棒性测试套件**：18 项攻击测试（JPEG 压缩、缩放、模糊、裁剪、噪声、旋转）
- **Web 在线使用**：无需安装，浏览器直接上传处理
- **Qt 桌面版 GUI**：PySide6 桌面应用，本地选择图片并预览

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
   │     └─ index.html               # Web 前端页面
   ├─ tests/
   │  └─ test_watermark_robustness.py # 18 项鲁棒性测试
   ├─ assets                        # 桌面版图标资源
   ├─ desktop_gui.py                # Qt 桌面版 GUI（PySide6）
   ├─ Dockerfile                    # Docker 部署配置
   ├─ docker-compose.yml            # 容器编排
   ├─ requirements-server.txt       # 服务器部署依赖
   ├─ build_desktop_exe.bat         # Windows exe 打包脚本
   ├─ run_desktop_gui.bat           # 桌面版运行脚本
   └─ README.md                     # 后端与桌面版详细说明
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

| 接口                   | 方法   | 功能                                 |
| -------------------- | ---- | ---------------------------------- |
| `/`                  | GET  | Web 前端页面                           |
| `/protect`           | POST | 多层保护处理，返回保护图 + X-PSNR / X-SSIM 响应头 |
| `/watermark/embed`   | POST | 增强版 DCT 水印嵌入，返回 JSON 含质量指标         |
| `/watermark/extract` | POST | 增强版 DCT 水印提取，返回版权信息与置信度            |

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

## 参赛说明

ProtectAI 面向创作者在公开发布图片前的防护场景。随着 AIGC 和爬虫抓取能力增强，摄影、插画、设计图等原创图片可能被未经授权传播或用于模型训练。ProtectAI 提供低门槛、可视化的发布前防护流程，通过不可见水印保护版权，并干扰 AI 模型训练数据质量。

项目定位不是替代法律版权保护，而是作为创作者版权意识和发布前处理流程的工具原型。
