#!/usr/bin/env python3
"""JLC Open Platform read-only adapter. Python 3.10+, standard library only.

Protocol: https://open.jlc.com/develop-guide?doc=signature (checked 2026-12-09).
No EDA editing, retries, uploads, purchasing, or implicit network diagnostics.
"""
from __future__ import annotations

import argparse
import base64
import ctypes
from dataclasses import dataclass, field
from datetime import datetime, timezone
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
from urllib import error, request
import warnings

ORIGIN = "https://open-api.jlc.com"
# Paths observed in the user's authorized PCB API directory. Parameter schemas
# and success codes must come from each API's current documentation, not its name.
READ_APIS = {
    "order-price": "/pcb/order/getWebPriceDetails",
    "orders-by-serial": "/pcb/order/getListBySerialCode",
}
ENV_NAMES = ("JLC_OPEN_APP_ID", "JLC_OPEN_ACCESS_KEY", "JLC_OPEN_SECRET_KEY")
MAX_BYTES = 2 * 1024 * 1024


def local_dir():
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local"))) / "pcb-jlc-design"
    return Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "pcb-jlc-design"


def credential_path():
    return local_dir() / "jlc-open.credentials.dpapi"


@dataclass(frozen=True)
class Credentials:
    app_id: str = field(repr=False)
    access_key: str = field(repr=False)
    secret_key: str = field(repr=False)

    def __post_init__(self):
        # Identifiers enter a quoted HTTP header; reject control/quote injection.
        for name, value in (("app_id", self.app_id), ("access_key", self.access_key)):
            if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
                raise ValueError(f"Invalid or missing {name}")
        if (not isinstance(self.secret_key, str) or not self.secret_key
                or self.secret_key != self.secret_key.strip()
                or any(ord(c) < 32 for c in self.secret_key)):
            raise ValueError("Invalid or missing secret_key")

    def values(self):
        return (self.app_id, self.access_key, self.secret_key)


def dpapi(data: bytes, *, decrypt=False):
    """Protect for the current Windows user; never fall back to plaintext."""
    if os.name != "nt":
        raise ValueError("Encrypted credential storage requires Windows; use the three environment variables")
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    dest = Blob()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    fn = crypt32.CryptUnprotectData if decrypt else crypt32.CryptProtectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    fn.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(dest)):
        raise ValueError("Windows credential protection failed for this user")
    try:
        return ctypes.string_at(dest.pbData, dest.cbData)
    finally:
        kernel32.LocalFree(dest.pbData)


def save_credentials(creds, path, *, replace=False):
    payload = json.dumps(dict(zip(("app_id", "access_key", "secret_key"), creds.values()))).encode()
    encrypted = dpapi(payload)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not replace:
        with path.open("xb") as f:
            f.write(encrypted)
    else:
        temporary = path.with_name(path.name + "." + secrets.token_hex(8) + ".tmp")
        try:
            with temporary.open("xb") as f:
                f.write(encrypted)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def load_credentials(path=None, environ=None):
    env = os.environ if environ is None else environ
    values = [env.get(name, "") for name in ENV_NAMES]
    if any(values):
        if not all(values):
            raise ValueError("Set all three JLC_OPEN_* variables; partial environment credentials are not mixed with stored credentials")
        return Credentials(*values), "environment"
    path = credential_path() if path is None else path
    if not path.is_file():
        return None, "missing"
    try:
        data = json.loads(dpapi(path.read_bytes(), decrypt=True))
        return Credentials(data["app_id"], data["access_key"], data["secret_key"]), "windows_dpapi"
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError("Cannot read stored credentials; configure them under the current Windows user") from exc


def sign(method, target, timestamp, nonce, body, secret_key):
    if not re.fullmatch(r"[A-Za-z0-9]{32}", nonce):
        raise ValueError("nonce must contain exactly 32 ASCII letters/digits")
    canonical = f"{method}\n{target}\n{timestamp}\n{nonce}\n".encode() + body + b"\n"
    return base64.b64encode(hmac.new(secret_key.encode("utf-8"), canonical, hashlib.sha256).digest()).decode("ascii")


