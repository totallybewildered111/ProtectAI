# ProtectAI Backend

ProtectAI 后端服务，提供 FastAPI Web 接口、多层保护算法核心、增强版 DCT 水印和鲁棒性测试。

## 在线体验

**Demo 地址**：http://124.71.18.202/protectai/

## 快速运行

### Web 版（本地开发）

```powershell
cd G:\ProtectAI\protectai-backend
.\venv\Scripts\uvicorn.exe app.main:app --reload
```

浏览器访问：http://127.0.0.1:8000

### 桌面版

```powershell
cd G:\ProtectAI\protectai-backend
.\venv\Scripts\python.exe desktop_gui.py
```

首次运行桌面版前需要安装 Qt 依赖：

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
```

### 鲁棒性测试

```powershell
# 标准强度测试
.\venv\Scripts\python.exe -m tests.test_watermark_robustness --strength standard --size 512

# 三档强度对比
.\venv\Scripts\python.exe -m tests.test_watermark_robustness --strength all --size 512

# 指定图片测试
.\venv\Scripts\python.exe -m tests.test_watermark_robustness --image path/to/image.jpg --strength strong
```

### 服务器部署

```powershell
cd G:\ProtectAI\protectai-backend
docker compose up -d
```

## API 接口

| 接口 | 方法 | 功能 |
|------|------|------|
| `/` | GET | Web 前端页面 |
| `/protect` | POST | 多层保护处理，返回保护图 + X-PSNR / X-SSIM 响应头 |
| `/watermark/embed` | POST | 增强版 DCT 水印嵌入，返回 JSON 含质量指标 |
| `/watermark/extract` | POST | 增强版 DCT 水印提取，返回版权信息与置信度 |

### 接口示例

```bash
# 图片保护
curl -X POST -F "file=@image.jpg" -F "strength=standard" http://localhost:8000/protect

# 水印嵌入
curl -X POST -F "file=@image.jpg" -F "strength=standard" http://localhost:8000/watermark/embed

