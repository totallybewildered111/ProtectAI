# ProtectAI

ProtectAI 是面向创作者的 AI 图片发布前防护工具，提供 FastAPI Web Demo、单文件 HTML Demo 和 Qt 桌面版 GUI。项目用于 TRAE AI 创造力大赛初赛展示，核心能力是对上传图片生成多层保护版本。

## 功能亮点

- 图片上传、原图预览、保护图生成与下载
- 轻度、标准、强保护三档模式
- 可见版权水印、斜向重复水印、边缘版权提示条
- 内容自适应扰动：基于边缘与局部纹理增强保护
- DCT 频域隐形水印：在亮度通道中频系数嵌入版权信息
- JPEG 质量 85 压缩适配，提升社交平台发布后的稳定性
- 保护强度评分与鲁棒性测试说明
- Qt 桌面版支持本地选择图片、预览、生成和保存

## 项目结构

```text
.
├─ index.html                       # 单文件离线 HTML Demo
├─ ProtectAI_报名展示.html          # 比赛报名展示页
├─ ProtectAI.icon.png               # 应用图标源文件
└─ protectai-backend
   ├─ app                           # FastAPI Web Demo 与保护算法
   ├─ assets                        # 桌面版图标资源
   ├─ desktop_gui.py                # Qt 桌面版 GUI
   ├─ build_desktop_exe.bat         # Windows exe 打包脚本
   ├─ run_desktop_gui.bat           # 桌面版运行脚本
   ├─ requirements-desktop.txt      # 桌面版依赖
   └─ README.md                     # 后端与桌面版详细说明
```

## 快速运行

Web 版：

```powershell
cd protectai-backend
.\venv\Scripts\uvicorn.exe app.main:app --reload
```

桌面版源码运行：

```powershell
cd protectai-backend
.\venv\Scripts\python.exe desktop_gui.py
```

打包 Windows exe：

```powershell
cd protectai-backend
.\build_desktop_exe.bat
```

## 说明

本工具不承诺绝对阻止 AI 训练或图片盗用，目标是通过可见版权提示、内容自适应扰动、频域水印和压缩适配，提高未经授权使用成本，并帮助创作者建立发布前防护意识。
