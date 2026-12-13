import datetime
import os

from . import paths


class StudioError(Exception):
    def __init__(self, message, detail=None, code="E_GENERIC"):
        super().__init__(message)
        self.message = message
        self.detail = detail
        self.code = code


def log(level, msg):
    try:
        with open(os.path.join(paths.sub("logs"), "app.log"), "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now().isoformat()} [{level}] {msg}\n")
    except OSError:
        pass  # logging must never crash the app