# 水印提取
curl -X POST -F "file=@image.jpg" http://localhost:8000/watermark/extract
```

## 多层保护算法

图片保护流程由四层组成：

### 1. 内容自适应扰动层

- 使用 OpenCV 计算灰度图、Canny 边缘图和局部纹理强度
- 在纹理区域和边缘区域增加扰动，在平坦区域减少扰动
- 扰动由低频场和中频场混合生成，不使用单纯随机噪声
- B/G/R 三个颜色通道采用不同扰动方向，降低被简单去噪完全消除的概率

### 2. DCT 频域隐形水印层（增强版）

- 将图像转换到 YCrCb 空间，对亮度 Y 通道进行 8x8 分块 DCT
- 选择 8 对低频系数嵌入版权 hash bit（量化步长 ≤ 29，避开高频和 DC）
- 每个信息位重复编码 6 次，通过多数投票抵抗噪声
- CRC-16 校验确保提取数据完整性
- 自适应 margin：基于块方差调整嵌入强度，纹理区域嵌入更强
- 支持水印提取验证，含置信度评估和偏移搜索

### 3. 可见版权层

- 添加角落版权水印
- 标准/强保护模式下添加斜向重复水印
- 强保护模式下添加底部边缘版权提示条
- 水印透明度随轻度、标准、强保护逐级提升

### 4. 压缩适配层

- 生成保护图后模拟 JPEG 质量 85 的压缩
- 再输出最终保护图，提高图片发布到社交平台后的稳定性

## 鲁棒性测试结果

| 攻击场景 | light | standard | strong |
|---------|:-----:|:--------:|:-----:|
| JPEG Q85 | 通过 | 通过 | 通过 |
| JPEG Q75 | 通过 | 通过 | 通过 |
| JPEG Q50 | - | 通过 | 通过 |
| JPEG Q30 | - | - | 通过 |
| 缩放 0.75x | 通过 | 通过 | 通过 |
| 缩放 0.50x | 通过 | 通过 | 通过 |
| 模糊 3x3 | 通过 | 通过 | 通过 |
| 模糊 5x5 | 通过 | 通过 | 通过 |
| 模糊 7x7 | 通过 | 通过 | 通过 |
| 噪声 σ=10 | 通过 | 通过 | 通过 |
| 噪声 σ=25 | - | 通过 | 通过 |
| 噪声 σ=50 | - | 通过 | 通过 |
| **通过率** | **56%** | **67%** | **72%** |
| PSNR | 30.5 dB | 29.6 dB | 28.2 dB |
| SSIM | 0.910 | 0.839 | 0.732 |

## 质量评估

使用 PSNR 和 SSIM 两个客观指标评估保护后图片质量：

- **PSNR（峰值信噪比）**：越高越好，> 35 dB 人眼基本不可见
- **SSIM（结构相似性）**：越高越好，> 0.95 视觉质量优秀
- 评分基于 SSIM 自动判定观感等级：优秀 / 良好 / 可接受 / 明显失真

## 项目结构

```text
protectai-backend
├─ app
│  ├─ __init__.py
│  ├─ main.py                        # FastAPI 路由与接口
│  ├─ image_processor.py             # 多层保护算法核心
│  ├─ core/
│  │  ├─ __init__.py
│  │  ├─ watermark.py                # 增强版 DCT 水印（嵌入 + 提取）
│  │  └─ quality.py                  # PSNR / SSIM 质量评估
│  └─ templates/
│     └─ index.html                  # Web 前端页面
├─ tests/
│  ├─ __init__.py
│  └─ test_watermark_robustness.py   # 18 项鲁棒性测试
├─ assets                           # 桌面版图标资源
├─ desktop_gui.py                   # Qt 桌面版 GUI（PySide6）
├─ Dockerfile                       # Docker 部署配置
├─ docker-compose.yml               # 容器编排
├─ requirements-server.txt          # 服务器部署依赖
├─ requirements-desktop.txt         # 桌面版依赖
├─ build_desktop_exe.bat           # Windows exe 打包脚本
├─ run_desktop_gui.bat             # 桌面版运行脚本
└─ README.md
```

## 技术栈

- **后端框架**：FastAPI + Uvicorn
- **图像处理**：OpenCV、NumPy
- **质量评估**：PSNR、SSIM
- **桌面 GUI**：PySide6 (Qt 6)
- **模板引擎**：Jinja2
- **文件上传**：python-multipart
- **部署**：Docker、Caddy 反向代理、systemd
- **前端**：HTML、CSS、原生 JavaScript

## Qt 桌面版与 exe 打包

桌面版功能：

- 本地选择图片并预览原图
- 选择轻度、标准、强保护三档
- 调用同一套多层保护算法生成保护图
- 显示原图与保护图对比
- 显示真实 PSNR / SSIM 质量评分和观感等级
- 将保护图保存到本地

打包为 Windows exe：

```powershell
.\build_desktop_exe.bat
```

打包完成后，程序位置为 `dist\ProtectAI\ProtectAI.exe`。

桌面版使用 `PySide6` 编写 GUI，使用 `PyInstaller` 打包，复用 `app/image_processor.py` 中的算法，不依赖 FastAPI 后端服务。

当前 Windows 打包脚本适配 Qt SDK 路径 `G:\Qt\6.11.1\mingw_64\bin`，如 Qt 安装位置变化需同步修改 `build_desktop_exe.bat` 和 `run_desktop_gui.bat` 中的 `QT_ROOT`。

## 服务器防护机制

- **文件大小限制**：上传最大 10 MB
- **图片像素限制**：单边最大 3000 px，总像素最大 9 MP
- **OOM 保护**：MemoryError 捕获返回友好提示
- **自动清理**：上传文件请求后删除，outputs 目录 24h 过期、最多 50 文件
- **全局异常处理**：未捕获异常不暴露堆栈
- **请求日志**：每个请求带 request_id，记录耗时、质量指标、处理阶段
