import json
import os
import re
import shutil
from dataclasses import asdict, dataclass, fields

from . import paths


@dataclass
class Settings:
    flutter_sdk: str = ""
    dart_sdk: str = ""
    vscode: str = ""
    android_studio: str = ""
    github_repo: str = "https://github.com/USERNAME/REPOSITORY"
    projects_dir: str = ""
    language: str = "ar"
    theme: str = "light"
    auto_update: bool = True

    # ---- persistence ----
    @staticmethod
    def _file():
        return os.path.join(paths.sub("config"), "settings.json")

    @classmethod
    def load(cls):
        s = cls()
        try:
            with open(cls._file(), encoding="utf-8") as f:
                data = json.load(f)
            for fld in fields(cls):
                if fld.name in data and isinstance(data[fld.name], type(getattr(s, fld.name))):
                    setattr(s, fld.name, data[fld.name])
        except (OSError, ValueError):
            pass  # missing/corrupt file -> defaults
        return s

    def save(self):
        with open(self._file(), "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=2, ensure_ascii=False)

    # ---- helpers ----
    @property
    def flutter_bat(self):
        return os.path.join(self.flutter_sdk, "bin", "flutter.bat")

    def flutter_ok(self):
        return bool(self.flutter_sdk) and os.path.isfile(self.flutter_bat)

    def update_url(self):
        """https://github.com/USER/REPO -> raw update.json URL (branch main)."""
        m = re.search(r"github\.com/([^/]+)/([^/\s]+)", self.github_repo)
        if not m or m.group(1) == "USERNAME":
            return None
        repo = re.sub(r"\.git$", "", m.group(2))
        return f"https://raw.githubusercontent.com/{m.group(1)}/{repo}/main/update.json"

    def check(self):
        """The green check marks on the settings page."""
        def exists(p):
            return bool(p) and os.path.exists(p)
        return {
            "flutter_sdk": self.flutter_ok(), "dart_sdk": exists(self.dart_sdk), "vscode": exists(self.vscode),
            "android_studio": exists(self.android_studio), "projects_dir": exists(self.projects_dir),
        }

    def auto_detect(self):
        """Fill empty tool paths from common locations / PATH."""
        env = os.environ
        home, local = env.get("USERPROFILE", ""), env.get("LOCALAPPDATA", "")
        pf = env.get("ProgramFiles", r"C:\Program Files")
        if not self.flutter_sdk:
            for c in (r"C:\src\flutter", os.path.join(home, "flutter"), r"C:\flutter", r"D:\flutter"):
                if os.path.isfile(os.path.join(c, "bin", "flutter.bat")):
                    self.flutter_sdk = c
                    break
            else:
                found = shutil.which("flutter")
                if found:
                    root = os.path.dirname(os.path.dirname(found))
                    if os.path.isfile(os.path.join(root, "bin", "flutter.bat")):
                        self.flutter_sdk = root
        if not self.dart_sdk and self.flutter_sdk:
            d = os.path.join(self.flutter_sdk, "bin", "cache", "dart-sdk")
            if os.path.isdir(d):
                self.dart_sdk = d
        if not self.vscode:
            for c in (os.path.join(local, "Programs", "Microsoft VS Code", "Code.exe"),
                      os.path.join(pf, "Microsoft VS Code", "Code.exe")):
                if os.path.isfile(c):
                    self.vscode = c
                    break
        if not self.android_studio:
            c = os.path.join(pf, "Android", "Android Studio", "bin", "studio64.exe")
            if os.path.isfile(c):
                self.android_studio = c
