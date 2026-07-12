# ProtectAI Web 管理页面说明

## 1. 概述

ProtectAI 的 Web 管理页面用于远程管理服务器 `outputs/` 目录中的保护图片，支持浏览、查看、下载、删除等操作。页面通过隐藏 URL + Token 双重机制保护，普通用户无法访问。

## 2. 访问方式

### 在线访问

```
http://124.71.18.202/protectai/admin?token=protectai-admin-2026
```

### Token 说明

| 配置项 | 默认值 | 修改方式 |
|--------|--------|----------|
| `PROTECTAI_ADMIN_TOKEN` | `protectai-admin-2026` | 服务器环境变量或 systemd 服务文件 |

**自定义 Token**：编辑 `/etc/systemd/system/protectai.service`，在 `Environment` 中添加：

```ini
[Service]
Environment=PROTECTAI_ADMIN_TOKEN=your-custom-token
```

修改后执行：

```bash
systemctl daemon-reload
systemctl restart protectai
```

## 3. 安全机制

| 层级 | 说明 |
|------|------|
| **隐藏 URL** | `/protectai/admin` 不在任何公开页面中链接，普通用户无法发现 |
| **Token 验证** | 访问页面和调用 API 都需验证 token，无 token 返回 403 |
| **API 依赖注入** | 所有管理 API 通过 `Depends(_verify_admin)` 保护，header 或 query 均可传 token |
| **常量时间比较** | 使用 `secrets.compare_digest` 防止时序攻击 |

### Token 传递方式

管理页面访问和 API 调用支持两种方式传递 token：

- **Query 参数**：`?token=protectai-admin-2026`
- **Header**：`X-Admin-Token: protectai-admin-2026`

## 4. 功能列表

| 功能 | 说明 |
|------|------|
| **浏览** | 网格缩略图展示 outputs/ 中所有图片，按修改时间倒序 |
| **查看** | 点击图片放大查看原图 |
| **下载** | 下载选中的图片到本地 |
| **删除** | 删除单张图片（带确认对话框） |
| **清空全部** | 一键清空所有输出图片（带确认对话框） |
| **刷新** | 重新加载文件列表 |

## 5. API 接口

### 获取文件列表

```http
GET /admin/api/files
Header: X-Admin-Token: protectai-admin-2026
```

响应：

```json
{
  "files": [
    {
      "name": "protected_standard_xxx.png",
      "size": 1234567,
      "modified": "2026-07-10T22:46:50",
      "url": "admin/api/file/protected_standard_xxx.png?token=..."
    }
  ],
  "total_size": 8400000
}
```

### 获取缩略图

```http
GET /admin/api/thumb/{filename}?token=protectai-admin-2026
```

### 获取/下载原图

```http
GET /admin/api/file/{filename}?token=protectai-admin-2026
```

### 删除单个文件

```http
DELETE /admin/api/file/{filename}
Header: X-Admin-Token: protectai-admin-2026
```

### 清空全部

```http
DELETE /admin/api/files
Header: X-Admin-Token: protectai-admin-2026
```

## 6. 服务器管理

### 服务管理

```bash
# 查看服务状态
systemctl status protectai

# 启动服务
systemctl start protectai

# 停止服务
systemctl stop protectai

# 重启服务
systemctl restart protectai

# 查看实时日志
journalctl -u protectai -f
```

### 目录结构

```
/root/protectai/
├── app/
│   ├── main.py              # FastAPI 应用入口
│   ├── image_processor.py    # 图像处理核心
│   ├── core/
│   │   ├── watermark.py      # DCT 水印
│   │   └── quality.py        # PSNR/SSIM
│   └── templates/
│       ├── index.html        # 前端主页
│       └── admin.html        # 管理页面
├── uploads/                  # 临时上传目录（处理后自动删除）
├── outputs/                  # 保护图片输出目录（24h自动清理）
├── logs/
│   ├── protectai.log         # 通用运行日志（5MB轮转，保留5份）
│   └── uploads.log           # 上传记录日志（10MB轮转，保留10份）
├── venv/                     # Python 虚拟环境
└── output_manager.py         # 桌面 GUI 管理工具
```

### 日志查看

```bash
# 查看运行日志
tail -50 /root/protectai/logs/protectai.log

# 查看上传记录
tail -20 /root/protectai/logs/uploads.log

# 实时跟踪日志
tail -f /root/protectai/logs/protectai.log
```

### Caddy 反向代理

```bash
# Caddy 配置文件位置
/etc/caddy/Caddyfile

# 重载 Caddy 配置
systemctl reload caddy

# 查看 Caddy 日志
journalctl -u caddy -f
```

### outputs 目录管理

```bash
# 查看目录大小
du -sh /root/protectai/outputs/

# 查看文件数量
ls /root/protectai/outputs/ | wc -l

# 列出最近的文件
ls -lt /root/protectai/outputs/ | head -20

# 手动清理超过 24 小时的文件
find /root/protectai/outputs/ -type f -mmin +1440 -delete
```

## 7. 本地桌面管理工具

除了 Web 管理页面，项目还提供本地桌面 GUI 工具 `output_manager.py`：

```bash
cd g:\ProtectAI\protectai-backend
venv\Scripts\python.exe output_manager.py
```

功能与 Web 管理页面类似，但运行在本地桌面环境，适合直接在开发机上使用。

## 8. 相关代码位置

| 文件 | 说明 |
|------|------|
| [app/main.py](file:///g:/ProtectAI/protectai-backend/app/main.py) | 后端入口，管理路由和 Token 验证 |
| [app/templates/admin.html](file:///g:/ProtectAI/protectai-backend/app/templates/admin.html) | 管理页面前端 |
| [app/templates/index.html](file:///g:/ProtectAI/protectai-backend/app/templates/index.html) | 用户主页前端 |
| [output_manager.py](file:///g:/ProtectAI/protectai-backend/output_manager.py) | 本地桌面 GUI 工具 |
