# 星星情绪瓶子 · 两人共享版

## 这是什么
一个可以把心情折成星星存进瓶子的互动网页应用。支持两人共享同一个瓶子——你写的星星对方能看到，对方写的你也能看到。

## 功能
- 四种情绪特效：开心（金星雨+流星）、难过（蓝雨）、生气（红雨）、想我（粉色爱心）
- 两人共享：创建瓶子后生成邀请码，发给朋友，对方输入邀请码加入
- 实时同步：每 3 秒轮询，对方写的信自动出现在你的瓶子里
- 本地缓存：离线也能写信，上线后自动同步
- PWA：可添加到手机桌面，点开直接是内容（全屏，无浏览器地址栏）

## 快速开始（本地体验）

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 启动服务
```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

### 3. 打开使用
- 电脑：浏览器访问 `http://127.0.0.1:8000/star-bottle.html`
- 手机：手机和电脑连同一个 WiFi，访问 `http://你的电脑IP:8000/star-bottle.html`

### 4. 创建 / 加入瓶子
- A：输入昵称 → 点「创建我的瓶子」→ 获得邀请码 → 点「进入瓶子」
- B：输入昵称 → 输入 A 的邀请码 → 点「加入朋友的瓶子」→ 进入瓶子

### 5. 添加到手机桌面（PWA）
- iPhone Safari：打开页面 → 底部分享按钮 →「添加到主屏幕」
- Android Chrome：打开页面 → 菜单 →「添加到主屏幕」
- 之后点桌面图标直接进入，全屏体验，像原生 App

## 部署到云上（让朋友远程访问）

### 方式一：Railway / Render（免费 PaaS，推荐）
1. 把整个目录上传到 GitHub
2. 在 Railway 或 Render 创建新项目，选择这个仓库
3. 设置启动命令：`uvicorn main:app --host 0.0.0.0 --port $PORT`
4. 部署后获得公网域名，分享给朋友即可

### 方式二：自己的服务器（VPS）
1. 把整个目录上传到服务器
2. 安装依赖：`pip install -r requirements.txt`
3. 启动：`uvicorn main:app --host 0.0.0.0 --port 8000`
4. 用 Nginx 反代到 80/443 端口（可选，配 HTTPS）

## 文件说明
| 文件 | 作用 |
|---|---|
| `main.py` | 后端服务（FastAPI + SQLite） |
| `star-bottle.html` | 前端页面（单文件，含全部样式和逻辑） |
| `sw.js` | Service Worker（离线缓存 + PWA） |
| `manifest.json` | PWA 配置（桌面图标、全屏模式） |
| `bottle.db` | SQLite 数据库（运行时自动生成） |
| `requirements.txt` | Python 依赖 |
| `bg-photo.jpg` | 背景图 |
| `icon-*.png` | App 图标 |

## 技术栈
- 前端：原生 HTML/CSS/JS，无框架依赖
- 后端：FastAPI + uvicorn + SQLite（标准库，无需外部数据库）
- 同步：短轮询（3秒）+ 增量同步
- PWA：manifest + Service Worker

## 注意事项
- 数据存在服务器的 SQLite 里，更换服务器需要迁移 `bottle.db`
- 每个瓶子限两人加入
- 邀请码 6 位，区分大小写（实际全大写）
- 信件写完后不可编辑正文，只能补写"情绪消解"
