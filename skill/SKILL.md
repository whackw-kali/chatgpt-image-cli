---
name: chatgpt-image-cli
description: Generate images using ChatGPT's gpt-image-2 via OAuth. Reverse-engineered from OpenClaw's ChatGPT Codex flow. Use when user wants free image generation through ChatGPT without API key.
---

# ChatGPT Image CLI — AI Agent Skill

## 快速使用

```bash
# 生成图片
python ~/hermesAgent/chatgpt-image-cli/chatgpt_image.py generate "描述" -o /tmp/output.png

# 检查 token 状态
python ~/hermesAgent/chatgpt-image-cli/chatgpt_image.py status

# 重新登录（token 过期时）
python ~/hermesAgent/chatgpt-image-cli/chatgpt_image.py login
```

## 触发条件

用户要求生成图片，且提到以下关键词之一：
- "ChatGPT 图片生成"
- "gpt-image"
- "DALL-E"
- "AI 画图"
- "生成一张图片"
- "帮我画"

## 调用流程

### 步骤 1: 检查 Token 状态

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

如果两个 token 都不存在或都过期，提示用户先运行 `login`。

### 步骤 2: 生成图片

```bash
python chatgpt_image.py generate "用户描述" -o /tmp/img_$(date +%s).png
```

成功输出：
```
Using token: eyJhbG... (expires in 14310.0s)
Generating image(s)...
Prompt: 用户描述
Saved: /tmp/img_1234567890.png

Success! Generated 1 image(s).
```

### 步骤 3: 返回结果

返回图片的完整路径给用户，例如：`/tmp/img_1234567890.png`

## Token 优先级

脚本按以下顺序读取 token：

1. `~/.openclaw/agents/main/agent/auth-profiles.json` — OpenClaw 已登录 token（优先）
2. `~/.chatgpt_image_tokens.json` — 独立 OAuth 登录的 token

**推荐**：先确保 OpenClaw 已登录 ChatGPT（`openclaw browser open https://chat.openai.com`），这样无需额外登录。

## 常见错误处理

### "fetch failed | other side closed" 或 "Token expired"

Token 过期。需要用户重新授权：

```bash
python chatgpt_image.py login
```

AI Agent 应提示用户执行登录流程（需要用户在浏览器中手动授权）。

### 两个 token 都没有

提示用户选择登录方式：
- 如果已安装 OpenClaw 并登录过：直接复用
- 如果没有 OpenClaw：运行 `python chatgpt_image.py login` 独立登录

## 支持的尺寸

| 尺寸 | 说明 |
|------|------|
| `1024x1024` | 正方形（默认）|
| `1536x1024` | 横版 3:2 |
| `1024x1536` | 竖版 2:3 |
| `2048x2048` | 正方形高清 |
| `2048x1152` | 横版 16:9 |
| `3840x2160` | 横版 4K |
| `2160x3840` | 竖版 4K |

使用方式：`--size 3840x2160`

## 多图生成

```bash
python chatgpt_image.py generate "描述" -n 4 -o /tmp/output.png
```

输出文件命名为：`output.png`, `output_2.png`, `output_3.png`, `output_4.png`

## 关键文件路径

| 文件 | 说明 |
|------|------|
| `~/hermesAgent/chatgpt-image-cli/chatgpt_image.py` | 主脚本 |
| `~/.openclaw/agents/main/agent/auth-profiles.json` | OpenClaw OAuth token |
| `~/.chatgpt_image_tokens.json` | 独立 OAuth token |

## 认证信息（可自行实现 OAuth）

- Client ID: `app_EMoamEEZ73f0CkXaXp7hrann`
- Auth Base: `https://auth.openai.com`
- Token Endpoint: `https://auth.openai.com/oauth/token`
- Authorize Endpoint: `https://auth.openai.com/oauth/authorize`
- Redirect URI: `http://localhost:1455/auth/callback`
- Scope: `openid profile email offline_access`
- Codex API: `https://chatgpt.com/backend-api/codex/responses`

## 技术细节

- 模型内部名: `gpt-5.5`（实际映射到 `gpt-image-2`）
- 响应格式: SSE 流（`text/event-stream`）
- 图片格式: base64 PNG，在 `image_generation_call` 事件的 `result` 字段中
