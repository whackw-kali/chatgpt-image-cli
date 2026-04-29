# ChatGPT Image CLI — 逆向工程完整解析

> 通过浏览器 OAuth 实现 ChatGPT gpt-image-2 免费图片生成。无需 API Key，复刻 OpenClaw 认证流程。

---

## 目录

1. [发现与逆向过程](#1-发现与逆向过程)
2. [技术架构总览](#2-技术架构总览)
3. [认证流程详解](#3-认证流程详解)
4. [API 调用详解](#4-api-调用详解)
5. [Token 管理机制](#5-token-管理机制)
6. [完整通信数据流](#6-完整通信数据流)
7. [使用方法](#7-使用方法)
8. [故障排除](#8-故障排除)

---

## 1. 发现与逆向过程

### 1.1 背景

OpenClaw 是一个 AI Agent 工具，支持通过浏览器 OAuth 登录 ChatGPT 账号，使用 `gpt-image-2` 模型免费生成图片。授权后 OpenClaw 将 token 存储在本地，调用时无需再次认证。

### 1.2 逆向目标

从 OpenClaw 的认证和调用流程中提取关键信息，实现独立的图片生成工具，不依赖 OpenClaw 本身。

### 1.3 逆向步骤

```
步骤 1: 找到 OpenClaw 的 token 存储位置
  ~/.openclaw/agents/main/agent/auth-profiles.json

步骤 2: 分析 token 数据结构
  - access_token: OAuth access token
  - refresh_token: 用于刷新 access_token
  - expires: 过期时间（毫秒时间戳）
  - provider: "openai-codex"
  - type: "oauth"

步骤 3: 抓取 OpenClaw 的网络请求
  - 通过 openclaw infer image generate 命令
  - 抓包分析 HTTP 请求头、请求体、响应格式

步骤 4: 提取关键信息
  - Auth Base URL: https://auth.openai.com
  - Client ID: app_EMoamEEZ73f0CkXaXp7hrann
  - Redirect URI: http://localhost:1455/auth/callback
  - Codex API: https://chatgpt.com/backend-api/codex/responses
  - Scope: openid profile email offline_access
```

### 1.4 逆向结果

| 组件 | 发现的值 |
|------|---------|
| Client ID | `app_EMoamEEZ73f0CkXaXp7hrann` |
| Auth Base | `https://auth.openai.com` |
| Token Endpoint | `https://auth.openai.com/oauth/token` |
| Authorize Endpoint | `https://auth.openai.com/oauth/authorize` |
| Codex API | `https://chatgpt.com/backend-api/codex/responses` |
| 认证方式 | OAuth PKCE (Proof Key for Code Exchange) |

---

## 2. 技术架构总览

```
┌─────────────────────────────────────────────────────────────────┐
│                         用户空间                                  │
│  ┌──────────────┐    ┌─────────────────┐    ┌──────────────┐  │
│  │   浏览器      │◄──►│  本地 HTTP Server │◄──►│ OAuth 授权页  │  │
│  │ (手动操作)    │    │  (localhost:1455) │    │ auth.openai  │  │
│  └──────────────┘    └─────────────────┘    └──────────────┘  │
│                              ▲                                   │
│                              │ 回调携带 code                      │
│  ┌──────────────┐           │              ┌────────────────┐  │
│  │ chatgpt_     │───────────┘              │  OpenClaw      │  │
│  │ image.py     │◄─────────────────────────│  auth-profiles │  │
│  │ (本工具)      │   读取/写入 token        │  .json         │  │
│  └──────┬───────┘                          └────────────────┘  │
│         │                                                      │
│         │ 带着 access_token 调用 API                            │
└─────────┼──────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                     ChatGPT API 空间                             │
│  ┌──────────────────────────────┐   ┌────────────────────────┐ │
│  │ POST /oauth/token            │   │ POST /backend-api/     │ │
│  │ (换取 token)                 │   │ codex/responses        │ │
│  └──────────────────────────────┘   │ (生成图片)             │ │
│                                      └────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. 认证流程详解

### 3.1 两种认证方式

#### 方式 A：复用 OpenClaw Token（推荐）

OpenClaw 已完成 OAuth 登录，token 存储在 `~/.openclaw/agents/main/agent/auth-profiles.json`。直接读取使用。

```
OpenClaw 登录 → 读取 token → 直接调用 API
```

#### 方式 B：独立 OAuth 登录

完整 PKCE OAuth 2.0 流程，无需 OpenClaw。

```
1. 生成 PKCE 参数
2. 启动本地 HTTP Server
3. 打开浏览器授权页
4. 用户授权
5. 交换 code 获取 token
6. 保存 token
```

### 3.2 PKCE OAuth 详细流程

```
┌──────────────────────────────────────────────────────────────────┐
│                      PKCE OAuth 流程图                           │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Client (本工具)                  Auth Server          Browser   │
│      │                              │                   │        │
│      │  1. 生成 code_verifier        │                   │        │
│      │     (64字节随机字符串)         │                   │        │
│      │                               │                   │        │
│      │  2. 计算 code_challenge       │                   │        │
│      │     = BASE64URL(SHA256(      │                   │        │
│      │         code_verifier))       │                   │        │
│      │                               │                   │        │
│      │  3. 启动本地 HTTP Server      │                   │        │
│      │     监听 localhost:1455       │                   │        │
│      │                               │                   │        │
│      │  4. 构造授权 URL              │                   │        │
│      │  ─────────────────────────►  │                   │        │
│      │     client_id=...             │                   │        │
│      │     code_challenge=...        │                   │        │
│      │     redirect_uri=...          │                   │        │
│      │     scope=openid profile...   │                   │        │
│      │     state=随机防CSRF           │                   │        │
│      │                               │                   │        │
│      │                               │  5. 显示登录页     │        │
│      │                               │◄──────────────────│        │
│      │                               │                   │        │
│      │                               │  6. 用户登录授权   │        │
│      │                               │◄──────────────────│        │
│      │                               │                   │        │
│      │  7. 重定向到                 │                   │        │
│      │     localhost:1455/auth       │                   │        │
│      │     ?code=xxx&state=yyy      │                   │        │
│      │◄────────────────────────────│                   │        │
│      │                               │                   │        │
│      │  8. 用 code + code_verifier  │                   │        │
│      │     换取 token                │                   │        │
│      │  ─────────────────────────►  │                   │        │
│      │     grant_type=authorization │                   │        │
│      │     _code                     │                   │        │
│      │     client_id=...             │                   │        │
│      │     code=xxx                  │                   │        │
│      │     code_verifier=yyy        │                   │        │
│      │     redirect_uri=...          │                   │        │
│      │                               │                   │        │
│      │  9. 获取 token响应            │                   │        │
│      │     access_token              │                   │        │
│      │     refresh_token             │                   │        │
│      │     expires_in                │                   │        │
│      │◄─────────────────────────────│                   │        │
│      │                               │                   │        │
│      │  10. 保存 token到本地文件      │                   │        │
│      │      ~/.chatgpt_image_        │                   │        │
│      │      tokens.json              │                   │        │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

### 3.3 code_verifier 和 code_challenge 生成规则

```python
import base64
import hashlib
import secrets

# 1. 生成 64 字节的随机字符串
code_verifier = secrets.token_urlsafe(64)
# 结果示例: "X9Fj7...（约88个字符）"

# 2. SHA256 哈希
code_verifier_hash = hashlib.sha256(code_verifier.encode()).digest()

# 3. Base64URL 编码（去除 padding）
code_challenge = base64.urlsafe_b64encode(code_verifier_hash).decode().rstrip("=")
# 结果示例: "eXc7...（约43个字符）"
```

### 3.4 授权 URL 构造

```python
params = {
    "response_type": "code",
    "client_id": "app_EMoamEEZ73f0CkXaXp7hrann",
    "redirect_uri": "http://localhost:1455/auth/callback",
    "scope": "openid profile email offline_access",
    "code_challenge": code_challenge,        # 上面计算的
    "code_challenge_method": "S256",          # 固定值
    "state": secrets.token_hex(16),          # 防 CSRF 随机数
    "id_token_add_organizations": "true",
    "codex_cli_simplified_flow": "true",
    "originator": "chatgpt-image-cli",
}

auth_url = f"https://auth.openai.com/oauth/authorize?{urllib.parse.urlencode(params)}"
```

### 3.5 Token 交换请求

```python
# POST https://auth.openai.com/oauth/token
data = {
    "grant_type": "authorization_code",
    "client_id": "app_EMoamEEZ73f0CkXaXp7hrann",
    "code": authorization_code,           # 回调收到的 code
    "code_verifier": code_verifier,        # 之前生成的
    "redirect_uri": "http://localhost:1455/auth/callback",
}

# 响应
{
    "access_token": "eyJhbG...",          # JWT token
    "refresh_token": "rt_aaM7...",        # 刷新 token
    "expires_in": 3600,                   # 有效期（秒）
    "token_type": "Bearer"
}
```

---

## 4. API 调用详解

### 4.1 图片生成 API

```
POST https://chatgpt.com/backend-api/codex/responses
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: text/event-stream
```

### 4.2 请求体结构

```json
{
    "model": "gpt-5.5",
    "input": [{
        "role": "user",
        "content": [
            {"type": "input_text", "text": "一只可爱的橘猫"}
        ]
    }],
    "instructions": "You are an image generation assistant.",
    "tools": [{"type": "image_generation"}],
    "store": false,
    "stream": true
}
```

**关键字段说明：**

| 字段 | 说明 |
|------|------|
| `model` | 内部模型名，实际映射到 `gpt-image-2` |
| `input[].content[].type` | 固定为 `input_text` |
| `input[].content[].text` | 图片描述（prompt） |
| `tools[].type` | 固定为 `image_generation`，触发图片生成 |
| `stream` | `true` 表示 SSE 流式响应 |

### 4.3 SSE 流式响应解析

ChatGPT 返回的是 Server-Sent Events（SSE）格式，每个事件是一行 `data: {...}`：

```python
# 响应示例（多个 data 行）
data: {"type": "response.created", "response": {"id": "resp_xxx"}}
data: {"type": "response.output_item.done", "item": {"type": "image_generation_call", "result": "<base64_png_data>"}}
data: {"type": "response.completed", "response": {"output": [...]}}
data: [DONE]
```

**需要提取的关键事件：**

```python
for line in response:
    line = line.decode("utf-8").strip()

    if not line.startswith("data: "):
        continue

    event = json.loads(line[6:])  # 去掉 "data: " 前缀

    # 图片生成完成事件
    if event.get("type") == "response.output_item.done":
        item = event.get("item", {})
        if item.get("type") == "image_generation_call":
            image_base64 = item.get("result")
            image_data = base64.b64decode(image_base64)
            # 保存图片
```

### 4.4 完整 SSE 解析流程图

```
┌─────────────────────────────────────────────┐
│           SSE 流响应解析流程                  │
├─────────────────────────────────────────────┤
│                                             │
│  1. 逐行读取响应                            │
│     │                                       │
│     ▼                                       │
│  2. 是 "data: " 开头吗？                    │
│     │ 否 → 跳过                             │
│     │ 是 → 解析 JSON                        │
│     │                                       │
│     ▼                                       │
│  3. 解析 event.type                         │
│     │                                       │
│     ├── "response.created"                  │
│     │   └── 记录 response_id                │
│     │                                       │
│     ├── "response.output_item.done"         │
│     │   └── 检查 item.type                  │
│     │       └── "image_generation_call"    │
│     │           └── 提取 result (base64)   │
│     │               └── base64.b64decode()  │
│     │                   └── 保存为 PNG      │
│     │                                       │
│     ├── "response.completed"                │
│     │   └── 最终确认，结束循环               │
│     │                                       │
│     └── "error" / "response.failed"        │
│         └── 打印错误信息                    │
│                                             │
│  4. 遇到 "data: [DONE]" → 完成             │
│                                             │
└─────────────────────────────────────────────┘
```

---

## 5. Token 管理机制

### 5.1 Token 数据结构

```python
@dataclass
class TokenData:
    access_token: str      # OAuth access token，调用 API 用
    refresh_token: str     # 刷新 token，过期时用来换新的 access_token
    expires_at: float      # 过期时间（Unix 时间戳，秒）
```

### 5.2 Token 存储位置

| 位置 | 说明 | 优先级 |
|------|------|--------|
| `~/.openclaw/agents/main/agent/auth-profiles.json` | OpenClaw 存储的 token | 优先读取 |
| `~/.chatgpt_image_tokens.json` | 本工具独立存储的 token | 次优先 |

### 5.3 Token 验证逻辑

```python
def is_token_valid(tokens: TokenData) -> bool:
    """检查 token 是否还有效（提前 60 秒判定过期）"""
    return time.time() < (tokens.expires_at - 60)
```

### 5.4 Token 刷新流程

```
┌─────────────────────────────────────────────────────┐
│               Token 刷新流程                         │
├─────────────────────────────────────────────────────┤
│                                                      │
│  1. 调用 API，收到 401 Unauthorized                  │
│     │                                               │
│     ▼                                               │
│  2. 检测到 access_token 过期                         │
│     │                                               │
│     ▼                                               │
│  3. 用 refresh_token 换新 access_token              │
│     POST https://auth.openai.com/oauth/token        │
│     {                                               │
│       "grant_type": "refresh_token",                │
│       "refresh_token": "<refresh_token>",          │
│       "client_id": "app_EMoamEEZ73f0CkXaXp7hrann"  │
│     }                                               │
│     │                                               │
│     ▼                                               │
│  4. 获取新 token                                    │
│     {                                               │
│       "access_token": "eyJhbG...",                 │
│       "refresh_token": "rt_aaM7...",               │
│       "expires_in": 3600                           │
│     }                                               │
│     │                                               │
│     ▼                                               │
│  5. 更新本地 token 文件                              │
│     ├── 如果用的是 OpenClaw token                   │
│     │   └── 回写到 auth-profiles.json              │
│     └── 如果用的是独立 token                        │
│         └── 回写到 ~/.chatgpt_image_tokens.json    │
│     │                                               │
│     ▼                                               │
│  6. 用新 access_token 重试 API 调用                 │
│                                                      │
└─────────────────────────────────────────────────────┘
```

### 5.5 OpenClaw Token 文件格式

路径：`~/.openclaw/agents/main/agent/auth-profiles.json`

```json
{
  "profiles": {
    "openai-codex:joel.duqiong@gmail.com": {
      "type": "oauth",
      "provider": "openai-codex",
      "access": "eyJhbGc...",
      "refresh": "rt_aaM74...",
      "expires": 1778338608095,
      "email": "joel.duqiong@gmail.com"
    }
  }
}
```

**注意**：`expires` 是毫秒时间戳，其他地方通常用秒。

---

## 6. 完整通信数据流

### 6.1 独立 OAuth 登录完整流程

```
用户执行 python chatgpt_image.py login

───────────────────────────────────────────────────────────────

Step 1: 生成 PKCE 参数
  code_verifier = "X9Fj7...（64字节随机）"
  code_challenge = BASE64URL(SHA256(code_verifier))
  state = "a1b2c3...（32字节随机）"

Step 2: 启动本地 HTTP Server
  监听: http://localhost:1455/auth/callback
  等待: authorization_code + state

Step 3: 打开浏览器授权页
  URL: https://auth.openai.com/oauth/authorize?
    response_type=code
    &client_id=app_EMoamEEZ73f0CkXaXp7hrann
    &redirect_uri=http://localhost:1455/auth/callback
    &scope=openid+profile+email+offline_access
    &code_challenge=eXc7...
    &code_challenge_method=S256
    &state=a1b2c3...
    &id_token_add_organizations=true
    &codex_cli_simplified_flow=true
    &originator=chatgpt-image-cli

Step 4: 用户在浏览器中登录 ChatGPT 并授权

Step 5: 浏览器重定向
  → http://localhost:1455/auth/callback?
    code=authorization_code_here
    &state=a1b2c3...

Step 6: HTTP Server 收到回调，提取 code 和 state

Step 7: 验证 state（防止 CSRF）

Step 8: 交换 token
  POST https://auth.openai.com/oauth/token
  Content-Type: application/x-www-form-urlencoded

  grant_type=authorization_code
  &client_id=app_EMoamEEZ73f0CkXaXp7hrann
  &code=authorization_code_here
  &code_verifier=X9Fj7...
  &redirect_uri=http://localhost:1455/auth/callback

Step 9: 获取响应
  HTTP/1.1 200 OK
  {
    "access_token": "eyJhbGc...",
    "refresh_token": "rt_aaM74Vumrxe5CP8IJ...",
    "expires_in": 3600,
    "token_type": "Bearer"
  }

Step 10: 计算过期时间
  expires_at = time.time() + 3600

Step 11: 保存 token
  写入 ~/.chatgpt_image_tokens.json
  {
    "access_token": "eyJhbGc...",
    "refresh_token": "rt_aaM74Vumrxe5CP8IJ...",
    "expires_at": 1777483596.5
  }
```

### 6.2 图片生成完整流程

```
用户执行 python chatgpt_image.py generate "一只橘猫" -o cat.png

───────────────────────────────────────────────────────────────

Step 1: 加载 token（优先级：OpenClaw → 本地）

Step 2: 检查 token 是否过期
  当前时间 > expires_at - 60 ?
  是 → 刷新 token
  否 → 继续

Step 3: 构造 API 请求
  POST https://chatgpt.com/backend-api/codex/responses
  Authorization: Bearer eyJhbGc...
  Content-Type: application/json
  Accept: text/event-stream

  Body:
  {
    "model": "gpt-5.5",
    "input": [{
      "role": "user",
      "content": [{"type": "input_text", "text": "一只橘猫"}]
    }],
    "instructions": "You are an image generation assistant.",
    "tools": [{"type": "image_generation"}],
    "store": false,
    "stream": true
  }

Step 4: 发送请求，等待 SSE 流响应

Step 5: 解析 SSE 流
  data: {"type": "response.created", "response": {"id": "resp_xxx"}}
  data: {"type": "response.output_item.done", "item": {"type": "image_generation_call", "result": "<base64>"}}
  data: {"type": "response.completed", "response": {"output": [...]}}
  data: [DONE]

Step 6: 提取 base64 数据
  base64_str = "iVBORw0KGgo..."
  image_bytes = base64.b64decode(base64_str)

Step 7: 保存图片
  写入 cat.png (PNG 格式)

Step 8: 返回成功
  打印 "Saved: cat.png"
```

---

## 7. 使用方法

### 7.1 安装

```bash
git clone https://github.com/joel-duqiong/chatgpt-image-cli.git
cd chatgpt-image-cli
```

### 7.2 独立 OAuth 登录（首次）

```bash
python chatgpt_image.py login
```

**流程示意：**
```
$ python chatgpt_image.py login

Starting browser OAuth flow...

Opening browser for authentication...
If browser doesn't open, go to:
https://auth.openai.com/oauth/authorize?...

Waiting for authentication callback...
[浏览器打开 ChatGPT 登录页]
[用户输入账号密码，点击授权]
[本地 server 收到回调]

Authentication complete.
Login successful! Tokens saved.
```

### 7.3 使用 OpenClaw Token（如已登录）

如果 OpenClaw 已完成 ChatGPT 登录，直接使用：

```bash
python chatgpt_image.py generate "一只橘猫" -o cat.png
```

### 7.4 生成命令参数

```bash
# 基本用法
python chatgpt_image.py generate "描述" -o 输出.png

# 指定数量（最多4张）
python chatgpt_image.py generate "描述" -n 4 -o output.png

# 指定尺寸
python chatgpt_image.py generate "描述" --size 3840x2160 -o output.png
```

| 参数 | 说明 |
|------|------|
| `prompt` | 图片描述（必填）|
| `-o, --output` | 输出文件路径 |
| `-n, --count` | 生成数量（1-4，默认1）|
| `--size` | 输出尺寸，如 1024x1024, 3840x2160 |

### 7.5 查看状态

```bash
python chatgpt_image.py status
```

输出示例：
```
OpenClaw: Logged in as eyJhbG...NiIs...
  Token expires in 14310.2 minutes.
Own token: Logged in.
  Token expires in 58.3 minutes.
```

### 7.6 完整使用示例

```bash
# 1. 首次登录
$ python chatgpt_image.py login

# 2. 生成单张图片
$ python chatgpt_image.py generate "埃舍尔风格迷宫，白色大理石+金色装饰，暮色天空" -o maze.png

# 3. 生成4张图片
$ python chatgpt_image.py generate "赛博朋克城市" -n 4 -o cyberpunk.png

# 4. 检查 token 状态
$ python chatgpt_image.py status

# 5. 生成竖版图片
$ python chatgpt_image.py generate "瀑布风景" --size 2160x3840 -o waterfall.png
```

---

## 8. 故障排除

### 8.1 "fetch failed | other side closed"

**原因**：OAuth token 已过期

**解决**：
```bash
python chatgpt_image.py login
```

### 8.2 "Token expired"

**原因**：access_token 过期

**解决**：
```bash
# 如果用的是 OpenClaw token
openclaw browser open https://chat.openai.com
# 重新登录一次

# 如果用的是独立 token
python chatgpt_image.py login
```

### 8.3 "State mismatch"

**原因**：OAuth CSRF state 不匹配（可能被攻击或浏览器多开）

**解决**：重新执行 `login`

### 8.4 浏览器没自动打开

**原因**：headless 环境或浏览器配置问题

**解决**：手动复制命令输出的 URL 到浏览器打开

### 8.5 端口被占用

**原因**：localhost:1455 已被占用

**解决**：脚本会自动找空闲端口（逻辑在 `find_free_port()`），如仍有问题检查防火墙

---

## 附录：关键代码片段

### A. PKCE 生成

```python
import base64
import hashlib
import secrets

def generate_pkce():
    code_verifier = secrets.token_urlsafe(64)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).decode().rstrip("=")
    return code_verifier, code_challenge
```

### B. Token 刷新

```python
def refresh_token(refresh_token: str) -> dict:
    data = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": "app_EMoamEEZ73f0CkXaXp7hrann",
    }).encode()

    req = urllib.request.Request(
        "https://auth.openai.com/oauth/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )

    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())
```

### C. 图片生成请求

```python
import urllib.request
import json

request_body = {
    "model": "gpt-5.5",
    "input": [{
        "role": "user",
        "content": [{"type": "input_text", "text": "一只橘猫"}]
    }],
    "instructions": "You are an image generation assistant.",
    "tools": [{"type": "image_generation"}],
    "store": False,
    "stream": True
}

headers = {
    "Authorization": "Bearer <access_token>",
    "Content-Type": "application/json",
    "Accept": "text/event-stream"
}

req = urllib.request.Request(
    "https://chatgpt.com/backend-api/codex/responses",
    data=json.dumps(request_body).encode(),
    headers=headers,
    method="POST"
)

with urllib.request.urlopen(req, timeout=300) as resp:
    # resp 是 SSE 流，逐行读取
    for line in resp:
        ...
```

---

## 项目信息

- **主脚本**：`chatgpt_image.py`
- **技能文档**：`skill/SKILL.md`
- **Token 存储**：
  - OpenClaw: `~/.openclaw/agents/main/agent/auth-profiles.json`
  - 本工具: `~/.chatgpt_image_tokens.json`
