# ProtectAI

ProtectAI 是面向 TRAE AI 创造力大赛初赛的图片发布前防护 Demo。项目保留 FastAPI + HTML 的轻量结构，提供图片上传、原图预览、保护强度选择、保护图生成、前后对比、下载和风险提示等完整演示流程。

## 运行方式

进入后端目录：

```powershell
cd G:\ProtectAI\protectai-backend
```

使用项目自带虚拟环境启动：

```powershell
.\venv\Scripts\uvicorn.exe app.main:app --reload
```

浏览器访问：

```text
http://127.0.0.1:8000
```

## Qt 桌面版与 exe 打包

项目也提供 Qt 桌面 GUI：

```powershell
cd G:\ProtectAI\protectai-backend
.\venv\Scripts\python.exe desktop_gui.py
```

桌面版功能：

- 本地选择图片并预览原图。
- 选择轻度、标准、强保护三档。
- 调用同一套多层保护算法生成保护图。
- 显示原图与保护图对比。
- 显示保护强度评分和鲁棒性测试说明。
- 将保护图保存到本地。

首次运行桌面版前需要安装 Qt 和打包依赖：

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
```

打包为 Windows exe：

```powershell
.\build_desktop_exe.bat
```

打包完成后，程序位置通常为：

```text
dist\ProtectAI\ProtectAI.exe
```

说明：桌面版使用 `PySide6` 编写 GUI，使用 `PyInstaller` 打包。生成的 exe 会复用 `app/image_processor.py` 中的 OpenCV 多层保护算法，不依赖 FastAPI 后端服务。

当前 Windows 打包脚本已适配本机 Qt SDK 路径：

```text
G:\Qt\6.11.1\mingw_64\bin
```

脚本会在运行时自动把该目录加入 `PATH`，并设置 `QT_PLUGIN_PATH`。如果 Qt 安装位置变化，需要同步修改 `build_desktop_exe.bat` 和 `run_desktop_gui.bat` 中的 `QT_ROOT`。

桌面版图标来自：

```text
G:\ProtectAI\ProtectAI.icon.png
```

打包前会使用项目内的 `assets/ProtectAI.ico` 作为 exe 图标，并把 `assets/ProtectAI.icon.png` 打包进程序目录用于窗口图标显示。

如果需要重新安装依赖，可参考当前 Demo 使用的主要依赖：

```powershell
pip install fastapi uvicorn jinja2 python-multipart opencv-python numpy pillow
```

## 功能说明

- 图片上传：支持选择或拖拽上传 JPG、PNG、WebP 等常见图片格式。
- 原图预览：上传后立即在页面中展示原图。
- 保护强度选择：提供轻度、标准、强保护三档。
- 保护图生成：点击按钮后调用 FastAPI 接口，执行多层保护算法并生成保护版。
- 前后对比：页面并排展示原图和保护图，方便比赛演示。
- 下载保护图：生成后可直接下载处理结果。
- 保护说明：解释可见水印、纹理扰动、频域水印和压缩适配的作用。
- 风险提示：明确 Demo 不能承诺绝对阻止盗用或 AI 训练。

## 多层保护算法

当前 Demo 的图片保护流程由四层组成：

1. 可见版权层
   - 添加角落版权水印。
   - 标准/强保护模式下添加斜向重复水印。
   - 强保护模式下添加底部边缘版权提示条。
   - 水印透明度随轻度、标准、强保护逐级提升。

2. 内容自适应扰动层
   - 使用 OpenCV 计算灰度图、Canny 边缘图和局部纹理强度。
   - 在纹理区域和边缘区域增加扰动，在平坦区域减少扰动。
   - 扰动由低频场和中频场混合生成，不使用单纯随机噪声。
   - B/G/R 三个颜色通道采用不同扰动方向，降低被简单去噪完全消除的概率。

3. DCT 频域隐形水印层
   - 将图像转换到 YCrCb 空间，对亮度 Y 通道进行 8x8 分块 DCT。
   - 根据版权文本和用户标识生成 hash bit 序列。
   - 修改每个块的中频 DCT 系数对，嵌入隐形水印信息。
   - 避开低频系数，减少肉眼可见损伤。

4. 压缩适配层
   - 生成保护图后模拟 JPEG 质量 85 的压缩。
   - 再输出最终保护图，提高图片发布到社交平台后的稳定性。

## 技术栈

- 后端框架：FastAPI
- 页面渲染：Jinja2Templates
- 图片处理：OpenCV、NumPy
- 文件上传：python-multipart
- 前端：HTML、CSS、原生 JavaScript
- 运行服务：Uvicorn

## 项目结构

```text
protectai-backend
├─ app
│  ├─ __init__.py
│  ├─ main.py
│  ├─ image_processor.py
│  └─ templates
│     └─ index.html
├─ uploads
├─ outputs
├─ venv
└─ README.md
```

## 参赛说明

本 Demo 面向创作者在公开发布图片前的基础防护场景。随着 AIGC 和爬虫抓取能力增强，摄影、插画、设计图、自媒体封面等原创图片可能被未经授权传播、复用或用于模型训练。

ProtectAI 希望提供一个低门槛、可视化、易演示的发布前防护流程：创作者上传图片，选择防护强度，生成带轻量扰动和保护标识的版本，并通过前后对比理解防护效果和风险边界。

项目定位不是替代法律版权保护，也不承诺彻底阻止 AI 训练，而是作为创作者版权意识和发布前处理流程的工具原型。

## 后续计划

- 增加批量图片处理能力。
- 支持自定义可见水印内容、位置、透明度和样式。
- 在图片元数据中写入版权声明。
- 增加更专业的对抗扰动算法与质量评估指标。
- 提供处理历史记录和多版本下载。
- 部署为在线服务，方便普通创作者直接使用。
