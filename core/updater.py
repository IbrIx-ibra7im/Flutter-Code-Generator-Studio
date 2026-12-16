"""GitHub update flow:
 1 read update.json (or fall back to GitHub Releases)  2 compare versions
 3 (UI dialog)  4 download with progress
 5 verify SHA-256    6 backup            7 install on restart  8 roll back on failure

update.json (repo root, branch main):
 {"version":"1.1.0","date":"2026-12-12","size":79331123,
  "url":"https://github.com/USER/REPO/releases/download/v1.1.0/FCGS-1.1.0.zip",
  "sha256":"<64 hex>","notes":["..."]}
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from . import errors, paths
from .errors import StudioError

APP_VERSION = "2.0.0"
_UA = {"User-Agent": "FlutterCodeGeneratorStudio"}


def parse_version(v):
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)", str(v))
    return tuple(int(x) for x in m.groups()) if m else None


def compare(a, b):
    """1 if a > b, -1 if a < b, 0 if equal, None if invalid."""
    x, y = parse_version(a), parse_version(b)
    if x is None or y is None:
        return None
    return (x > y) - (x < y)


@dataclass
class UpdateInfo:
    version: str
    date: str
    size: int
    url: str
    sha256: str
    notes: list = field(default_factory=list)
    min_required_version: str = ""

    @property
    def available(self):
        return compare(self.version, APP_VERSION) == 1


@dataclass
class DownloadProgress:
    downloaded: int
    total: int
    bytes_per_sec: float
    remaining_seconds: int

    @property
    def percent(self):
        return min(100, int(self.downloaded * 100 / self.total)) if self.total > 0 else 0


# ---- steps 1+2 ----
def parse_manifest(raw, require_https=True):
    try:
        j = json.loads(raw)
        if not isinstance(j, dict):
            raise ValueError("not an object")
    except ValueError as e:
        raise StudioError("update.json is not valid JSON", str(e), "E_MANIFEST")
    version, url = str(j.get("version", "")), str(j.get("url", ""))
    digest = str(j.get("sha256", "")).lower()
    if parse_version(version) is None:
        raise StudioError("update.json: bad version", version, "E_MANIFEST")
    if require_https and not url.startswith("https://"):
        raise StudioError("update.json: url must be https", url, "E_MANIFEST")
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise StudioError("update.json: sha256 must be 64 hex characters", code="E_MANIFEST")
    return UpdateInfo(version, str(j.get("date", "")), int(j.get("size") or 0), url, digest,
                      [str(n) for n in j.get("notes", [])], str(j.get("min_required_version", "")))


def fetch_manifest(url, require_https=True, timeout=20):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=_UA), timeout=timeout) as r:
            raw = r.read(1_000_000)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise StudioError("Update manifest not found; checking GitHub releases instead", str(e),
                              "E_MANIFEST_NOT_FOUND")
        raise StudioError("Could not reach GitHub", str(e), "E_CHECK")
    except (urllib.error.URLError, OSError) as e:
        raise StudioError("Could not reach GitHub", str(e), "E_CHECK")
    return parse_manifest(raw, require_https)


def parse_release(raw):
    try:
        release = json.loads(raw)
        if not isinstance(release, dict):
            raise ValueError("not an object")
    except ValueError as e:
        raise StudioError("GitHub release information is not valid JSON", str(e), "E_RELEASE")

    version = str(release.get("tag_name", ""))
    if parse_version(version) is None:
        raise StudioError("GitHub release has an invalid version tag", version, "E_RELEASE")

    date = str(release.get("published_at", ""))[:10]
    notes = [line.strip() for line in str(release.get("body", "")).splitlines() if line.strip()][:8]
    if not notes:
        notes = ["GitHub release"]

    if compare(version, APP_VERSION) != 1:
        return UpdateInfo(version, date, 0, "", "", notes)

    asset_name = f"FCGS-{version.lstrip('v')}.zip"
    asset = next((item for item in release.get("assets", [])
                  if isinstance(item, dict) and item.get("name") == asset_name), None)
    digest = str(asset.get("digest", "")) if asset else ""
    if digest.startswith("sha256:"):
        digest = digest[len("sha256:"):]
    digest = digest.lower()
    url = str(asset.get("browser_download_url", "")) if asset else ""
    if not asset or not re.fullmatch(r"[0-9a-f]{64}", digest) or not url.startswith("https://"):
        raise StudioError("A newer GitHub release exists but has no verified update package",
                          f"Expected {asset_name} with a SHA-256 digest", "E_RELEASE_ASSET")
    return UpdateInfo(version, date, int(asset.get("size") or 0), url, digest, notes)


def fetch_latest_release(settings, timeout=20):
    url = settings.latest_release_url()
    if not url:
        raise StudioError("Invalid GitHub repository URL", settings.github_repo, "E_REPO")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=_UA), timeout=timeout) as r:
            raw = r.read(1_000_000)
    except (urllib.error.URLError, OSError) as e:
        raise StudioError("Could not check GitHub releases", str(e), "E_CHECK")
    return parse_release(raw)


def check(settings):
    url = settings.update_url()
    if not url:
        raise StudioError("Set the GitHub repository URL in Settings first", code="E_REPO")
    try:
        return fetch_manifest(url)
    except StudioError as e:
        if e.code != "E_MANIFEST_NOT_FOUND":
            raise
        return fetch_latest_release(settings)


# ---- step 4 ----
def download(info, on_progress=None, cancel=None, dest_dir=None, require_https=True):
    """Returns the downloaded file path. `cancel` is a threading.Event."""
    if require_https and not info.url.startswith("https://"):
        raise StudioError("Refusing a non-https download url", info.url, "E_DOWNLOAD")
    dest = os.path.join(dest_dir or paths.sub("downloads"), f"FCGS-{info.version}.zip")
    if os.path.exists(dest):
        os.remove(dest)
    try:
        resp = urllib.request.urlopen(urllib.request.Request(info.url, headers=_UA), timeout=30)
    except (urllib.error.URLError, OSError) as e:  # urllib follows GitHub's redirects
        raise StudioError("Download failed", str(e), "E_DOWNLOAD")
    total = int(resp.headers.get("Content-Length") or 0) or info.size
    got, start, last = 0, time.monotonic(), 0.0
    try:
        with resp, open(dest, "wb") as f:
            while True:
                if cancel is not None and cancel.is_set():
                    raise StudioError("Download cancelled", code="E_CANCEL")
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk)
                now = time.monotonic()
                if on_progress and now - last >= 0.1:
                    last = now
                    rate = got / max(now - start, 1e-6)
                    on_progress(DownloadProgress(got, total, rate, int((total - got) / rate) if total else 0))
    except (StudioError, OSError) as e:
        if os.path.exists(dest):
            os.remove(dest)
        if isinstance(e, StudioError):
            raise
        raise StudioError("Download failed", str(e), "E_DOWNLOAD")
    if on_progress:
        on_progress(DownloadProgress(got, max(total, got), 0.0, 0))
    return dest


# ---- step 5 ----
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def verify(path, expected):
    actual = sha256_file(path)
    if actual != expected.lower():
        os.remove(path)  # never keep a file that failed verification
        raise StudioError("Update file is corrupted or was modified. It was discarded.",
                          f"expected {expected}\nactual   {actual}", "E_HASH_MISMATCH")


# ---- step 6 ----
def backup(app_dir=None, dest_root=None):
    src = app_dir or paths.app_dir()
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = os.path.join(dest_root or paths.sub("backups"), f"v{APP_VERSION}_{stamp}")
    try:
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__"))
    except (OSError, shutil.Error) as e:
        raise StudioError("Backup failed, update stopped", str(e), "E_BACKUP")
    return dest


# ---- steps 7+8 ----
_BAT = r"""@echo off
set "APP=@APP@"
set "ZIP=@ZIP@"
set "BAK=@BAK@"
set "STAGE=@STAGE@"
set "LOG=@LOG@"
set "EXE=@EXE@"
set /a n=0
:wait
set /a n+=1
if %n% gtr 30 goto fail
tasklist /fi "imagename eq %EXE%" 2>nul | find /i "%EXE%" >nul
if not errorlevel 1 (
  ping -n 2 127.0.0.1 >nul
  goto wait
)
if exist "%STAGE%" rmdir /s /q "%STAGE%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%ZIP%' -DestinationPath '%STAGE%' -Force"
if errorlevel 1 goto fail
xcopy "%STAGE%\*" "%APP%\" /E /Y /Q >nul
if errorlevel 1 goto fail
>"%LOG%" echo ok @VER@
start "" "%APP%\%EXE%"
exit /b 0
:fail
xcopy "%BAK%\*" "%APP%\" /E /Y /Q >nul
>"%LOG%" echo failed
start "" "%APP%\%EXE%"
exit /b 1
"""


def build_install_script(info, zip_path, backup_dir, app_dir=None, exe=None):
    values = {"APP": app_dir or paths.app_dir(), "ZIP": zip_path, "BAK": backup_dir,
              "STAGE": os.path.join(paths.data_dir(), "staging"),
              "LOG": os.path.join(paths.sub("logs"), "update_result.txt"),
              "EXE": exe or paths.exe_name(), "VER": info.version}
    text = _BAT
    for k, v in values.items():
        text = text.replace(f"@{k}@", v)
    return text.replace("\n", "\r\n")


def install(info, zip_path, backup_dir):
    """Writes + starts the installer script. The caller must quit the app right after."""
    bat = os.path.join(paths.data_dir(), "apply_update.bat")
    try:
        with open(bat, "w", encoding="utf-8", newline="") as f:
            f.write(build_install_script(info, zip_path, backup_dir))
        if sys.platform == "win32":
            subprocess.Popen(["cmd.exe", "/c", bat],
                             creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    except OSError as e:
        raise StudioError("Could not start the installer script", str(e), "E_INSTALL")


def last_result():
    """"ok 1.1.0", "failed" or None when no update ran."""
    p = os.path.join(paths.sub("logs"), "update_result.txt")
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            r = f.read().strip()
        os.remove(p)
        return r
    except OSError:
        return None


def run_pipeline(info, on_progress=None, cancel=None, on_phase=None):
    """Download -> verify -> backup -> install. Call from a worker thread."""
    phase = on_phase or (lambda p: None)
    phase("downloading")
    zip_path = download(info, on_progress, cancel)
    phase("verifying")
    verify(zip_path, info.sha256)
    phase("backup")
    bak = backup()
    history_record(info.version, "installing")
    phase("installing")
    install(info, zip_path, bak)
    errors.log("INFO", f"update {info.version} handed to installer script")


# ---- update history & forced update policy ----
def _history_file():
    return os.path.join(paths.sub("logs"), "update_history.json")


def history_load():
    try:
        with open(_history_file(), encoding="utf-8") as f:
            items = json.load(f)
        if isinstance(items, list):
            return items
    except (OSError, ValueError):
        pass
    return [{"version": APP_VERSION, "status": "installed", "date": datetime.date.today().isoformat()}]


def history_record(version, status):
    items = [i for i in history_load() if i.get("version") != version]
    items.insert(0, {"version": version, "status": status, "date": datetime.date.today().isoformat()})
    try:
        with open(_history_file(), "w", encoding="utf-8") as f:
            json.dump(items[:20], f, indent=2)
    except OSError:
        pass


def evaluate_forced_update(settings, info=None, online=True):
    """Returns (must_block: bool, required_version: str, grace_days_left: int)."""
    if not getattr(settings, "forced_update_enabled", False):
        return False, "", 0
    min_ver = (getattr(info, "min_required_version", "") or getattr(settings, "min_required_version", "")).strip()
    if not min_ver or compare(APP_VERSION, min_ver) != -1:
        return False, min_ver, 0

    grace_file = os.path.join(paths.sub("config"), "offline_grace.json")
    if not online and getattr(settings, "forced_update_grace_offline", True):
        max_days = max(0, int(getattr(settings, "grace_period_days", 3)))
        now = time.time()
        first_seen = now
        try:
            with open(grace_file, encoding="utf-8") as f:
                first_seen = float(json.load(f).get("first_offline_ts", now))
        except (OSError, ValueError):
            try:
                with open(grace_file, "w", encoding="utf-8") as f:
                    json.dump({"first_offline_ts": now}, f)
            except OSError:
                pass
        elapsed_days = (now - first_seen) / 86400.0
        left = max(0, int(max_days - elapsed_days))
        if elapsed_days < max_days:
            return False, min_ver, left

    return bool(getattr(settings, "forced_update_block", True)), min_ver, 0
