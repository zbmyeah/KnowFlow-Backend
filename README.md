# KnowFlow Backend 服务端

## 环境要求

- Python 3.11+
- Node.js 18+（前端 Expo）
- Android 设备或模拟器（运行移动端）
- [ngrok](https://ngrok.com/) 账号（用于公网访问本地服务）

---

## 一、后端启动

### 1. 创建虚拟环境并安装依赖

```bash
cd D:\KnowFlow
python -m venv .venv
.venv\Scripts\activate
cd backend
pip install -r requirements.txt
```

主要依赖包括：

| 类别 | 包名 | 用途 |
|---|---|---|
| Web 框架 | fastapi, uvicorn | API 服务 |
| AI / LLM | langchain, langgraph, openai, ollama, zhipuai | Agent、RAG、模型调用 |
| 向量库 | chromadb, langchain-chroma | 笔记向量存储与检索 |
| 文档解析 | docling | PDF/DOCX 解析 |
| 数据校验 | pydantic | 请求/响应模型 |
| 异步数据库 | aiosqlite | Agent 对话记忆持久化 |

### 2. 启动服务端

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

- `--reload`：代码修改后自动重启（开发模式）
- `--host 0.0.0.0`：监听所有网络接口（ngrok 需要）
- `--port 8000`：服务端口

启动后访问 `http://localhost:8000/health` 确认返回 `{"status": "ok"}`。

---

## 二、ngrok 隧道配置

由于移动端 App 需要通过公网访问本地后端，使用 ngrok 建立 HTTPS 隧道。

### 1. 安装与登录

从 [ngrok.com](https://ngrok.com/download) 下载 Windows 版本，或使用包管理器安装。然后登录：

```bash
ngrok config add-authtoken <你的 authtoken>
```

### 2. 启动隧道

```bash
ngrok http 8000
```

启动后会显示类似以下内容：

```
Forwarding  https://xxxx-xxx-xxx.ngrok-free.app -> http://localhost:8000
```

复制 `https://xxxx-xxx-xxx.ngrok-free.app` 这个地址，后面需要配置到前端。

> **注意**：ngrok 免费版每次重启后 URL 会变化。如果需要固定域名，可以在 ngrok 控制台申请静态域名（免费版可申请 1 个），然后使用：
> ```bash
> ngrok http --domain=你的固定域名.ngrok-free.app 8000
> ```

---

## 三、前端启动

### 1. 配置 API 地址

编辑 `knowflow-mobile\.env`，将 `API_BASE_URL` 设为 ngrok 提供的 HTTPS 地址：

```
API_BASE_URL="https://你的隧道地址.ngrok-free.app"
```

### 2. 安装依赖

```bash
cd knowflow-mobile
npm install
```

### 3. 启动 Expo

```bash
npx expo start
```

启动后会显示二维码。在 Android 设备上安装 **Expo Go** App，扫描二维码即可运行。注意：启动Expo后运行设备需要与电脑处于同一WIFI环境下。（如果构建独立APK则无需位于同一网络环境）

> 如果需要构建独立 APK（脱离 Expo Go 运行），执行：
> ```bash
> cd knowflow-mobile
> eas build --platform android --profile preview
> ```
> 构建完成后，EAS 会返回一个下载链接，APK 可直接安装到 Android 设备。
> 注意：EAS 免费版每月有一定额度，单次构建约 10-15 分钟。
> 由于 .env 中的 API_BASE_URL 不会自动打进云构建，需要在 eas.json 的 production profile 中指定：
"production": {
  "autoIncrement": true,
  "env": {
    "API_BASE_URL": "https://你的ngrok固定域名.ngrok-free.app"
  }
}
---

## 四、快速验证

1. 确保后端运行在 `http://localhost:8000`（`/health` 返回 ok）
2. 确保 ngrok 隧道已建立（浏览器访问 ngrok 地址 + `/health` 返回 ok）
3. 打开移动端 App，注册账号 → 登录 → 上传一篇 PDF/DOCX → 等待优化完成
4. 进入"聊天"页，提问笔记相关内容，验证 RAG 问答是否正常

---

## 五、登录页配置项说明

| 配置项 | 说明 |
|---|---|
| 用户名 / 密码 | 注册时创建，登录时校验 |
| 云端模型 | 需填写 API Key、Base URL、模型名称 |
| Ollama 本地模型 | 需填写 Endpoint（默认 `http://localhost:11434`）和模型名称（如 `qwen2.5:7b`） |
| ZhipuAI API Key | 用于向量嵌入（embedding-3 模型），两种模式都必须填写 |

> 使用 Ollama 本地模型时，需先在电脑上安装 [Ollama](https://ollama.com/) 并拉取模型：
> ```bash
> ollama pull qwen2.5:7b
> ```

---

## 六、目录说明

```
backend\
├── main.py                     # 启动入口
├── requirements.txt
├── users\                      # 用户数据 (user_info.json, library.json, avatar.*)
├── chroma_databases\           # Chroma 向量库（每用户一个目录）
├── agent_memory\               # Agent 对话记忆（SQLite，每用户一个 db）
├── polished_notes\             # 润色产物（_polished.docx / _polished.md）
├── tmp_uploads\                # 管道处理临时文件
└── app\
    ├── server.py               # FastAPI 应用工厂
    ├── config.py               # 全局配置
    ├── agent.py                # LangGraph Agent（RAG 工具 + 系统提示词）
    ├── vectorstore.py          # Chroma 向量存储初始化
    ├── api\
    │   ├── routes_user.py      # 用户相关接口（11 个端点）
    │   └── routes_parse.py     # 文档处理与问答接口（9 个端点）
    ├── schemas\                # Pydantic 请求/响应模型
    └── services\               # 业务逻辑
        ├── user_store.py       # 用户 CRUD
        ├── docling_parser.py   # 文档解析
        ├── image_enhance.py    # 图片增强
        ├── polish.py           # LLM 文本润色
        ├── generate_docx.py    # DOCX 合成
        ├── rag_add.py          # 向量库写入
        ├── rag_delete.py       # 向量库删除
        └── set_global_settings.py  # 用户设置加载
```
