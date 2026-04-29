#!/usr/bin/env python3
"""
ChatGPT 图像生成工具 (复刻 OpenClaw 流程)

功能:
1. 复用 OpenClaw 已登录的 token (推荐)
2. 或独立进行 OAuth 登录
3. 生成图像 (通过 ChatGPT Codex API)

用法:
    python chatgpt_image.py generate "一只橘猫"           # 使用 OpenClaw token
    python chatgpt_image.py generate "一只橘猫" -o cat.png
    python chatgpt_image.py login                          # 独立 OAuth 登录
    python chatgpt_image.py status                        # 查看 token 状态
"""

import base64
import http.server
import json
import os
import secrets
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional

# ============== 配置 ==============
CLIENT_ID = "app_EMoamEEZ73f0CkXaXp7hrann"
REDIRECT_URI = "http://localhost:1455/auth/callback"
AUTH_BASE_URL = "https://auth.openai.com"
TOKEN_URL = f"{AUTH_BASE_URL}/token"
AUTHORIZE_URL = f"{AUTH_BASE_URL}/authorize"
CODEX_API_BASE = "https://chatgpt.com/backend-api/codex"

# OpenClaw token 存储路径
OPENCLAW_AUTH_FILE = Path.home() / ".openclaw/agents/main/agent/auth-profiles.json"
OUR_TOKEN_FILE = Path.home() / ".chatgpt_image_tokens.json"


# ============== Token 数据结构 ==============
@dataclass
class TokenData:
    access_token: str
    refresh_token: str
    expires_at: float  # Unix timestamp (秒)

    def is_expired(self, buffer_seconds: int = 60) -> bool:
        return time.time() >= (self.expires_at - buffer_seconds)


def load_tokens_from_openclaw() -> Optional[TokenData]:
    """从 OpenClaw 加载 token"""
    if not OPENCLAW_AUTH_FILE.exists():
        return None

    try:
        with open(OPENCLAW_AUTH_FILE) as f:
            data = json.load(f)

        profiles = data.get("profiles", {})
        for key, profile in profiles.items():
            if profile.get("provider") == "openai-codex" and profile.get("type") == "oauth":
                expires_ms = profile.get("expires", 0)
                return TokenData(
                    access_token=profile["access"],
                    refresh_token=profile["refresh"],
                    expires_at=expires_ms / 1000  # 毫秒转秒
                )
    except (json.JSONDecodeError, KeyError, IOError):
        pass

    return None


def load_tokens() -> Optional[TokenData]:
    """从我们的文件加载 token"""
    if not OUR_TOKEN_FILE.exists():
        return None
    try:
        with open(OUR_TOKEN_FILE) as f:
            data = json.load(f)
        return TokenData(
            access_token=data["access_token"],
            refresh_token=data["refresh_token"],
            expires_at=data["expires_at"]
        )
    except (json.JSONDecodeError, KeyError):
        return None


def save_tokens(tokens: TokenData):
    """保存 tokens"""
    with open(OUR_TOKEN_FILE, "w") as f:
        json.dump(asdict(tokens), f)
    os.chmod(OUR_TOKEN_FILE, 0o600)


# ============== PKCE 工具 ==============
def generate_pkce():
    """生成 PKCE 的 code_verifier 和 code_challenge"""
    code_verifier = secrets.token_urlsafe(64)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).decode().rstrip("=")
    return code_verifier, code_challenge


def generate_state():
    """生成 OAuth state 参数"""
    return secrets.token_hex(16)


# ============== OAuth 认证 ==============
class OAuthCallbackHandler(http.server.BaseHTTPRequestHandler):
    """处理 OAuth 回调"""
    auth_result = None

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if self.path.startswith("/auth/callback"):
            parsed = urllib.parse.urlparse(self.path)
            params = urllib.parse.parse_qs(parsed.query)

            code = params.get("code", [None])[0]
            state = params.get("state", [None])[0]
            error = params.get("error", [None])[0]

            if error:
                self.send_response(400)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"<html><body><h1>Auth Error</h1></body></html>")
                OAuthCallbackHandler.auth_result = {"error": error}
                return

            if code and state:
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(
                    b"<html><body><h1>Authentication Complete</h1>"
                    b"<p>You can close this window.</p></body></html>"
                )
                OAuthCallbackHandler.auth_result = {"code": code, "state": state}
            else:
                self.send_response(400)
                self.end_headers()
                OAuthCallbackHandler.auth_result = {"error": "missing_code"}


def find_free_port():
    """找一个空闲的端口"""
    with socket.socket() as s:
        s.bind(("", 0))
        return s.getsockname()[1]


