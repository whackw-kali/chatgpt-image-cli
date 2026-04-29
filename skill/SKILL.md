---
name: chatgpt-image-cli
description: Generate images using ChatGPT's gpt-image-2 via OAuth. Reverse-engineered from OpenClaw's ChatGPT Codex flow. Use when user wants free image generation through ChatGPT without API key.
---

# ChatGPT Image CLI — AI Agent Skill

> ⚠️ **免责声明 / Disclaimer**：本项目仅供逆向工程学习研究使用。请尊重 OpenAI/ChatGPT 服务条款。
> This project is for reverse engineering learning only. Respect OpenAI/ChatGPT Terms of Service.

## 快速使用 / Quick Usage

```bash
# 生成图片 / Generate image
python ~/hermesAgent/chatgpt-image-cli/chatgpt_image.py generate "描述 / description" -o /tmp/output.png

# 检查 token 状态 / Check token status
python ~/hermesAgent/chatgpt-image-cli/chatgpt_image.py status

# 重新登录（token 过期时）/ Re-login (when token expired)
python ~/hermesAgent/chatgpt-image-cli/chatgpt_image.py login
```

## 触发条件 / Trigger Conditions

用户要求生成图片，且提到以下关键词之一：
User wants image generation with any of these keywords:
- "ChatGPT 图片生成" / "ChatGPT image generation"
- "gpt-image"
- "DALL-E"
- "AI 画图" / "AI draw"
- "生成一张图片" / "Generate an image"
- "帮我画" / "Draw for me"

## 完整调用流程 / Complete Call Flow

### 步骤 1: 检查 Token 状态 / Step 1: Check Token Status

```bash
python chatgpt_image.py status
```

**输出示例 / Output Example：**
```
OpenClaw: Logged in as eyJhbG...NiIs...
  Token expires in 14310.2 minutes.
Own token: Logged in.
  Token expires in 58.3 minutes.
```

如果两个 token 都不存在或都过期，提示用户先运行 `login`。
If both tokens are missing or expired, tell user to run `login` first.

### 步骤 2: 生成图片 / Step 2: Generate Image

```bash
python chatgpt_image.py generate "用户描述 / User description" -o /tmp/img_$(date +%s).png
```

**成功输出 / Success Output：**
```
Using token: eyJhbG... (expires in 14310.0s)
Generating image(s)...
Prompt: 用户描述 / User description
Saved: /tmp/img_1234567890.png

Success! Generated 1 image(s).
```

### 步骤 3: 返回结果 / Step 3: Return Result

返回图片的完整路径给用户，例如：`/tmp/img_1234567890.png`
Return the full image path to user, e.g.: `/tmp/img_1234567890.png`

## Token 优先级 / Token Priority

脚本按以下顺序读取 token（Script tries tokens in this order）：

1. `~/.openclaw/agents/main/agent/auth-profiles.json` — OpenClaw token（优先 / preferred）
2. `~/.chatgpt_image_tokens.json` — 独立 OAuth token

**推荐 / Recommendation**：先确保 OpenClaw 已登录 ChatGPT，AI Agent 无需额外登录。
Ensure OpenClaw is logged into ChatGPT first, then AI Agent can use without extra login.

## 常见错误处理 / Error Handling

### "fetch failed | other side closed" 或 "Token expired"

Token 过期。需要用户重新授权：
Token expired. User needs to re-authorize:

```bash
python chatgpt_image.py login
```

AI Agent 应提示用户执行登录流程（需要用户在浏览器中手动授权）。
AI Agent should tell user to run login (requires manual browser authorization).

### 两个 token 都没有 / Both tokens missing

提示用户选择登录方式 / Tell user to choose login method:
- 如果已安装 OpenClaw 并登录过：直接复用 / If OpenClaw installed and logged in: reuse it
- 如果没有 OpenClaw：运行 `python chatgpt_image.py login` / If no OpenClaw: run `login`

## 支持的尺寸 / Supported Sizes

| 尺寸 / Size | 说明 / Description |
|-------------|-------------------|
| `1024x1024` | 正方形（默认）/ Square (default) |
| `1536x1024` | 横版 3:2 / Landscape 3:2 |
| `1024x1536` | 竖版 2:3 / Portrait 2:3 |
| `2048x2048` | 正方形高清 / Square HD |
| `2048x1152` | 横版 16:9 / Landscape 16:9 |
| `3840x2160` | 横版 4K / Landscape 4K |
| `2160x3840` | 竖版 4K / Portrait 4K |

使用方式 / Usage：`--size 3840x2160`

## 多图生成 / Multiple Images

```bash
python chatgpt_image.py generate "描述 / description" -n 4 -o /tmp/output.png
```

输出文件命名 / Output files: `output.png`, `output_2.png`, `output_3.png`, `output_4.png`

## 关键文件路径 / Key File Paths

| 文件 / File | 说明 / Description |
|------------|-------------------|
| `~/hermesAgent/chatgpt-image-cli/chatgpt_image.py` | 主脚本 / Main script |
| `~/.openclaw/agents/main/agent/auth-profiles.json` | OpenClaw OAuth token |
| `~/.chatgpt_image_tokens.json` | 独立 OAuth token |

## 认证信息（可自行实现 OAuth）/ Auth Info (for自行实现)

- **Client ID**: `app_EMoamEEZ73f0CkXaXp7hrann`
- **Auth Base**: `https://auth.openai.com`
- **Token Endpoint**: `https://auth.openai.com/oauth/token`
- **Authorize Endpoint**: `https://auth.openai.com/oauth/authorize`
- **Redirect URI**: `http://localhost:1455/auth/callback`
- **Scope**: `openid profile email offline_access`
- **Codex API**: `https://chatgpt.com/backend-api/codex/responses`

## 技术细节 / Technical Details

- **模型内部名 / Internal model name**: `gpt-5.5`（实际映射到 / actually maps to `gpt-image-2`）
- **响应格式 / Response format**: SSE 流 / SSE stream（`text/event-stream`）
- **图片格式 / Image format**: base64 PNG，在 `image_generation_call` 事件的 `result` 字段中 / base64 PNG in `result` field of `image_generation_call` event
