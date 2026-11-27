"""Microsoft Graph OAuth2 token provider for TaskAFDY.

Supported:
- legacy: operator-supplied delegated bearer token (backward compatible)
- client_credentials: automatic app-only token acquisition/renewal (Lists; not Excel workbook APIs)
- delegated: device-code enrollment once, then delegated refresh-token rotation

No token or secret is stored in TaskAFDY SQLite, returned by API, or written to logs.
Microsoft 365 live tenant and permission acceptance is a separate requirement.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import stat
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


class GraphAuthError(ValueError):
    """Safe, credential-free error message."""


_LOCK = threading.RLock()
_CACHE: dict[tuple, tuple[str, float]] = {}
_GUID = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}\Z")
_TOKEN_URL_SUFFIX = "/token"


def auth_mode():
    mode = os.getenv("TASKAFDY_GRAPH_AUTH_MODE", "").strip().lower()
    if mode and mode not in ("legacy", "client_credentials", "delegated"):
        return "invalid"
    if mode:
        return mode
    if os.getenv("TASKAFDY_GRAPH_ACCESS_TOKEN"):
        return "legacy"
    return "unconfigured"


def configured():
    mode = auth_mode()
    if mode == "legacy":
        return bool(os.getenv("TASKAFDY_GRAPH_ACCESS_TOKEN"))
    if mode in ("client_credentials", "delegated"):
        if not (_GUID.fullmatch(os.getenv("TASKAFDY_GRAPH_TENANT_ID","").strip())
                and _GUID.fullmatch(os.getenv("TASKAFDY_GRAPH_CLIENT_ID","").strip())):
            return False
    if mode == "client_credentials":
        return bool(os.getenv("TASKAFDY_GRAPH_CLIENT_SECRET"))
    if mode == "delegated":
        try:
            _scopes()
            _read_refresh()
            return True
        except (OSError, GraphAuthError):
            return False
    return False


def public_status():
    """Safe admin-facing status (never include tenant IDs, secrets or tokens)."""
    return {"configured": bool(configured()), "mode": auth_mode(),
            "excel_mode_eligible": auth_mode() in ("legacy", "delegated") and configured()}


def _identity_config():
    tenant = os.getenv("TASKAFDY_GRAPH_TENANT_ID", "").strip()
    client_id = os.getenv("TASKAFDY_GRAPH_CLIENT_ID", "").strip()
    if not _GUID.fullmatch(tenant) or not _GUID.fullmatch(client_id):
        raise GraphAuthError("Set valid Microsoft Entra tenant and application GUIDs")
    return ("https://login.microsoftonline.com/" + tenant + "/oauth2/v2.0", client_id)


def _safe_token_response(data):
    token = data.get("access_token")
    expires = data.get("expires_in")
    if not isinstance(token, str) or not token or len(token) > 20000:
        raise GraphAuthError("Microsoft identity response did not contain a usable access token")
    try:
        seconds = int(expires)
    except (ValueError, TypeError):
        raise GraphAuthError("Microsoft identity response omitted token expiry")
    if not 60 <= seconds <= 86400:
        raise GraphAuthError("Microsoft identity returned an invalid token lifetime")
    return token, time.monotonic() + seconds - min(120, seconds // 3)


def _post_form(url, data, *, transport=None):
    """Use only fixed Microsoft identity endpoint; never follow redirects."""
    parsed = urllib.parse.urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname != "login.microsoftonline.com"
            or parsed.port not in (None, 443)
            or not re.fullmatch(r"/[0-9a-fA-F-]{36}/oauth2/v2\.0/(token|devicecode)", parsed.path)
            or parsed.query or parsed.fragment):
        raise GraphAuthError("Invalid Microsoft identity endpoint")
    if transport is not None:
        return transport(url, dict(data))
    encoded = urllib.parse.urlencode(data).encode("utf-8")
    request = urllib.request.Request(url, data=encoded, method="POST",
                headers={"Content-Type": "application/x-www-form-urlencoded",
                         "Accept": "application/json"})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(request, timeout=20) as res:
            payload = res.read(32769)
            if len(payload) > 32768:
                raise GraphAuthError("Microsoft identity response too large")
            return json.loads(payload)
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read(32768))
            # Include ONLY standardized OAuth2 error codes, never descriptions.
            code = body.get("error", "")
            if code in ("authorization_pending", "slow_down", "authorization_declined",
                        "expired_token", "bad_verification_code", "invalid_grant",
                        "interaction_required", "invalid_client", "invalid_scope",
                        "temporarily_unavailable"):
                return {"error": code}
        except (ValueError, TypeError):
            pass
        raise GraphAuthError("Microsoft identity returned HTTP " + str(e.code)) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise GraphAuthError("Microsoft identity connection unavailable") from None
    except (ValueError, TypeError):
        raise GraphAuthError("Invalid Microsoft identity response") from None


def _token_from_reply(reply):
    if not isinstance(reply, dict):
        raise GraphAuthError("Invalid Microsoft identity response")
    if reply.get("error"):
        # Do not echo arbitrary error strings supplied by the remote server.
        raise GraphAuthError("Microsoft OAuth request rejected; check app consent and token permissions")
    return _safe_token_response(reply)


def _secure_cache_path():
    raw = os.getenv("TASKAFDY_GRAPH_TOKEN_FILE", "")
    if not raw:
        raise GraphAuthError("Set TASKAFDY_GRAPH_TOKEN_FILE to a private absolute path")
    path = Path(raw).expanduser()
    if not path.is_absolute():
        raise GraphAuthError("OAuth cache file must use an absolute path")
    if path.exists() and path.is_symlink():
        raise GraphAuthError("OAuth cache file must not be a symlink")
    if not path.parent.is_dir() or path.parent.is_symlink():
        raise GraphAuthError("OAuth cache directory must exist and not be a symlink")
    return path


def _read_refresh():
    path = _secure_cache_path()
    if not path.exists():
        raise GraphAuthError("No delegated login found; run python m365_auth.py login locally")
    if os.name == "posix":
        info = path.stat()
        if info.st_mode & (stat.S_IRWXG | stat.S_IRWXO) or info.st_uid != os.geteuid():
            raise GraphAuthError("OAuth cache file must belong to the server user and use chmod 600")
    if not path.is_file():
        raise GraphAuthError("Invalid OAuth cache file")
    # Reject symlink substitution between metadata check and opening.
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags)
    try:
        with os.fdopen(fd, "r", encoding="utf-8") as f:
            text = f.read(32769)
    except Exception:
        raise GraphAuthError("Unable to read OAuth cache file") from None
    if len(text) > 32768:
        raise GraphAuthError("OAuth cache is unexpectedly large")
    try:
        record = json.loads(text)
    except (TypeError, ValueError):
        raise GraphAuthError("OAuth cache is invalid") from None
    token = record.get("refresh_token") if isinstance(record, dict) else None
    if not isinstance(token, str) or not (10 <= len(token) <= 20000):
        raise GraphAuthError("OAuth cache has no valid refresh token")
    return token


def _write_refresh(token):
    if not isinstance(token, str) or not (10 <= len(token) <= 20000):
        raise GraphAuthError("Microsoft identity did not return a refresh token")
    path = _secure_cache_path()
    if path.exists() and path.is_symlink():
        raise GraphAuthError("OAuth cache file must not be a symlink")
    # Atomic replacement with owner-only permissions. Do not place the cache in a repository.
    tmp = path.parent / ("." + path.name + "." + secrets.token_hex(8) + ".tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"refresh_token": token}, f, separators=(",", ":"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        if os.name == "posix":
            path.chmod(0o600)
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def _scopes():
    raw = os.getenv("TASKAFDY_GRAPH_SCOPES", "").strip()
    fields = raw.split()
    if (not fields or len(fields) > 12
            or any(not re.fullmatch(r"[A-Za-z_.]{3,65}", s) for s in fields)
            or "offline_access" not in fields):
        raise GraphAuthError("Configure approved Graph delegated scopes including offline_access")
    return " ".join(dict.fromkeys(fields))


def _expired_cache_key(mode, client_id, extra):
    return (mode, client_id, extra)


def get_access_token(path=""):
    """Resolve token on server, refreshing before expiry. Never return it through the API."""
    mode = auth_mode()
    if mode == "legacy":
        token = os.getenv("TASKAFDY_GRAPH_ACCESS_TOKEN", "")
        if not token:
            raise GraphAuthError("Configure TASKAFDY_GRAPH_ACCESS_TOKEN")
        return token
    if mode not in ("delegated", "client_credentials"):
        raise GraphAuthError("Configure Microsoft Graph authentication on the server")
    if mode == "client_credentials" and "/workbook" in path.lower():
        raise GraphAuthError("Excel workbook endpoints require delegated Graph authentication")
    base, client_id = _identity_config()
    with _LOCK:
        if mode == "client_credentials":
            secret = os.getenv("TASKAFDY_GRAPH_CLIENT_SECRET", "")
            if not secret:
                raise GraphAuthError("Configure TASKAFDY_GRAPH_CLIENT_SECRET")
            # Client credentials can be renewed without any on-disk access/refresh token.
            import hashlib
            key = _expired_cache_key(mode, base + client_id, hashlib.sha256(secret.encode()).hexdigest())
            cached = _CACHE.get(key)
            if cached and cached[1] > time.monotonic():
                return cached[0]
            reply = _post_form(base + _TOKEN_URL_SUFFIX, {
                "grant_type": "client_credentials", "client_id": client_id,
                "client_secret": secret, "scope": "https://graph.microsoft.com/.default"})
            _CACHE[key] = _token_from_reply(reply)
            return _CACHE[key][0]
        # Delegated workbook and List access: refresh token stored in a restricted file.
        scope = _scopes()
        key = _expired_cache_key(mode, base + client_id, str(_secure_cache_path()) + "|" + scope)
        cached = _CACHE.get(key)
        if cached and cached[1] > time.monotonic():
            return cached[0]
        old_refresh = _read_refresh()
        reply = _post_form(base + _TOKEN_URL_SUFFIX, {
            "grant_type": "refresh_token", "client_id": client_id,
            "refresh_token": old_refresh, "scope": scope})
        validated = _token_from_reply(reply)
        new_refresh = reply.get("refresh_token")
        if new_refresh and new_refresh != old_refresh:
            _write_refresh(new_refresh)
        _CACHE[key] = validated
        return validated[0]


def enroll_device(*, transport=None, printer=print, sleeper=time.sleep, timeout=600):
    """One-time interactive CLI enrollment, never executed from an HTTP request."""
    base, client_id = _identity_config()
    scopes = _scopes()
    initial = _post_form(base + "/devicecode", {"client_id":client_id,"scope":scopes},
                         transport=transport)
    if not isinstance(initial, dict):
        raise GraphAuthError("Invalid device login response")
    code, user_code = initial.get("device_code"), initial.get("user_code")
    if not (isinstance(code,str) and code and isinstance(user_code,str) and user_code):
        raise GraphAuthError("Device login could not be started")
    interval = initial.get("interval", 5)
    try: interval = max(5, min(int(interval), 30))
    except (ValueError, TypeError): interval=5
    printer("Open https://microsoft.com/devicelogin in a browser and enter code: " + user_code)
    end = time.monotonic() + max(10,min(timeout,900))
    while time.monotonic() < end:
        sleeper(interval)
        response = _post_form(base + _TOKEN_URL_SUFFIX, {
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "client_id": client_id, "device_code": code}, transport=transport)
        if not isinstance(response,dict):
            raise GraphAuthError("Invalid device login response")
        err = response.get("error")
        if err == "authorization_pending":
            continue
        if err == "slow_down":
            interval = min(30, interval + 5)
            continue
        if err:
            raise GraphAuthError("Device login not completed; verify tenant consent and permissions")
        _token_from_reply(response)
        _write_refresh(response.get("refresh_token"))
        printer("Microsoft Graph authorization saved locally for automatic renewal.")
        return
    raise GraphAuthError("Device login expired; restart enrollment")


def main():
    parser=argparse.ArgumentParser(description="TaskAFDY Microsoft Graph authentication")
    parser.add_argument("command",choices=["status","login"])
    args=parser.parse_args()
    try:
        if args.command=="status":
            print(json.dumps(public_status()))
        else:
            if auth_mode()!="delegated":
                raise GraphAuthError("Set TASKAFDY_GRAPH_AUTH_MODE=delegated before device login")
            enroll_device()
    except GraphAuthError as e:
        print("Graph authentication: "+str(e))
        raise SystemExit(2)


if __name__ == "__main__":
    main()
