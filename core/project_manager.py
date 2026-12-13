import json
import os
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field

from . import generator, paths
from .errors import StudioError
from .sdk_runner import SdkRunner
from .settings import Settings

PENDING, RUN, OK, FAIL, SKIP = "pending", "run", "ok", "fail", "skip"

_RESERVED = set("""abstract as assert async await break case catch class const continue default do dynamic
else enum export extends extension external factory false final finally for get if implements import in
interface is late library mixin new null on operator part required rethrow return set static super switch
this throw true try typedef var void while with yield flutter test""".split())


@dataclass
class ProjectRecord:
    name: str
    path: str
    platforms: list = field(default_factory=list)
    last_opened: float = 0.0
    status: str = "ready"  # ready | analysis


@dataclass
class CreateOptions:
    name: str
    dir: str
    platforms: list
    packages: list = field(default_factory=list)
    starter_pages: list = field(default_factory=list)
    pub_get: bool = True
    analyze: bool = True
    vscode: bool = True
    run: bool = False


def validate_name(name):
    """Returns an error message, or None when valid."""
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name or ""):
        return "Project name: lowercase letters, digits and _ only, starting with a letter"
    if name in _RESERVED:
        return "This name is reserved by Dart/Flutter"
    return None


# ---- projects list (projects.json) ----
def _db():
    return os.path.join(paths.sub("config"), "projects.json")


def load():
    try:
        with open(_db(), encoding="utf-8") as f:
            items = json.load(f).get("projects", [])
        recs = [ProjectRecord(**{k: v for k, v in i.items() if k in ProjectRecord.__dataclass_fields__}) for i in items]
    except (OSError, ValueError, TypeError):
        return []
    return sorted(recs, key=lambda r: r.last_opened, reverse=True)


def _save(recs):
    with open(_db(), "w", encoding="utf-8") as f:
        json.dump({"projects": [asdict(r) for r in recs]}, f, indent=2, ensure_ascii=False)


def upsert(rec):
    recs = [r for r in load() if r.path != rec.path]
    _save([rec] + recs)


def touch(path):
    recs = load()
    for r in recs:
        if r.path == path:
            r.last_opened = time.time()
    _save(recs)


def set_status(path, status):
    recs = load()
    for r in recs:
        if r.path == path:
            r.status = status
    _save(recs)


def remove(path):
    """Removes from the list only; never deletes files."""
    _save([r for r in load() if r.path != path])


def days_since(ts):
    return int((time.time() - ts) // 86400)


def open_in_vscode(settings, path):
    if sys.platform == "win32":
        if settings.vscode and os.path.isfile(settings.vscode):
            subprocess.Popen([settings.vscode, path], creationflags=subprocess.DETACHED_PROCESS)
        else:  # needs `code` on PATH
            subprocess.Popen(["cmd.exe", "/c", "code", path], creationflags=subprocess.CREATE_NO_WINDOW)
    touch(path)


# ---- create ----
def create(settings: Settings, o: CreateOptions, on_step=None):
    """on_step(index, state, output=None); index is 1-based (7 steps). Raises StudioError."""
    def step(i, state, out=None):
        if on_step:
            on_step(i, state, out)

    err = validate_name(o.name)
    if err:
        raise StudioError(err, code="E_NAME")
    if not o.dir:
        raise StudioError("Choose a save folder", code="E_DIR")
    if not o.platforms:
        raise StudioError("Select at least one platform", code="E_PLATFORM")
    path = os.path.join(o.dir, o.name)
    if os.path.exists(path):
        raise StudioError("A folder with this name already exists", path, "E_EXISTS")

    sdk = SdkRunner(settings.flutter_sdk)
    rec = ProjectRecord(o.name, path, list(o.platforms), time.time())
    current = [1]

    def out(i):
        return lambda t: step(i, RUN, t)

    try:
        current[0] = 1; step(1, RUN)
        sdk.check()
        step(1, OK)

        current[0] = 2; step(2, RUN)
        os.makedirs(o.dir, exist_ok=True)
        code, text = sdk.flutter(["create", "--platforms=" + ",".join(o.platforms),
                                  "--project-name", o.name, path], o.dir, out(2))
        if code != 0:
            raise StudioError("flutter create failed", text, "E_CREATE")
        step(2, OK)

        current[0] = 3
        if o.starter_pages:
            step(3, RUN)
            for kind in o.starter_pages:
                generator.save_to_project(path, generator.generate(kind))
            step(3, OK)
        else:
            step(3, SKIP)

        current[0] = 4
        if o.packages:  # `flutter pub add` edits pubspec.yaml and also runs pub get
            step(4, RUN)
            code, text = sdk.flutter(["pub", "add", *o.packages], path, out(4))
            if code != 0:
                raise StudioError("flutter pub add failed", text, "E_PUB_ADD")
            step(4, OK)
        else:
            step(4, SKIP)

        current[0] = 5
        if o.pub_get:
            step(5, RUN)
            code, text = sdk.pub_get(path, out(5))
            if code != 0:
                raise StudioError("flutter pub get failed", text, "E_PUB_GET")
            step(5, OK)
        else:
            step(5, SKIP)

        current[0] = 6
        if o.analyze:
            step(6, RUN)
            clean, _, _ = sdk.analyze(path, out(6))  # issues do not undo the project
            if not clean:
                rec.status = "analysis"
            step(6, OK if clean else FAIL)
        else:
            step(6, SKIP)

        upsert(rec)

        current[0] = 7
        if o.vscode:
            step(7, RUN)
            open_in_vscode(settings, path)
            step(7, OK)
        else:
            step(7, SKIP)
        if o.run:
            sdk.run(path)
    except StudioError as e:
        step(current[0], FAIL, e.detail or e.message)
        raise
    return rec
