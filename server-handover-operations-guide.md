# 华为云服务器接手运维手册

更新时间: 2026-07-10  
服务器: 华为云 ECS  
公网 IP: `124.71.18.202`  
系统: Ubuntu 22.04.5 LTS  
配置: 约 1 核 / 2 线程, 1.7 GiB 内存, 40 GiB 系统盘, 2 GiB Swap

## 1. 当前服务总览

| 服务 | 状态 | 入口 | 说明 |
|---|---|---|---|
| FileBrowser 私人网盘 | 已部署 | `http://124.71.18.202/` | 主要文件管理入口 |
| Memos 轻量笔记 | 已部署 | SSH 隧道访问 | 暂无域名，不直接公网暴露 |
| 监控面板 | 已部署 | `http://124.71.18.202/monitor/` | Basic Auth 保护 |
| 备份面板 | 已部署 | `http://124.71.18.202/backup/` | Basic Auth 保护 |
| 自动备份 | 已部署 | systemd timer | 每天 03:30 左右执行 |
| Caddy | 已部署 | 80/443 | 反向代理入口 |
| Swap | 已配置 | `/swapfile` | 2 GiB |

## 2. 登录服务器

使用你的 root 密码或你后续配置的 SSH key 登录:

```bash
ssh root@124.71.18.202
```

建议尽快改为自己的长期 SSH key，并关闭 root 密码登录。

## 3. 重要路径

```text
/root/filebrowser/                         # 服务主目录
/root/filebrowser/docker-compose.yml       # Docker Compose 编排
/root/filebrowser/Caddyfile                # Caddy 反向代理配置
/root/filebrowser/files/                   # FileBrowser 网盘文件区
/root/filebrowser/memos/                   # Memos 数据库目录
/root/filebrowser/monitor/                 # 监控面板静态文件
/root/filebrowser/backup-panel/            # 备份管理面板静态文件
/root/server-plan/logs/                    # 运维维护日志
/root/server-plan/scripts/                 # 运维脚本
/root/backups/services/                    # 服务器本地备份包
```

## 4. 密码和认证信息

FileBrowser 管理员密码:

```bash
cat /root/filebrowser/ADMIN_PASSWORD.txt
```

监控面板和备份面板 Basic Auth:

```bash
cat /root/filebrowser/MONITOR_BASIC_AUTH.txt
```

注意: 不要把这些密码截图、提交到 Git、放进公开文档或发到聊天里。

## 5. 常用服务命令

进入服务目录:

```bash
cd /root/filebrowser
```

查看容器状态:

```bash
docker ps
docker compose ps
```

启动全部服务:

```bash
docker compose up -d
```

重启全部服务:

```bash
docker compose restart
```

重启单个服务:

```bash
docker compose restart caddy
docker compose restart filebrowser
docker compose restart memos
```

查看日志:

```bash
docker logs --tail 100 caddy
docker logs --tail 100 filebrowser
docker logs --tail 100 memos
```

## 6. FileBrowser 操作

访问:

```text
http://124.71.18.202/
```

登录:

```text
用户名: admin
密码: 查看 /root/filebrowser/ADMIN_PASSWORD.txt
```

备份包可在 FileBrowser 中查看:

```text
/_backups
```

当前没有 HTTPS，不建议上传特别敏感的数据。

## 7. Memos 操作

Memos 当前只绑定服务器本机端口:

```text
127.0.0.1:5230
```

本机访问方式是 SSH 隧道。在你的 Windows PowerShell 中执行:

```powershell
ssh -L 5230:127.0.0.1:5230 root@124.71.18.202
```

保持 SSH 窗口打开，然后浏览器访问:

```text
http://127.0.0.1:5230/
```

首次进入后创建 Memos 管理员账号。

## 8. 监控面板

访问:

```text
http://124.71.18.202/monitor/
```

账号密码:

```bash
cat /root/filebrowser/MONITOR_BASIC_AUTH.txt
```

监控面板每 60 秒刷新一次，由 systemd timer 生成:

```bash
systemctl status server-monitor-panel.timer
systemctl start server-monitor-panel.service
journalctl -u server-monitor-panel.service -n 50 --no-pager
```

## 9. 自动备份

备份管理面板:

```text
http://124.71.18.202/backup/
```

备份脚本:

```text
/root/server-plan/scripts/backup-services.sh
```

手动执行一次备份:

```bash
bash /root/server-plan/scripts/backup-services.sh
```