def authorization(creds, target, body, *, timestamp=None, nonce=None):
    timestamp = int(time.time()) if timestamp is None else timestamp
    nonce = secrets.token_hex(16) if nonce is None else nonce
    signature = sign("POST", target, timestamp, nonce, body, creds.secret_key)
    return (f'JOP appid="{creds.app_id}",accesskey="{creds.access_key}",'
            f'timestamp="{timestamp}",nonce="{nonce}",signature="{signature}"')


def redact(value, sensitive=()):
    if isinstance(value, dict):
        return {k: "[REDACTED]" if re.search(r"secret|authorization|signature|access.?key|app.?id|token|password", k, re.I)
                else redact(v, sensitive) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, sensitive) for v in value]
    if isinstance(value, str):
        for secret in sorted((s for s in sensitive if s), key=len, reverse=True):
            value = value.replace(secret, "[REDACTED]")
        value = re.sub(r"JOP\s+[^\r\n]+", "[REDACTED_AUTHORIZATION]", value, flags=re.I)
    return value


def classify(http_status, payload, success_code):
    if http_status == 429:
        return "rate_limited"
    if 300 <= http_status < 400:
        return "redirect_blocked"
    if http_status == 401:
        return "authentication_failed"
    if http_status == 403:
        return "permission_denied"
    if not 200 <= http_status < 300:
        return "http_error"
    if not isinstance(payload, dict) or "code" not in payload:
        return "unrecognized_response"
    code = payload["code"]
    if type(code) is not type(success_code) or code != success_code:
        return "business_failed"
    if payload.get("success") is False or payload.get("successful") is False:
        return "inconsistent_response"
    return "succeeded"


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward the Authorization header or request to another URL.
        return None