def exchange_code_for_token(code: str, code_verifier: str) -> dict:
    """交换 authorization_code 获取 token"""
    data = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "client_id": CLIENT_ID,
        "code": code,
        "code_verifier": code_verifier,
        "redirect_uri": REDIRECT_URI,
    }).encode()

    req = urllib.request.Request(
        TOKEN_URL,
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )

    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def refresh_access_token_py(refresh_token: str) -> dict:
    """用 refresh_token 刷新 access_token"""
    data = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": CLIENT_ID,
    }).encode()

    req = urllib.request.Request(
        TOKEN_URL,
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )

    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def login_with_browser_oauth():
    """使用浏览器进行 OAuth 登录"""
    print("Starting browser OAuth flow...")

    code_verifier, code_challenge = generate_pkce()
    state = generate_state()

    port = find_free_port()
    callback_uri = f"http://127.0.0.1:{port}/auth/callback"

    server = http.server.HTTPServer(("127.0.0.1", port), OAuthCallbackHandler)
    OAuthCallbackHandler.auth_result = None

    params = urllib.parse.urlencode({
        "response_type": "code",
        "client_id": CLIENT_ID,
        "redirect_uri": callback_uri,
        "scope": "openid profile email offline_access",
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "state": state,
        "id_token_add_organizations": "true",
        "codex_cli_simplified_flow": "true",
        "originator": "chatgpt-image-cli",
    })

    auth_url = f"{AUTHORIZE_URL}?{params}"

    print(f"\nOpening browser for authentication...")
    print(f"If browser doesn't open, go to:\n{auth_url}\n")
    webbrowser.open(auth_url)

    print("Waiting for authentication callback...")
    server.handle_request()
    result = OAuthCallbackHandler.auth_result

    if not result or "error" in result:
        print(f"Authentication failed: {result}")
        sys.exit(1)

    if result["state"] != state:
        print("State mismatch!")
        sys.exit(1)

    print("Exchanging authorization code for tokens...")
    try:
        token_response = exchange_code_for_token(result["code"], code_verifier)
    except urllib.error.HTTPError as e:
        print(f"Token exchange failed: {e.code} {e.read().decode()}")
        sys.exit(1)

    tokens = TokenData(
        access_token=token_response["access_token"],
        refresh_token=token_response["refresh_token"],
        expires_at=time.time() + token_response["expires_in"]
    )

    save_tokens(tokens)
    print("Login successful! Tokens saved.")
    return tokens


def ensure_valid_token() -> TokenData:
    """确保有有效的 token，优先使用 OpenClaw 的 token"""
    # 先尝试 OpenClaw 的 token
    tokens = load_tokens_from_openclaw()

    if not tokens:
        # 再尝试我们自己的 token
        tokens = load_tokens()

    if tokens and not tokens.is_expired():
        return tokens

    if tokens and tokens.refresh_token:
        print("Refreshing access token...")
        try:
            if "openai.com" not in tokens.refresh_token and not tokens.refresh_token.startswith("rt_"):
                # 这可能是 OpenClaw 的 token 格式，尝试直接使用
                pass

            response = refresh_access_token_py(tokens.refresh_token)
            tokens = TokenData(
                access_token=response["access_token"],
                refresh_token=response.get("refresh_token", tokens.refresh_token),
                expires_at=time.time() + response["expires_in"]
            )
            save_tokens(tokens)
            print("Token refreshed.")
            return tokens
        except urllib.error.HTTPError as e:
            print(f"Token refresh failed: {e.code}. Need to re-login.")
            if OUR_TOKEN_FILE.exists():
                OUR_TOKEN_FILE.unlink(missing_ok=True)

    # 需要重新登录
    print("\nNo valid token found. Please login:")
    return login_with_browser_oauth()


# ============== 图像生成 ==============
def generate_image(
    prompt: str,
    output_path: Optional[str] = None,
    count: int = 1,
) -> list[str]:
    """使用 ChatGPT Codex API 生成图像"""

    tokens = ensure_valid_token()
    access_token = tokens.access_token

    print(f"\nUsing token: {access_token[:20]}... (expires in {tokens.expires_at - time.time():.0f}s)")

    # 构建请求
    request_body = {
        "model": "gpt-5.5",
        "input": [{
            "role": "user",
            "content": [
                {"type": "input_text", "text": prompt}
            ]
        }],
        "instructions": "You are an image generation assistant.",
        "tools": [{"type": "image_generation"}],
        "store": False,
        "stream": True
    }

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream"
    }

    url = f"{CODEX_API_BASE}/responses"
    data = json.dumps(request_body).encode()

    print(f"Generating image(s)...")
    print(f"Prompt: {prompt}")

    try:
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=300) as resp:
            return parse_sse_image_response(resp, output_path, count)
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        print(f"API Error {e.code}: {error_body}")
        if e.code == 401:
            print("\nToken expired. Trying to refresh...")
            tokens = load_tokens_from_openclaw()
            if tokens and tokens.refresh_token:
                try:
                    response = refresh_access_token_py(tokens.refresh_token)
                    tokens = TokenData(
                        access_token=response["access_token"],
                        refresh_token=response.get("refresh_token", tokens.refresh_token),
                        expires_at=time.time() + response["expires_in"]
                    )
                    # 更新 OpenClaw 的 token 文件
                    update_openclaw_tokens(tokens)
                    print("Token refreshed and saved.")

                    # 重试
                    headers["Authorization"] = f"Bearer {tokens.access_token}"
                    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
                    with urllib.request.urlopen(req, timeout=300) as resp:
                        return parse_sse_image_response(resp, output_path, count)
                except Exception as refresh_err:
                    print(f"Refresh failed: {refresh_err}")

        sys.exit(1)