查看自动备份定时器:

```bash
systemctl status services-backup.timer
```

查看备份日志:

```bash
tail -n 50 /root/backups/services/backup.log
```

查看备份包:

```bash
ls -lh /root/backups/services
ls -lh /root/filebrowser/files/_backups
```

校验备份包:

```bash
cd /root/backups/services
sha256sum -c services_YYYYMMDD_HHMMSS.tar.gz.sha256
```

查看备份包内容:

```bash
tar -tzf services_YYYYMMDD_HHMMSS.tar.gz | less
```

备份策略:

```text
每天 03:30 左右执行
保留最近 7 天
最多保留最近 10 份
排除密码文件、备份目录自身、Caddy 内部证书缓存
```

## 10. Swap 状态

查看 Swap:

```bash
free -h
swapon --show
```

当前配置:

```text
/swapfile 2 GiB
vm.swappiness=20
vm.vfs_cache_pressure=50
```

配置文件:

```text
/etc/fstab
/etc/sysctl.d/99-z-swap-tuning.conf
```

## 11. 维护日志

主日志目录:

```bash
ls -lh /root/server-plan/logs
```

当前主要日志:

```bash
less /root/server-plan/logs/2026-06-27-filebrowser-private-cloud.md
```

以后每次重要操作建议追加记录:

```bash
nano /root/server-plan/logs/2026-06-27-filebrowser-private-cloud.md
```

## 12. 安全建议

马上建议做:

1. 更换 root 密码。
2. 配置你自己的 SSH key。
3. 创建普通 sudo 用户。
4. 禁止 root 密码登录。
5. 购买域名后启用 HTTPS。
6. 定期把 `_backups` 下载到本地电脑。

更换 root 密码:

```bash
passwd
```

创建普通用户示例:

```bash
adduser ops
usermod -aG sudo ops
```

查看 SSH 配置:

```bash
nano /etc/ssh/sshd_config
```

后续建议目标:

```text
PermitRootLogin prohibit-password
PasswordAuthentication no
PubkeyAuthentication yes
```

修改 SSH 前一定要确保新用户和 SSH key 能登录，避免把自己锁在服务器外。

## 13. 域名购买后的改造

建议域名规划:

```text
cloud.yourdomain.com  -> FileBrowser
memos.yourdomain.com  -> Memos
monitor.yourdomain.com 或 /monitor/ -> 监控
backup.yourdomain.com 或 /backup/ -> 备份面板
```

域名 A 记录指向:

```text
124.71.18.202
```

然后修改:

```bash
nano /root/filebrowser/Caddyfile
docker compose restart caddy
```

Caddy 会自动申请 HTTPS 证书。

## 14. 到期前迁移清单

服务器到期前至少提前 7 天做:

1. 手动执行一次备份。
2. 下载 `/root/filebrowser/files/_backups` 中最新备份包。
3. 导出 `/root/filebrowser/docker-compose.yml`。
4. 导出 `/root/filebrowser/Caddyfile`。
5. 导出 `/root/server-plan/logs/`。
6. 在本地或新服务器演练恢复。

推荐命令:

```bash
bash /root/server-plan/scripts/backup-services.sh
ls -lh /root/filebrowser/files/_backups
```

## 15. 当前最小恢复思路

新服务器上安装 Docker 和 Docker Compose 后:

```bash
mkdir -p /root/restore
cd /root/restore
tar -xzf services_YYYYMMDD_HHMMSS.tar.gz
cp -a root/filebrowser /root/filebrowser
cp -a root/server-plan /root/server-plan
cd /root/filebrowser
docker compose up -d
```

然后检查:

```bash
docker ps
curl http://127.0.0.1/
curl http://127.0.0.1:5230/
```

## 16. 日常检查命令

```bash
uptime
free -h
df -h
docker ps
systemctl status services-backup.timer
systemctl status server-monitor-panel.timer
```

如果服务异常，优先看:

```bash
cd /root/filebrowser
docker compose ps
docker logs --tail 100 caddy
docker logs --tail 100 filebrowser
docker logs --tail 100 memos
```

## 17. 不要随便执行的危险命令

不要对这些目录执行 `rm -rf`:

```text
/root/filebrowser
/root/server-plan
/root/backups
/etc
/var/lib/docker
/
```

执行删除前先确认:

```bash
pwd
ls -la
```

重要操作前先备份:

```bash
bash /root/server-plan/scripts/backup-services.sh
```