def body_bytes(path):
    data = path.read_bytes()
    if len(data) > MAX_BYTES:
        raise ValueError("Request JSON exceeds 2 MiB")
    try:
        def no_constant(_):
            raise ValueError("Non-finite JSON number")

        def unique_pairs(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("Duplicate JSON key")
                result[key] = value
            return result

        value = json.loads(data.decode("utf-8"), parse_constant=no_constant, object_pairs_hook=unique_pairs)
        if not isinstance(value, dict):
            raise ValueError("Expected an object")
    except (UnicodeError, ValueError) as exc:
        raise ValueError("Body must be a UTF-8 JSON object without BOM, duplicate keys, or non-finite numbers") from exc
    return data  # The exact validated bytes are both signed and sent.


def post_read(api, body, creds, success_code, *, timeout=20, opener=None):
    if api not in READ_APIS:
        raise ValueError("Unsupported API; only the reviewed read-only endpoints are allowed")
    target = READ_APIS[api]
    auth = authorization(creds, target, body)
    req = request.Request(ORIGIN + target, data=body, method="POST", headers={
        "Authorization": auth, "Content-Type": "application/json", "Accept": "application/json",
        "User-Agent": "pcb-jlc-design/jlc-open",
    })
    # A dedicated opener has no cookies, no retries, and no redirects.
    opener = opener if opener is not None else request.build_opener(NoRedirect())
    info = {"api": api, "endpoint": ORIGIN + target, "method": "POST",
            "request_sha256": hashlib.sha256(body).hexdigest(), "request_bytes": len(body),
            "attempts": 1, "business_success_code": success_code,
            "started_at": datetime.now(timezone.utc).isoformat()}
    response = None
    try:
        try:
            response = opener.open(req, timeout=timeout)
        except error.HTTPError as exc:
            response = exc
        with response:
            info["http_status"] = response.code
            info["trace_id"] = response.headers.get("J-Trace-ID")
            info["retry_after"] = response.headers.get("Retry-After")
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            info["status"] = "response_too_large"
        else:
            try:
                payload = json.loads(raw.decode("utf-8-sig"))
            except (UnicodeError, ValueError):
                payload = None
            info["status"] = classify(info["http_status"], payload, success_code)
            # HTML and invalid JSON may contain proxy/debug pages; do not log raw bytes.
            if payload is not None:
                info["response"] = payload
    except (error.URLError, TimeoutError, OSError) as exc:
        info["status"] = "transport_error"
        info["error_type"] = type(exc).__name__
        # Exception text can contain URLs/credentials. Keep only its type.
    info["finished_at"] = datetime.now(timezone.utc).isoformat()
    info["ok"] = info["status"] == "succeeded"
    return redact(info, (*creds.values(), auth))


def json_scalar(value):
    try:
        result = json.loads(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError('Use a JSON integer or string for the documented success code') from exc
    if type(result) not in (int, str):
        raise argparse.ArgumentTypeError("Success code must be a JSON integer or string")
    return result


def emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    config = sub.add_parser("configure", help="Enter credentials privately in your own terminal (Windows DPAPI)")
    config.add_argument("--replace", action="store_true", help="Replace existing local credentials")
    sub.add_parser("doctor", help="Check local configuration only; makes no HTTP requests")
    sub.add_parser("endpoints", help="List the reviewed API paths and remaining documentation requirements")
    query = sub.add_parser("request", help="Send one read-only POST; no retries or redirects")
    query.add_argument("--api", required=True, choices=READ_APIS)
    query.add_argument("--body", type=Path, required=True, help="JSON parameters from the API's current documentation")
    query.add_argument("--success-code", type=json_scalar, required=True, help="Exact code from that API's documentation; never assume 0/200")
    query.add_argument("--timeout", type=int, default=20, choices=range(1, 61), metavar="1..60")
    query.add_argument("--out", type=Path, help="New local receipt directory; default is outside the repository")
    args = parser.parse_args(argv)
    try:
        if args.command == "endpoints":
            emit({"origin": ORIGIN, "apis": READ_APIS, "method": "POST",
                  "parameter_schemas": "pending_current_api_documentation",
                  "success_codes": "must_be_supplied_from_current_api_documentation",
                  "scope": "PCB business queries only; not EDA library or footprint APIs"})
            return 0
        if args.command == "configure":
            if not sys.stdin.isatty():
                raise ValueError("Run configure in your own interactive terminal; do not pass credentials as command arguments or chat messages")
            if os.name != "nt":
                raise ValueError("Use JLC_OPEN_APP_ID/JLC_OPEN_ACCESS_KEY/JLC_OPEN_SECRET_KEY on this platform")
            if credential_path().exists() and not args.replace:
                raise ValueError("Local credentials already exist; use --replace only when intentionally changing them")
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                creds = Credentials(*(getpass.getpass(label + " (hidden): ") for label in ("AppID", "AccessKey", "SecretKey")))
            save_credentials(creds, credential_path(), replace=args.replace)
            emit({"ok": True, "status": "configured_not_connected", "credentials_file": str(credential_path())})
            return 0
        creds, source = load_credentials()
        if args.command == "doctor":
            emit({"ok": creds is not None, "status": "configured_not_connected" if creds else "credentials_missing",
                  "credential_source": source, "credentials_file": str(credential_path()),
                  "network_tested": False, "origin": ORIGIN})
            return 0 if creds else 2
        if creds is None:
            raise ValueError("Credentials missing; run configure in your own terminal first")
        body = body_bytes(args.body)
        folder = args.out if args.out is not None else local_dir() / "jlc-open-logs" / (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + secrets.token_hex(4))
        folder.mkdir(parents=True, exist_ok=False)
        receipt = folder / "receipt.json"
        receipt.write_text(json.dumps({"status": "started", "api": args.api, "ok": False}), encoding="utf-8")
        result = post_read(args.api, body, creds, args.success_code, timeout=args.timeout)
        temporary = folder / "receipt.tmp"
        temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(receipt)
        # Order/business data remains in the local receipt, not stdout/chat.
        emit({k: v for k, v in result.items() if k != "response"} | {"receipt": str(receipt.resolve())})
        return 0 if result["ok"] else 1
    except (ValueError, OSError, getpass.GetPassWarning) as exc:
        # Do not emit OS error messages (they can embed private input paths).
        message = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
        emit({"ok": False, "status": "local_error", "message": message})
        return 2
    except (EOFError, KeyboardInterrupt):
        emit({"ok": False, "status": "cancelled"})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
