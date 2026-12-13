"""Renders Dart code from templates/*.tpl.
Template syntax (tags must not be nested):
  {{name}}   {{#if flag}}...{{/if}}   {{#unless flag}}...{{/unless}}
"""
import os
import re
from dataclasses import dataclass

from . import paths
from .errors import StudioError

REGISTRY = {
    "login": dict(title="Login Page", file="login_page.tpl", default_class="LoginPage",
                  default_file="login_page.dart", requires_stateful=True,
                  options={"email": True, "password": True, "google": False, "remember": True}),
    "dashboard": dict(title="Dashboard", file="dashboard.tpl", default_class="DashboardPage",
                      default_file="dashboard_page.dart", requires_stateful=False,
                      options={"drawer": True}),
    # To add a template: drop a .tpl into templates/ and add an entry here.
}

_IF = re.compile(r"\{\{#if (\w+)\}\}\n?(.*?)\{\{/if\}\}\n?", re.S)
_UNLESS = re.compile(r"\{\{#unless (\w+)\}\}\n?(.*?)\{\{/unless\}\}\n?", re.S)
_VAR = re.compile(r"\{\{(\w+)\}\}")


def render(tpl, flags, variables):
    tpl = _IF.sub(lambda m: m.group(2) if flags.get(m.group(1)) else "", tpl)
    tpl = _UNLESS.sub(lambda m: "" if flags.get(m.group(1)) else m.group(2), tpl)
    return _VAR.sub(lambda m: str(variables.get(m.group(1), m.group(0))), tpl)


@dataclass
class GeneratedCode:
    code: str
    file_name: str
    class_name: str

    @property
    def rel_path(self):
        return os.path.join("lib", "pages", self.file_name)


def generate(kind, class_name=None, file_name=None, stateful=True, options=None):
    d = REGISTRY.get(kind)
    if not d:
        raise StudioError(f"Unknown code type: {kind}", code="E_KIND")
    cls = (class_name or "").strip() or d["default_class"]
    fname = (file_name or "").strip() or d["default_file"]
    if not re.fullmatch(r"[A-Z][A-Za-z0-9]*", cls):
        raise StudioError("Class name must be PascalCase, e.g. LoginPage", cls, "E_CLASS")
    if not re.fullmatch(r"[a-z][a-z0-9_]*\.dart", fname):
        raise StudioError("File name must be snake_case and end with .dart", fname, "E_FILE")
    if d["requires_stateful"] and not stateful:
        raise StudioError(f"{d['title']} needs a StatefulWidget (it holds controllers)", code="E_WIDGET")
    try:
        with open(paths.resource("templates", d["file"]), encoding="utf-8") as f:
            tpl = f.read()
    except OSError as e:
        raise StudioError(f"Template not found: {d['file']}", str(e), "E_TPL")
    flags = {**d["options"], **(options or {}), "stateful": stateful}
    return GeneratedCode(render(tpl, flags, {"class": cls, "file": fname}), fname, cls)


def save_to_project(project_path, g, overwrite=False):
    if not os.path.isfile(os.path.join(project_path, "pubspec.yaml")):
        raise StudioError("Not a Flutter project (pubspec.yaml missing)", project_path, "E_NOT_PROJECT")
    target = os.path.join(project_path, g.rel_path)
    if os.path.exists(target) and not overwrite:
        raise StudioError("File already exists", target, "E_EXISTS")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8", newline="\n") as f:
        f.write(g.code)
    return target
