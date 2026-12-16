"""GitHub Manager: DPAPI-protected token storage, repo browser, remote JSON cache, releases."""
from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any

from . import paths

_UA = "FlutterCodeGeneratorStudio/2.0"


# ---- Windows DPAPI protected storage (no plaintext token on disk) ----
class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _dpapi_protect(raw: bytes) -> bytes:
    if sys.platform != "win32":
        return base64.b64encode(raw)
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = ctypes.create_string_buffer(raw)
    in_blob = _DATA_BLOB(len(raw), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_byte)))
    out_blob = _DATA_BLOB()
    if not crypt32.CryptProtectData(ctypes.byref(in_blob), "FCGS_GH", None, None, None, 0, ctypes.byref(out_blob)):
        raise OSError("CryptProtectData failed")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def _dpapi_unprotect(enc: bytes) -> bytes:
    if sys.platform != "win32":
        return base64.b64decode(enc)
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = ctypes.create_string_buffer(enc)
    in_blob = _DATA_BLOB(len(enc), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_byte)))
    out_blob = _DATA_BLOB()
    if not crypt32.CryptUnprotectData(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)):
        raise OSError("CryptUnprotectData failed")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def _token_file() -> str:
    return os.path.join(paths.sub("config"), "gh_auth.bin")


def save_token(token: str, username: str = "") -> None:
    payload = json.dumps({"token": token.strip(), "username": username.strip()}).encode("utf-8")
    enc = _dpapi_protect(payload)
    with open(_token_file(), "wb") as f:
        f.write(enc)


def load_auth() -> tuple[str, str]:
    p = _token_file()
    if not os.path.isfile(p):
        return "", ""
    try:
        with open(p, "rb") as f:
            raw = _dpapi_unprotect(f.read())
        data = json.loads(raw.decode("utf-8"))
        return str(data.get("token", "")), str(data.get("username", ""))
    except Exception:
        return "", ""


def clear_auth() -> None:
    p = _token_file()
    if os.path.isfile(p):
        os.remove(p)


def _gh_request(url: str, token: str = "", method: str = "GET", payload: dict | None = None) -> Any:
    headers = {
        "User-Agent": _UA,
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read(2_000_000).decode("utf-8"))


def verify_token(token: str) -> str:
    user = _gh_request("https://api.github.com/user", token=token)
    login = str(user.get("login", ""))
    if not login:
        raise ValueError("Invalid GitHub token")
    save_token(token, login)
    return login


def list_repo_tree(repo_slug: str, branch: str = "main", token: str = "") -> list[dict[str, str]]:
    slug = repo_slug.strip().replace("https://github.com/", "").strip("/")
    if slug.endswith(".git"):
        slug = slug[:-4]
    url = f"https://api.github.com/repos/{slug}/git/trees/{branch}?recursive=1"
    data = _gh_request(url, token=token)
    return [
        {"path": item["path"], "type": item["type"]}
        for item in data.get("tree", [])[:150]
    ]


def read_repo_file(repo_slug: str, file_path: str, branch: str = "main", token: str = "", use_cache: bool = True) -> str:
    slug = repo_slug.strip().replace("https://github.com/", "").strip("/")
    cache_key = hashlib.sha256(f"{slug}:{branch}:{file_path}".encode()).hexdigest()[:16]
    cache_path = os.path.join(paths.sub("cache"), f"gh_{cache_key}.txt")

    raw_url = f"https://raw.githubusercontent.com/{slug}/{branch}/{file_path}"
    headers = {"User-Agent": _UA}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = urllib.request.Request(raw_url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as r:
            text = r.read(1_000_000).decode("utf-8", errors="replace")
        if use_cache:
            with open(cache_path, "w", encoding="utf-8") as f:
                f.write(text)
        return text
    except (urllib.error.URLError, OSError):
        if use_cache and os.path.isfile(cache_path):
            with open(cache_path, encoding="utf-8") as f:
                return f.read()
        raise


def list_releases(repo_slug: str, token: str = "") -> list[dict[str, str]]:
    slug = repo_slug.strip().replace("https://github.com/", "").strip("/")
    data = _gh_request(f"https://api.github.com/repos/{slug}/releases", token=token)
    out = []
    for idx, rel in enumerate(data[:15]):
        out.append({
            "tag": str(rel.get("tag_name", "")),
            "date": str(rel.get("published_at", ""))[:10],
            "latest": "yes" if idx == 0 else "no",
            "name": str(rel.get("name", "")),
        })
    return out


def create_release(repo_slug: str, tag: str, title: str, notes: str, token: str) -> dict[str, Any]:
    if not token:
        raise ValueError("GitHub token is required to create a release")
    slug = repo_slug.strip().replace("https://github.com/", "").strip("/")
    return _gh_request(
        f"https://api.github.com/repos/{slug}/releases",
        token=token,
        method="POST",
        payload={"tag_name": tag, "name": title or tag, "body": notes, "draft": False, "prerelease": False},
    )