def update_openclaw_tokens(tokens: TokenData):
    """更新 OpenClaw 的 token 文件"""
    if not OPENCLAW_AUTH_FILE.exists():
        return

    try:
        with open(OPENCLAW_AUTH_FILE) as f:
            data = json.load(f)

        for key, profile in data.get("profiles", {}).items():
            if profile.get("provider") == "openai-codex":
                profile["access"] = tokens.access_token
                profile["refresh"] = tokens.refresh_token
                profile["expires"] = int(tokens.expires_at * 1000)

        with open(OPENCLAW_AUTH_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except (json.JSONDecodeError, KeyError, IOError) as e:
        print(f"Warning: Could not update OpenClaw tokens: {e}")


def parse_sse_image_response(resp, base_output: Optional[str], count: int) -> list[str]:
    """解析 SSE 响应，提取图像"""
    images = []
    image_count = 0

    for line in resp:
        line = line.decode("utf-8").strip()

        if not line.startswith("data: "):
            continue

        data_str = line[6:].strip()
        if not data_str or data_str == "[DONE]":
            continue

        try:
            event = json.loads(data_str)
        except json.JSONDecodeError:
            continue

        if event.get("type") in ("error", "response.failed"):
            error_msg = event.get("error", {}).get("message") or event.get("message", "Unknown error")
            print(f"Generation failed: {error_msg}")
            continue

        if event.get("type") == "response.output_item.done":
            item = event.get("item", {})
            if item.get("type") == "image_generation_call":
                result = item.get("result")
                if result and isinstance(result, str):
                    image_count += 1
                    image_data = base64.b64decode(result)

                    if base_output:
                        if count == 1:
                            output_path = base_output
                        else:
                            name, ext = os.path.splitext(base_output)
                            output_path = f"{name}_{image_count}{ext}"
                    else:
                        output_path = f"generated_image_{image_count}.png"

                    with open(output_path, "wb") as f:
                        f.write(image_data)
                    images.append(output_path)
                    print(f"Saved: {output_path}")

        if event.get("type") == "response.completed":
            output = event.get("response", {}).get("output", [])
            for item in output:
                if item.get("type") == "image_generation_call":
                    result = item.get("result")
                    if result and isinstance(result, str) and result not in images:
                        image_count += 1
                        image_data = base64.b64decode(result)

                        if base_output:
                            if count == 1:
                                output_path = base_output
                            else:
                                name, ext = os.path.splitext(base_output)
                                output_path = f"{name}_{image_count}{ext}"
                        else:
                            output_path = f"generated_image_{image_count}.png"

                        with open(output_path, "wb") as f:
                            f.write(image_data)
                        images.append(output_path)
                        print(f"Saved: {output_path}")

    if not images:
        print("No images generated.")
        return []

    return images


# ============== CLI ==============
def cmd_login(args):
    """登录命令"""
    login_with_browser_oauth()


def cmd_generate(args):
    """生成图像命令"""
    images = generate_image(
        prompt=args.prompt,
        output_path=args.output,
        count=args.count
    )
    if images:
        print(f"\nSuccess! Generated {len(images)} image(s).")
    else:
        print("\nNo images generated.")
        sys.exit(1)


def cmd_status(args):
    """查看登录状态"""
    # 检查 OpenClaw token
    oc_tokens = load_tokens_from_openclaw()
    if oc_tokens:
        remaining = oc_tokens.expires_at - time.time()
        if remaining > 0:
            print(f"OpenClaw: Logged in as {oc_tokens.access_token[:30]}...")
            print(f"  Token expires in {remaining/60:.1f} minutes.")
        else:
            print("OpenClaw: Token expired.")
    else:
        print("OpenClaw: Not logged in.")

    # 检查我们自己的 token
    our_tokens = load_tokens()
    if our_tokens:
        remaining = our_tokens.expires_at - time.time()
        if remaining > 0:
            print(f"Own token: Logged in.")
            print(f"  Token expires in {remaining/60:.1f} minutes.")
        else:
            print("Own token: Expired.")
    else:
        print("Own token: Not found.")


def main():
    import argparse
    import hashlib

    parser = argparse.ArgumentParser(description="ChatGPT Image Generation CLI")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    login_parser = subparsers.add_parser("login", help="Login to ChatGPT")

    gen_parser = subparsers.add_parser("generate", help="Generate image(s)")
    gen_parser.add_argument("prompt", help="Image prompt")
    gen_parser.add_argument("--output", "-o", help="Output file path")
    gen_parser.add_argument("--count", "-n", type=int, default=1, help="Number of images")

    subparsers.add_parser("status", help="Check login status")

    args = parser.parse_args()

    if args.command == "login":
        cmd_login(args)
    elif args.command == "generate":
        cmd_generate(args)
    elif args.command == "status":
        cmd_status(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
