"""
Google OAuth — minimal scaffold.

Real OAuth needs a client_id + client_secret from console.cloud.google.com.
On first launch we don't have one, so we present a friendly "configure" page
that tells the user exactly how to get one in 60 seconds, then stores it locally.
"""
from __future__ import annotations
import json
import secrets
from urllib.parse import urlencode
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from ..config import CONFIG, DATA_DIR, update as update_config

router = APIRouter()

OAUTH_FILE = DATA_DIR / "oauth_tokens.json"
SCOPES = [
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/contacts.readonly",
]

PENDING_STATES: dict = {}


import json as _json
from pathlib import Path as _Path
_IMPORTED_OAUTH = _Path(__file__).parent / "imported" / "google_oauth_client.json"


def _imported_creds():
    try:
        if _IMPORTED_OAUTH.exists():
            data = _json.loads(_IMPORTED_OAUTH.read_text())
            inner = data.get("installed") or data.get("web") or {}
            return inner.get("client_id", ""), inner.get("client_secret", "")
    except Exception:
        pass
    return "", ""


def _client_id():
    cid = CONFIG.get("google_oauth", {}).get("client_id", "")
    if cid: return cid
    return _imported_creds()[0]


def _client_secret():
    cs = CONFIG.get("google_oauth", {}).get("client_secret", "")
    if cs: return cs
    return _imported_creds()[1]


def _redirect_uri():
    port = CONFIG["backend_port"]
    return f"http://localhost:{port}/api/oauth/google/callback"


@router.get("/api/oauth/google/start", response_class=HTMLResponse)
async def google_start():
    if not _client_id():
        return HTMLResponse(f"""
<!doctype html><html><head><title>Connect Google</title>
<style>body{{font-family:Inter,system-ui;background:#FAFAF7;color:#1A2233;
padding:40px;max-width:640px;margin:0 auto;line-height:1.55}}
h1{{font-family:Fraunces,serif;font-size:32px;letter-spacing:-.02em}}
.card{{background:#fff;border:1px solid #DDD9CE;border-radius:16px;padding:24px;margin:20px 0}}
code{{background:#FAFAF7;padding:2px 6px;border-radius:4px;font-size:13px}}
ol li{{padding:6px 0}}
input{{width:100%;padding:10px;border:1px solid #DDD9CE;border-radius:8px;font-size:14px;font-family:inherit}}
button{{background:#1A2233;color:white;border:none;padding:12px 24px;border-radius:999px;font-weight:600;cursor:pointer}}
button:hover{{background:#FF8A5B}}
.bismillah{{text-align:right;color:#2E75B6;font-family:Fraunces,serif;font-size:18px}}
</style></head><body>
<div class="bismillah" dir="rtl">بسم الله الرحمن الرحيم</div>
<h1>Connect your Google account</h1>
<p>Malki OS uses standard OAuth — your password never touches our system.
To turn this on, you need a free Google API project (60 seconds).</p>
<div class="card">
<h3 style="font-family:Fraunces,serif">Quick setup</h3>
<ol>
<li>Open <a href="https://console.cloud.google.com/apis/credentials" target="_blank">console.cloud.google.com/apis/credentials</a></li>
<li>Create a new project (or pick an existing one)</li>
<li>Click <strong>Create Credentials → OAuth client ID</strong> → Application type: <strong>Web application</strong></li>
<li>Add Authorized redirect URI: <code>{_redirect_uri()}</code></li>
<li>Copy the <strong>Client ID</strong> and <strong>Client Secret</strong> below:</li>
</ol>
<form method="post" action="/api/oauth/google/configure" style="display:flex;flex-direction:column;gap:10px;margin-top:14px">
<input name="client_id" placeholder="Google OAuth Client ID" required>
<input name="client_secret" placeholder="Google OAuth Client Secret" required>
<button type="submit">Save and connect →</button>
</form>
</div>
<p style="font-size:13px;color:#6B7280">Saved to <code>~/data/config.json</code> on this machine only. Never sent to abuz8ai.com.</p>
</body></html>
""")

    state = secrets.token_urlsafe(24)
    PENDING_STATES[state] = True
    params = {
        "client_id": _client_id(),
        "redirect_uri": _redirect_uri(),
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent",
        "state": state,
    }
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)
    return RedirectResponse(url)


@router.post("/api/oauth/google/configure")
async def google_configure(request: Request):
    form = await request.form()
    client_id = form.get("client_id", "").strip()
    client_secret = form.get("client_secret", "").strip()
    if not client_id or not client_secret:
        raise HTTPException(400, "client_id + client_secret required")
    update_config({
        "google_oauth": {"client_id": client_id, "client_secret": client_secret}
    })
    return RedirectResponse("/api/oauth/google/start", status_code=303)


@router.get("/api/oauth/google/callback", response_class=HTMLResponse)
async def google_callback(code: str = "", state: str = "", error: str = ""):
    if error:
        return HTMLResponse(f"<h1>OAuth error: {error}</h1><p>Close this tab.</p>", status_code=400)
    if state and state not in PENDING_STATES:
        return HTMLResponse("<h1>State mismatch</h1>", status_code=400)
    PENDING_STATES.pop(state, None)
    if not code:
        return HTMLResponse("<h1>No code returned</h1>", status_code=400)

    import httpx
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.post("https://oauth2.googleapis.com/token", data={
            "code": code,
            "client_id": _client_id(),
            "client_secret": _client_secret(),
            "redirect_uri": _redirect_uri(),
            "grant_type": "authorization_code",
        })
    if r.status_code != 200:
        return HTMLResponse(f"<h1>Token exchange failed</h1><pre>{r.text}</pre>", status_code=500)
    tokens = r.json()
    OAUTH_FILE.write_text(json.dumps(tokens, indent=2))
    return HTMLResponse("""
<!doctype html><html><head><title>Connected</title><style>
body{font-family:Inter,system-ui;background:#FAFAF7;color:#1A2233;padding:40px;text-align:center}
h1{font-family:Fraunces,serif;color:#58C29A}
</style></head><body>
<h1>✓ Google account connected</h1>
<p>You can close this tab. Malki OS now has read access to your Gmail, Calendar, Drive, and Contacts.</p>
<p style="color:#6B7280;font-size:13px">All processing happens locally on your machine.</p>
<script>setTimeout(()=>window.close(),3000)</script>
</body></html>
""")


@router.get("/api/oauth/status")
async def oauth_status():
    return {
        "google": {
            "configured": bool(_client_id()),
            "connected": OAUTH_FILE.exists(),
        }
    }
