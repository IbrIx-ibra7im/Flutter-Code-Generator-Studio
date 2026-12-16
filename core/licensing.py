"""Time-Based & Hardware-Locked (HWID) Licensing with pure-Python RSA-SHA256 signatures."""
from __future__ import annotations

import base64
import datetime
import hashlib
import json
import math
import os
import secrets
import subprocess
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from typing import Any

from . import github_manager, paths

PLANS = {
    "Trial": 7,
    "Monthly": 30,
    "Yearly": 365,
    "Lifetime": 0,  # 0 = never expires
}


# ---- Pure-Python RSA (PKCS#1-style SHA-256 digest signing) ----
def _is_probable_prime(n: int, k: int = 24) -> bool:
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n == p:
            return True
        if n % p == 0:
            return False
    r, d = 0, n - 1
    while d % 2 == 0:
        r += 1
        d //= 2
    for _ in range(k):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def _gen_prime(bits: int) -> int:
    while True:
        cand = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if _is_probable_prime(cand):
            return cand


def generate_rsa_keypair(bits: int = 2048) -> tuple[dict[str, str], dict[str, str]]:
    """Generates (public_key_dict, private_key_dict) encoded as hex strings."""
    e = 65537
    half = bits // 2
    while True:
        p = _gen_prime(half)
        q = _gen_prime(bits - half)
        if p == q:
            continue
        phi = (p - 1) * (q - 1)
        if math.gcd(e, phi) == 1:
            break
    n = p * q
    d = pow(e, -1, phi)
    pub = {"n": hex(n)[2:], "e": hex(e)[2:], "bits": str(bits)}
    priv = {"n": hex(n)[2:], "e": hex(e)[2:], "d": hex(d)[2:], "bits": str(bits)}
    return pub, priv


def _digest_int(payload_bytes: bytes, mod_n: int) -> int:
    # Deterministic domain-separated SHA-256 + SHA-512 hash padded under mod_n
    h1 = hashlib.sha256(b"FCGS_LIC_V2|" + payload_bytes).digest()
    h2 = hashlib.sha512(b"FCGS_PAD_V2|" + payload_bytes).digest()
    val = int.from_bytes(h1 + h2, "big")
    return val % (mod_n - 1)


