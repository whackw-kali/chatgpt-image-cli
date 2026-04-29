---
name: chatgpt-image-cli
description: Generate images using ChatGPT's gpt-image-2 via OAuth. Reverse-engineered from OpenClaw's ChatGPT Codex flow. Use this when user wants free image generation through ChatGPT without API key.
---

# ChatGPT Image CLI

Generate images via ChatGPT's `gpt-image-2` model using OAuth authentication. No API key required — uses the same browser OAuth flow as OpenClaw.

## Quick Start

```bash
# Login (first time only - opens browser for ChatGPT OAuth)
python ~/hermesAgent/chatgpt-image-cli/chatgpt_image.py login

# Generate image
python ~/hermesAgent/chatgpt-image-cli/chatgpt_image.py generate "一只橘猫" -o cat.png

# Check token status
python ~/hermesAgent/chatgpt-image-cli/chatgpt_image.py status
```

## Token Priority

1. OpenClaw token (`~/.openclaw/agents/main/agent/auth-profiles.json`) — preferred
2. Local token (`~/.chatgpt_image_tokens.json`) — fallback

## Key Files

| File | Purpose |
|------|---------|
| `chatgpt_image.py` | Main CLI script |
| `~/.chatgpt_image_tokens.json` | Local OAuth token storage |
| `~/.openclaw/agents/main/agent/auth-profiles.json` | OpenClaw's OAuth token |

## Authentication Flow

Uses OAuth PKCE with ChatGPT browser login:
- Client ID: `app_EMoamEEZ73f0CkXaXp7hrann`
- Redirect: `http://localhost:1455/auth/callback`
- Scope: `openid profile email offline_access`

## API Details

- Endpoint: `POST https://chatgpt.com/backend-api/codex/responses`
- Model used: `gpt-5.5` (internal mapping to `gpt-image-2`)
- Auth: Bearer token from OAuth
- Response: SSE stream with base64 PNG in `image_generation_call` events

## Supported Models & Sizes

| Model | Output Sizes |
|-------|-------------|
| gpt-image-2 (default) | 1024x1024, 1536x1024, 1024x1536, 2048x2048, 2048x1152, 3840x2160, 2160x3840 |
| gpt-image-1.5 | 1024x1024, 1536x1024, 1024x1536 |
| gpt-image-1 | 1024x1024 |

## Troubleshooting

### Token expired
```bash
python chatgpt_image.py login
```

### OpenClaw token expired
```bash
openclaw browser open https://chat.openai.com
# Login/logout and login again to refresh token
```

## Notes

- Images are generated using ChatGPT Plus subscription (free with OAuth)
- No API key needed — uses browser-based OAuth
- Tokens auto-refresh when expired
- OpenClaw token is preferred and will be updated on refresh
