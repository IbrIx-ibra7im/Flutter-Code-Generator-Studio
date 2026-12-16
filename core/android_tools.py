"""Android Emulator Runner & Flutter-to-APK Release Builder."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field

from . import errors
from .errors import StudioError
from .sdk_runner import SdkRunner

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_DETACHED = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)


@dataclass
class ToolchainStatus:
    flutter_ok: bool
    dart_ok: bool
    android_ok: bool
    flutter_path: str = ""
    dart_path: str = ""
    android_sdk: str = ""
    adb_path: str = ""
    emulator_path: str = ""
    missing: list[str] = field(default_factory=list)

    @property
    def all_ok(self) -> bool:
        return self.flutter_ok and self.dart_ok and self.android_ok


@dataclass
class EmulatorInfo:
    id: str
    name: str
    details: str
    running: bool = False
    serial: str = ""
    source: str = "avd"


@dataclass
class ApkBuildResult:
    apk_path: str
    size_bytes: int
    duration_sec: float
    output: str


def detect_android_sdk(settings=None) -> str:
    candidates = []
    if settings and getattr(settings, "android_sdk", ""):
        candidates.append(settings.android_sdk)
    env = os.environ
    local = env.get("LOCALAPPDATA", "")
    for c in (
        env.get("ANDROID_HOME", ""),
        env.get("ANDROID_SDK_ROOT", ""),
        os.path.join(local, "Android", "Sdk") if local else "",
        r"C:\Android\Sdk",
        r"D:\Android\Sdk",
    ):
        if c:
            candidates.append(c)
    for c in candidates:
        if os.path.isdir(c) and (
            os.path.isdir(os.path.join(c, "platform-tools"))
            or os.path.isdir(os.path.join(c, "platforms"))
            or os.path.isdir(os.path.join(c, "emulator"))
        ):
            return c
    return next((c for c in candidates if os.path.isdir(c)), "")


def find_adb(settings=None) -> str:
    sdk = detect_android_sdk(settings)
    if sdk:
        exe = os.path.join(sdk, "platform-tools", "adb.exe" if sys.platform == "win32" else "adb")
        if os.path.isfile(exe):
            return exe
    return shutil.which("adb") or ""


def find_emulator_exe(settings=None) -> str:
    sdk = detect_android_sdk(settings)
    if sdk:
        exe = os.path.join(sdk, "emulator", "emulator.exe" if sys.platform == "win32" else "emulator")
        if os.path.isfile(exe):
            return exe
    return shutil.which("emulator") or ""


def find_aapt(settings=None) -> str:
    sdk = detect_android_sdk(settings)
    if sdk:
        bt = os.path.join(sdk, "build-tools")
        if os.path.isdir(bt):
            versions = sorted(os.listdir(bt), reverse=True)
            for ver in versions:
                exe = os.path.join(bt, ver, "aapt.exe" if sys.platform == "win32" else "aapt")
                if os.path.isfile(exe):
                    return exe
    return shutil.which("aapt") or ""


def check_toolchain(settings) -> ToolchainStatus:
    flutter_ok = bool(settings and settings.flutter_ok())
    flutter_path = settings.flutter_sdk if settings else ""

    dart_path = getattr(settings, "dart_sdk", "") if settings else ""
    if not dart_path and flutter_path:
        cand = os.path.join(flutter_path, "bin", "cache", "dart-sdk")
        if os.path.isdir(cand):
            dart_path = cand
    dart_exe = os.path.join(dart_path, "bin", "dart.exe" if sys.platform == "win32" else "dart") if dart_path else ""
    dart_ok = bool(dart_path and (os.path.isfile(dart_exe) or os.path.isdir(dart_path))) or bool(shutil.which("dart"))
    if not dart_path and dart_ok:
        dart_path = os.path.dirname(os.path.dirname(shutil.which("dart") or ""))

    android_sdk = detect_android_sdk(settings)
    adb_path = find_adb(settings)
    emulator_path = find_emulator_exe(settings)
    android_ok = bool(android_sdk or adb_path)

    missing = []
    if not flutter_ok:
        missing.append("Flutter SDK")
    if not dart_ok:
        missing.append("Dart SDK")
    if not android_ok:
        missing.append("Android SDK")

    return ToolchainStatus(
        flutter_ok=flutter_ok,
        dart_ok=dart_ok,
        android_ok=android_ok,
        flutter_path=flutter_path,
        dart_path=dart_path,
        android_sdk=android_sdk,
        adb_path=adb_path,
        emulator_path=emulator_path,
        missing=missing,
    )


def _run_capture(cmd: list[str], timeout: int = 12) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            creationflags=_NO_WINDOW if sys.platform == "win32" else 0,
        )
        return proc.returncode, proc.stdout.decode("utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def list_running_devices(settings=None) -> list[dict[str, str]]:
    """Returns running Android devices/emulators from `adb devices -l`."""
    adb = find_adb(settings)
    if not adb:
        return []
    code, out = _run_capture([adb, "devices", "-l"], timeout=10)
    if code != 0:
        return []
    devices: list[dict[str, str]] = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices"):
            continue
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            serial = parts[0]
            avd_name = ""
            if serial.startswith("emulator-"):
                c2, o2 = _run_capture([adb, "-s", serial, "emu", "avd", "name"], timeout=5)
                if c2 == 0:
                    avd_name = o2.splitlines()[0].strip() if o2.strip() else ""
            devices.append({"serial": serial, "avd": avd_name, "detail": " ".join(parts[2:])})
    return devices


def parse_flutter_emulators_output(output: str) -> list[EmulatorInfo]:
    items: list[EmulatorInfo] = []
    for raw in (output or "").splitlines():
        line = raw.strip()
        if "•" in line:
            parts = [p.strip() for p in line.split("•")]
            if len(parts) >= 2:
                eid = parts[0]
                name = parts[1]
                details = " · ".join(parts[2:]) if len(parts) > 2 else "Android Emulator"
                if "android" in details.lower() or "emulator" in eid.lower() or len(parts) >= 2:
                    items.append(EmulatorInfo(id=eid, name=name, details=details, source="flutter"))
    return items


def list_emulators(settings=None) -> list[EmulatorInfo]:
    """Discovers all Android emulators (via Android SDK emulator & flutter emulators) + running status."""
    found: dict[str, EmulatorInfo] = {}
    running = list_running_devices(settings)
    running_by_avd = {d["avd"].lower(): d["serial"] for d in running if d.get("avd")}

    # 1. Android SDK `emulator -list-avds`
    emu_exe = find_emulator_exe(settings)
    if emu_exe:
        code, out = _run_capture([emu_exe, "-list-avds"], timeout=10)
        if code == 0:
            for ln in out.splitlines():
                avd = ln.strip()
                if avd and not avd.startswith("INFO"):
                    ser = running_by_avd.get(avd.lower(), "")
                    found[avd.lower()] = EmulatorInfo(
                        id=avd,
                        name=avd.replace("_", " "),
                        details="Android Virtual Device (AVD)",
                        running=bool(ser),
                        serial=ser,
                        source="avd",
                    )

    # 2. `flutter emulators`
    if settings and settings.flutter_ok():
        try:
            code, out = SdkRunner(settings.flutter_sdk).flutter(["emulators"])
            if code == 0:
                for em in parse_flutter_emulators_output(out):
                    key = em.id.lower()
                    ser = running_by_avd.get(key, "") or running_by_avd.get(em.name.lower(), "")
                    if key in found:
                        found[key].details = em.details or found[key].details
                        if ser:
                            found[key].running = True
                            found[key].serial = ser
                    else:
                        em.running = bool(ser)
                        em.serial = ser
                        found[key] = em
        except StudioError:
            pass

    # 3. Also surface any running emulator not matched by AVD name
    matched_serials = {e.serial for e in found.values() if e.serial}
    for d in running:
        if d["serial"] not in matched_serials:
            label = d.get("avd") or d["serial"]
            found[d["serial"].lower()] = EmulatorInfo(
                id=d["avd"] or d["serial"],
                name=label,
                details=d.get("detail") or "Connected Android Device",
                running=True,
                serial=d["serial"],
                source="adb",
            )

    return list(found.values())


def launch_emulator(settings, emulator_id: str) -> str:
    """Starts the selected Android emulator in the background."""
    if not emulator_id:
        raise StudioError("Please select an Android emulator first", code="E_NO_EMU")
    emu_exe = find_emulator_exe(settings)
    if emu_exe:
        try:
            subprocess.Popen(
                [emu_exe, "-avd", emulator_id],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=_DETACHED if sys.platform == "win32" else 0,
            )
            errors.log("INFO", f"Launched AVD via emulator.exe: {emulator_id}")
            return f"Started emulator '{emulator_id}'. Wait a few seconds for Android to boot."
        except OSError as e:
            raise StudioError("Failed to start emulator.exe", str(e), "E_EMU_START")

    if settings and settings.flutter_ok():
        code, out = SdkRunner(settings.flutter_sdk).flutter(["emulators", "--launch", emulator_id])
        if code != 0:
            raise StudioError("Failed to launch emulator", out, "E_EMU_LAUNCH")
        return f"Launched emulator '{emulator_id}'."

    raise StudioError(
        "Neither Android emulator.exe nor Flutter SDK was found",
        "Set Android SDK or Flutter SDK path in Settings.",
        "E_EMU_MISSING",
    )


def stop_emulator(settings, serial: str) -> str:
    adb = find_adb(settings)
    if not adb:
        raise StudioError("adb.exe not found (install Android SDK platform-tools)", code="E_ADB_MISSING")
    if not serial:
        raise StudioError("No running emulator serial selected", code="E_NO_SERIAL")
    code, out = _run_capture([adb, "-s", serial, "emu", "kill"], timeout=10)
    if code != 0:
        raise StudioError("Could not stop emulator", out, "E_EMU_STOP")
    return f"Stopped emulator {serial}"


def extract_apk_package(settings, apk_path: str) -> tuple[str, str]:
    """Returns (package_name, launchable_activity) if extractable via aapt."""
    aapt = find_aapt(settings)
    if not aapt or not os.path.isfile(apk_path):
        return "", ""
    code, out = _run_capture([aapt, "dump", "badging", apk_path], timeout=10)
    if code != 0:
        return "", ""
    pkg_m = re.search(r"package:\s+name='([^']+)'", out)
    act_m = re.search(r"launchable-activity:\s+name='([^']+)'", out)
    return (pkg_m.group(1) if pkg_m else ""), (act_m.group(1) if act_m else "")


def install_and_run_apk(settings, apk_path: str, device_serial: str = "", on_output=None) -> str:
    """Installs an APK via adb and launches its main activity if detected."""
    if not apk_path or not os.path.isfile(apk_path):
        raise StudioError("Selected APK file does not exist", apk_path, "E_APK_MISSING")
    adb = find_adb(settings)
    if not adb:
        raise StudioError("adb.exe not found (Android SDK platform-tools missing)", code="E_ADB_MISSING")

    serial = device_serial.strip()
    if not serial:
        devices = list_running_devices(settings)
        if not devices:
            raise StudioError("No running Android emulator or device found", "Launch an emulator first.", "E_NO_DEVICE")
        serial = devices[0]["serial"]

    def log_line(msg: str) -> None:
        if on_output:
            on_output(msg)

    log_line(f"$ adb -s {serial} install -r \"{apk_path}\"\n")
    code, out = _run_capture([adb, "-s", serial, "install", "-r", apk_path], timeout=120)
    log_line(out + "\n")
    if code != 0 or "Failure" in out:
        raise StudioError("APK installation failed", out, "E_APK_INSTALL")

    pkg, act = extract_apk_package(settings, apk_path)
    if pkg and act:
        comp = f"{pkg}/{act}"
        log_line(f"$ adb -s {serial} shell am start -n {comp}\n")
        c2, o2 = _run_capture([adb, "-s", serial, "shell", "am", "start", "-n", comp], timeout=20)
        log_line(o2 + "\n")
        if c2 == 0:
            return f"Installed and launched {pkg} on {serial}"
    elif pkg:
        log_line(f"$ adb -s {serial} shell monkey -p {pkg} -c android.intent.category.LAUNCHER 1\n")
        _run_capture([adb, "-s", serial, "shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], timeout=20)
        return f"Installed and started {pkg} on {serial}"

    return f"Installed APK successfully on {serial}"


def run_flutter_on_device(settings, project_dir: str, device_serial: str = "") -> None:
    if not project_dir or not os.path.isfile(os.path.join(project_dir, "pubspec.yaml")):
        raise StudioError("Not a valid Flutter project (pubspec.yaml missing)", project_dir, "E_NOT_PROJECT")
    runner = SdkRunner(settings.flutter_sdk)
    runner.check()
    args = [runner.exe, "run"]
    if device_serial:
        args.extend(["-d", device_serial])
    if sys.platform == "win32":
        subprocess.Popen(["cmd.exe", "/k", *args], cwd=project_dir, creationflags=subprocess.CREATE_NEW_CONSOLE)


def _diagnose_build_error(output: str) -> str:
    low = (output or "").lower()
    if "cmdline-tools" in low or "android license" in low or "licenses not accepted" in low:
        return "Android SDK licenses not accepted. Run: flutter doctor --android-licenses"
    if "gradle" in low and ("failed" in low or "exception" in low):
        return "Gradle build failed. Check internet connection, Java JDK version, and android/build.gradle."
    if "could not resolve" in low or "pub get failed" in low:
        return "Dependency resolution failed during `flutter pub get`."
    if "no android sdk" in low or "android_home" in low:
        return "Android SDK is not configured properly."
    return "Build failed. Review the Build Logs below for exact compiler/Gradle details."


def build_release_apk(settings, project_dir: str, on_output=None, on_progress=None) -> ApkBuildResult:
    """Runs `flutter pub get` then `flutter build apk --release` with progress & log streaming."""
    if not project_dir or not os.path.isdir(project_dir):
        raise StudioError("Select a valid Flutter project folder", project_dir, "E_DIR")
    if not os.path.isfile(os.path.join(project_dir, "pubspec.yaml")):
        raise StudioError("Not a Flutter project (pubspec.yaml missing)", project_dir, "E_NOT_PROJECT")

    prog = on_progress or (lambda pct, st: None)
    log = on_output or (lambda txt: None)

    prog(10, "checking")
    tc = check_toolchain(settings)
    if not tc.flutter_ok or not tc.dart_ok or not tc.android_ok:
        raise StudioError(
            f"Missing required SDK(s): {', '.join(tc.missing)}",
            f"Flutter OK: {tc.flutter_ok}\nDart OK: {tc.dart_ok}\nAndroid SDK OK: {tc.android_ok}",
            "E_TOOLCHAIN",
        )

    runner = SdkRunner(settings.flutter_sdk)
    t0 = time.monotonic()
    full_logs: list[str] = []

    def emit(line: str) -> None:
        full_logs.append(line)
        log(line)

    prog(25, "pub_get")
    emit("$ flutter pub get\n")
    code, out1 = runner.pub_get(project_dir, emit)
    if code != 0:
        raise StudioError("flutter pub get failed", _diagnose_build_error(out1) + "\n\n" + out1[-3000:], "E_PUB_GET")

    prog(45, "building")
    emit("\n$ flutter build apk --release\n")
    pct_box = [45]

    def emit_build(line: str) -> None:
        emit(line)
        if pct_box[0] < 92:
            pct_box[0] = min(92, pct_box[0] + 2)
            prog(pct_box[0], "building")

    code2, out2 = runner.flutter(["build", "apk", "--release"], cwd=project_dir, on_output=emit_build)
    if code2 != 0:
        raise StudioError(
            "APK build failed",
            _diagnose_build_error(out2) + "\n\n" + out2[-3500:],
            "E_BUILD_APK",
        )

    default_apk = os.path.join(project_dir, "build", "app", "outputs", "flutter-apk", "app-release.apk")
    m = re.search(r"Built\s+([^\s]+\.apk)", out2)
    if m:
        cand = m.group(1)
        apk_path = cand if os.path.isabs(cand) else os.path.join(project_dir, cand)
    else:
        apk_path = default_apk

    if not os.path.isfile(apk_path) and os.path.isfile(default_apk):
        apk_path = default_apk

    size = os.path.getsize(apk_path) if os.path.isfile(apk_path) else 0
    prog(100, "done")
    return ApkBuildResult(
        apk_path=os.path.normpath(apk_path),
        size_bytes=size,
        duration_sec=round(time.monotonic() - t0, 1),
        output="".join(full_logs),
    )