def rsa_sign(payload_bytes: bytes, priv_key: dict[str, str]) -> str:
    n = int(priv_key["n"], 16)
    d = int(priv_key["d"], 16)
    m = _digest_int(payload_bytes, n)
    sig = pow(m, d, n)
    sig_bytes = sig.to_bytes((n.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(sig_bytes).decode("ascii").rstrip("=")


def rsa_verify(payload_bytes: bytes, sig_b64: str, pub_key: dict[str, str]) -> bool:
    try:
        n = int(pub_key["n"], 16)
        e = int(pub_key["e"], 16)
        pad = sig_b64 + "=" * (-len(sig_b64) % 4)
        sig_int = int.from_bytes(base64.urlsafe_b64decode(pad), "big")
        if sig_int >= n:
            return False
        recovered = pow(sig_int, e, n)
        expected = _digest_int(payload_bytes, n)
        return recovered == expected
    except Exception:
        return False


def _keys_dir() -> str:
    return paths.sub("keys")


def ensure_local_keypair(bits: int = 2048) -> tuple[dict[str, str], dict[str, str]]:
    """Loads or creates the RSA keypair used by the built-in admin generator & verifier."""
    pub_p = os.path.join(_keys_dir(), "rsa_public.json")
    priv_p = os.path.join(_keys_dir(), "rsa_private.bin")
    if os.path.isfile(pub_p) and os.path.isfile(priv_p):
        try:
            with open(pub_p, encoding="utf-8") as f:
                pub = json.load(f)
            with open(priv_p, "rb") as f:
                priv = json.loads(github_manager._dpapi_unprotect(f.read()).decode("utf-8"))
            return pub, priv
        except Exception:
            pass
    pub, priv = generate_rsa_keypair(bits=bits)
    with open(pub_p, "w", encoding="utf-8") as f:
        json.dump(pub, f, indent=2)
    with open(priv_p, "wb") as f:
        f.write(github_manager._dpapi_protect(json.dumps(priv).encode("utf-8")))
    return pub, priv


def load_public_key() -> dict[str, str]:
    pub, _ = ensure_local_keypair()
    return pub


# ---- Hardware Fingerprint (HWID) ----
def _run_quiet(cmd: list[str]) -> str:
    try:
        kw: dict[str, Any] = {"stdout": subprocess.PIPE, "stderr": subprocess.DEVNULL, "timeout": 3}
        if sys.platform == "win32":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        out = subprocess.check_output(cmd, **kw).decode("utf-8", errors="ignore")
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        return lines[1] if len(lines) >= 2 else (lines[0] if lines else "")
    except Exception:
        return ""


def get_hardware_details(multi: bool = True) -> dict[str, str]:
    disk = ""
    mb_uuid = ""
    mac = ":".join(f"{(uuid.getnode() >> (8 * i)) & 0xFF:02X}" for i in reversed(range(6)))
    if sys.platform == "win32":
        disk = _run_quiet(["wmic", "diskdrive", "get", "SerialNumber"]) or _run_quiet(
            ["powershell", "-NoProfile", "-Command", "(Get-PhysicalDisk | Select-Object -First 1 -ExpandProperty SerialNumber)"]
        )
        mb_uuid = _run_quiet(["wmic", "csproduct", "get", "UUID"]) or _run_quiet(
            ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_ComputerSystemProduct).UUID"]
        )
    disk = disk or "DISK-LOCAL-0001"
    mb_uuid = mb_uuid or str(uuid.getnode())
    raw = f"{disk}|{mb_uuid}|{mac}" if multi else disk
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest().upper()
    short_hwid = f"{digest[:4]}-{digest[4:8]}-{digest[8:12]}-{digest[12:16]}"
    return {
        "disk_serial": disk,
        "motherboard_uuid": mb_uuid,
        "mac": mac,
        "sha256": digest,
        "hwid": short_hwid,
    }


# ---- License Issuance & Verification ----
@dataclass
class LicenseStatus:
    valid: bool
    reason: str  # ok | expired | hwid_mismatch | invalid_signature | clock_tamper | missing
    client: str
    plan: str
    hwid: str
    issued_at: str
    expires_at: str
    days_remaining: int | None  # None for Lifetime


def issue_license_key(
    client: str,
    hwid: str,
    plan: str = "Yearly",
    expires_at: str = "",
    priv_key: dict[str, str] | None = None,
) -> str:
    if priv_key is None:
        _, priv_key = ensure_local_keypair()
    today = datetime.date.today()
    if not expires_at:
        days = PLANS.get(plan, 365)
        expires_at = "LIFETIME" if days == 0 else (today + datetime.timedelta(days=days)).isoformat()
    payload = {
        "client": client.strip() or "Customer",
        "hwid": hwid.strip().upper(),
        "plan": plan,
        "issued_at": today.isoformat(),
        "expires_at": expires_at,
    }
    raw_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    p_b64 = base64.urlsafe_b64encode(raw_bytes).decode("ascii").rstrip("=")
    sig_b64 = rsa_sign(raw_bytes, priv_key)
    return f"FCGS2-{p_b64}.{sig_b64}"


def _license_file() -> str:
    return os.path.join(paths.sub("config"), "license.dat")


def _clock_file() -> str:
    return os.path.join(paths.sub("config"), "clock_guard.dat")


def _record_clock_now() -> bool:
    """Returns False if system clock appears rolled back significantly (> 1 hour)."""
    now = time.time()
    p = _clock_file()
    last = 0.0
    if os.path.isfile(p):
        try:
            with open(p, "rb") as f:
                last = float(github_manager._dpapi_unprotect(f.read()).decode("utf-8"))
        except Exception:
            last = 0.0
    if last and now + 3600 < last:
        return False
    try:
        with open(p, "wb") as f:
            f.write(github_manager._dpapi_protect(str(max(now, last)).encode("utf-8")))
    except Exception:
        pass
    return True


def verify_license_key(
    key: str,
    expected_hwid: str | None = None,
    pub_key: dict[str, str] | None = None,
    check_clock: bool = True,
) -> LicenseStatus:
    k = (key or "").strip()
    if not k.startswith("FCGS2-") or "." not in k:
        return LicenseStatus(False, "invalid_signature", "", "", "", "", "", 0)
    body = k[len("FCGS2-"):]
    p_b64, sig_b64 = body.split(".", 1)
    try:
        raw_bytes = base64.urlsafe_b64decode(p_b64 + "=" * (-len(p_b64) % 4))
        payload = json.loads(raw_bytes.decode("utf-8"))
    except Exception:
        return LicenseStatus(False, "invalid_signature", "", "", "", "", "", 0)

    if pub_key is None:
        pub_key = load_public_key()
    if not rsa_verify(raw_bytes, sig_b64, pub_key):
        return LicenseStatus(False, "invalid_signature", "", "", "", "", "", 0)

    lic_hwid = str(payload.get("hwid", "")).upper()
    cur_hwid = (expected_hwid or get_hardware_details()["hwid"]).upper()
    if lic_hwid and lic_hwid != "*" and lic_hwid != cur_hwid:
        return LicenseStatus(
            False, "hwid_mismatch",
            str(payload.get("client", "")), str(payload.get("plan", "")),
            lic_hwid, str(payload.get("issued_at", "")), str(payload.get("expires_at", "")), 0,
        )

    if check_clock and not _record_clock_now():
        return LicenseStatus(
            False, "clock_tamper",
            str(payload.get("client", "")), str(payload.get("plan", "")),
            lic_hwid, str(payload.get("issued_at", "")), str(payload.get("expires_at", "")), 0,
        )

    exp = str(payload.get("expires_at", ""))
    if exp == "LIFETIME":
        return LicenseStatus(
            True, "ok", str(payload.get("client", "")), str(payload.get("plan", "Lifetime")),
            lic_hwid, str(payload.get("issued_at", "")), "Lifetime", None,
        )

    try:
        exp_date = datetime.date.fromisoformat(exp)
    except ValueError:
        return LicenseStatus(False, "invalid_signature", "", "", lic_hwid, "", exp, 0)

    days_left = (exp_date - datetime.date.today()).days
    if days_left < 0:
        return LicenseStatus(
            False, "expired", str(payload.get("client", "")), str(payload.get("plan", "")),
            lic_hwid, str(payload.get("issued_at", "")), exp, 0,
        )
    return LicenseStatus(
        True, "ok", str(payload.get("client", "")), str(payload.get("plan", "")),
        lic_hwid, str(payload.get("issued_at", "")), exp, days_left,
    )


def activate_and_save(key: str, multi_hwid: bool = True) -> LicenseStatus:
    hwid = get_hardware_details(multi=multi_hwid)["hwid"]
    st = verify_license_key(key, expected_hwid=hwid)
    if st.valid:
        with open(_license_file(), "wb") as f:
            f.write(github_manager._dpapi_protect(key.strip().encode("utf-8")))
    return st


def ensure_trial_or_load(multi_hwid: bool = True) -> LicenseStatus:
    p = _license_file()
    hwid = get_hardware_details(multi=multi_hwid)["hwid"]
    if not os.path.isfile(p):
        trial_key = issue_license_key("Trial User", hwid, plan="Trial")
        with open(p, "wb") as f:
            f.write(github_manager._dpapi_protect(trial_key.encode("utf-8")))
    try:
        with open(p, "rb") as f:
            key = github_manager._dpapi_unprotect(f.read()).decode("utf-8")
        return verify_license_key(key, expected_hwid=hwid)
    except Exception:
        return LicenseStatus(False, "missing", "", "", hwid, "", "", 0)
