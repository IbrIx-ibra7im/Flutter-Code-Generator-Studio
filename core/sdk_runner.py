"""Runs flutter commands, streaming output line by line (call from a worker thread)."""
import os
import re
import subprocess
import sys

from . import errors
from .errors import StudioError

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class SdkRunner:
    def __init__(self, flutter_sdk):
        self.sdk = flutter_sdk

    @property
    def exe(self):
        return os.path.join(self.sdk, "bin", "flutter.bat")

    def check(self):
        if not self.sdk:
            raise StudioError("Flutter SDK path is not set (Settings)", code="E_SDK_UNSET")
        if not os.path.isfile(self.exe):
            raise StudioError("flutter.bat not found in the Flutter SDK folder", self.exe, "E_SDK_MISSING")

    def flutter(self, args, cwd=None, on_output=None):
        """Returns (exit_code, full_output)."""
        self.check()
        try:
            proc = subprocess.Popen([self.exe, *args], cwd=cwd, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, creationflags=_NO_WINDOW)
        except OSError as e:
            raise StudioError("Could not start flutter", str(e), "E_START")
        chunks = []
        for raw in iter(proc.stdout.readline, b""):
            line = raw.decode("utf-8", errors="replace")
            chunks.append(line)
            if on_output:
                on_output(line)
        proc.stdout.close()
        code = proc.wait()
        errors.log("INFO", f"flutter {' '.join(args)} -> exit {code}")
        return code, "".join(chunks)

    def pub_get(self, cwd, on_output=None):
        return self.flutter(["pub", "get"], cwd, on_output)

    def analyze(self, cwd, on_output=None):
        """Returns (clean, issue_count, output)."""
        code, out = self.flutter(["analyze"], cwd, on_output)
        m = re.search(r"(\d+) issues? found", out)
        return code == 0, int(m.group(1)) if m else 0, out

    def run(self, cwd):
        """Opens a separate console window running `flutter run`."""
        self.check()
        if sys.platform == "win32":
            subprocess.Popen(["cmd.exe", "/k", self.exe, "run"], cwd=cwd,
                             creationflags=subprocess.CREATE_NEW_CONSOLE)
