"""Where things live. Writable data goes to %APPDATA%, resources ship with the app."""
import os
import sys

APP_NAME = "FlutterCodeGeneratorStudio"
FROZEN = getattr(sys, "frozen", False)


def data_dir():
    base = os.environ.get("FCGS_DATA")
    if not base:
        root = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
        base = os.path.join(root, APP_NAME)
    os.makedirs(base, exist_ok=True)
    return base


def sub(name):
    d = os.path.join(data_dir(), name)
    os.makedirs(d, exist_ok=True)
    return d


def app_dir():
    """Folder that the updater replaces (the folder with the .exe when packaged)."""
    if FROZEN:
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def exe_name():
    return os.path.basename(sys.executable) if FROZEN else "python.exe"


def resource(*parts):
    base = getattr(sys, "_MEIPASS", None) or app_dir()
    return os.path.join(base, *parts)
