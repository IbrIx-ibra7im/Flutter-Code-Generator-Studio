"""Copy Protection & Runtime Security: Anti-Screen-Capture, Anti-Debug, Anti-Tamper."""
from __future__ import annotations

import ctypes
import ctypes.wintypes
import hashlib
import sys
from dataclasses import dataclass, field

CAPTURE_BLACKLIST = [
    ("OBS Studio", "تسجيل/بت", "Record/Stream", ["obs64.exe", "obs32.exe"]),
    ("Bandicam / Camtasia", "تسجيل شاشة", "Screen Record", ["bdcam.exe", "bandicam.exe", "camtasia.exe", "camrecorder.exe"]),
    ("Snipping Tool", "التقاط لقطة", "Screenshot", ["snippingtool.exe", "screenclippinghost.exe"]),
    ("Zoom / Teams", "بث مباشر", "Screen Share", ["zoom.exe", "teams.exe", "ms-teams.exe"]),
]

ANALYSIS_BLACKLIST = [
    "x64dbg.exe", "x32dbg.exe", "ida.exe", "ida64.exe",
    "ghidra.exe", "cheatengine-x86_64.exe", "cheatengine-i386.exe",
    "ollydbg.exe", "processhacker.exe",
]


@dataclass
class SecurityReport:
    capture_tools_detected: list[str] = field(default_factory=list)
    debugger_attached: bool = False
    analysis_tools_detected: list[str] = field(default_factory=list)
    tampered: bool = False

    @property
    def has_capture_risk(self) -> bool:
        return bool(self.capture_tools_detected)

    @property
    def has_debug_risk(self) -> bool:
        return self.debugger_attached or bool(self.analysis_tools_detected) or self.tampered


def apply_window_capture_protection(hwnd: int, enable: bool) -> bool:
    """Applies Windows SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE = 0x11)."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        WDA_NONE = 0x00000000
        WDA_EXCLUDEFROMCAPTURE = 0x00000011
        res = ctypes.windll.user32.SetWindowDisplayAffinity(
            ctypes.wintypes.HWND(hwnd),
            ctypes.wintypes.DWORD(WDA_EXCLUDEFROMCAPTURE if enable else WDA_NONE),
        )
        return bool(res)
    except Exception:
        return False


def running_process_names() -> set[str]:
    """Zero-dependency Windows process enumeration via CreateToolhelp32Snapshot."""
    if sys.platform != "win32":
        return set()
    TH32CS_SNAPPROCESS = 0x00000002

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", ctypes.wintypes.DWORD),
            ("cntUsage", ctypes.wintypes.DWORD),
            ("th32ProcessID", ctypes.wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
            ("th32ModuleID", ctypes.wintypes.DWORD),
            ("cntThreads", ctypes.wintypes.DWORD),
            ("th32ParentProcessID", ctypes.wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", ctypes.wintypes.DWORD),
            ("szExeFile", ctypes.c_wchar * 260),
        ]

    names: set[str] = set()
    k32 = ctypes.windll.kernel32
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap == -1 or snap == ctypes.wintypes.HANDLE(-1).value:
        return names
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        if k32.Process32FirstW(snap, ctypes.byref(entry)):
            while True:
                names.add(entry.szExeFile.lower())
                if not k32.Process32NextW(snap, ctypes.byref(entry)):
                    break
    finally:
        k32.CloseHandle(snap)
    return names


def is_debugger_attached() -> bool:
    if sys.gettrace() is not None:
        return True
    if sys.platform == "win32":
        try:
            return bool(ctypes.windll.kernel32.IsDebuggerPresent())
        except Exception:
            return False
    return False


def executable_sha256() -> str:
    target = sys.executable if getattr(sys, "frozen", False) else __file__
    h = hashlib.sha256()
    try:
        with open(target, "rb") as f:
            for blk in iter(lambda: f.read(1 << 20), b""):
                h.update(blk)
        return h.hexdigest()
    except OSError:
        return ""


def run_security_checks(settings: object, expected_hash: str = "") -> SecurityReport:
    rep = SecurityReport()
    need_procs = bool(
        getattr(settings, "anti_capture_detect_apps", False)
        or getattr(settings, "anti_debug_tools", False)
    )
    procs = running_process_names() if need_procs else set()

    if getattr(settings, "anti_capture_detect_apps", False):
        for label, _, _, exes in CAPTURE_BLACKLIST:
            if any(x in procs for x in exes):
                rep.capture_tools_detected.append(label)

    if getattr(settings, "anti_debug_attach", False):
        rep.debugger_attached = is_debugger_attached()

    if getattr(settings, "anti_debug_tools", False):
        rep.analysis_tools_detected = [x for x in ANALYSIS_BLACKLIST if x in procs]

    if getattr(settings, "anti_tamper_hash", False) and expected_hash:
        actual = executable_sha256()
        rep.tampered = bool(actual) and actual.lower() != expected_hash.lower()

    return rep
