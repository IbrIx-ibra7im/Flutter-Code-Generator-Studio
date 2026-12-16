"""Testing & Debugging Manager: Flutter CLI runner, health checks, issue parser & auto-fix."""
from __future__ import annotations

import datetime
import os
import re
from dataclasses import dataclass
from typing import Any

from . import api_manager, database_manager, paths, screen_manager
from .sdk_runner import SdkRunner
from .studio_state import StudioState


@dataclass
class AnalyzeIssue:
    severity: str  # error | warning | info
    message: str
    file_path: str
    line: int
    fix_kind: str  # create_screen | remove_unused_import | add_const | inspect


@dataclass
class HealthCheckResult:
    name_ar: str
    name_en: str
    ok: bool
    detail: str


_ISSUE_RE = re.compile(r"^\s*(error|warning|info)\s+[•\-]\s+(.+?)\s+[•\-]\s+([^\s:]+):(\d+):(\d+)", re.M | re.I)
_MISSING_SCREEN_RE = re.compile(r"Undefined name '([A-Za-z0-9_]+Screen)'")


def parse_analyze_output(output: str) -> list[AnalyzeIssue]:
    issues: list[AnalyzeIssue] = []
    for m in _ISSUE_RE.finditer(output or ""):
        sev = m.group(1).lower()
        msg = m.group(2).strip()
        fpath = m.group(3).strip()
        line = int(m.group(4))
        fix_kind = "inspect"
        if _MISSING_SCREEN_RE.search(msg):
            fix_kind = "create_screen"
        elif "Unused import" in msg:
            fix_kind = "remove_unused_import"
        elif "Prefer const" in msg:
            fix_kind = "add_const"
        issues.append(AnalyzeIssue(sev, msg, fpath, line, fix_kind))
    return issues


def auto_fix_issue(project_dir: str, issue: AnalyzeIssue, state: StudioState | None = None) -> str:
    """Applies a safe deterministic fix for supported issue types."""
    if issue.fix_kind == "create_screen":
        m = _MISSING_SCREEN_RE.search(issue.message)
        scr_name = m.group(1) if m else "NewScreen"
        if state is not None:
            screen_manager.create_screen_from_template(state, "Home", scr_name)
        if project_dir and os.path.isdir(project_dir):
            snake = "".join(("_" + c.lower() if c.isupper() and i > 0 else c.lower()) for i, c in enumerate(scr_name))
            target = os.path.join(project_dir, "lib", "screens", f"{snake}.dart")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8", newline="\n") as f:
                f.write(
                    f"import 'package:flutter/material.dart';\n\n"
                    f"class {scr_name} extends StatelessWidget {{\n"
                    f"  const {scr_name}({{super.key}});\n"
                    f"  @override\n  Widget build(BuildContext context) => Scaffold(appBar: AppBar(title: const Text('{scr_name}')));\n"
                    f"}}\n"
                )
        return f"Created {scr_name}"

    if issue.fix_kind == "remove_unused_import" and project_dir:
        full = os.path.join(project_dir, issue.file_path)
        if os.path.isfile(full):
            with open(full, encoding="utf-8") as f:
                lines = f.readlines()
            idx = issue.line - 1
            if 0 <= idx < len(lines) and lines[idx].lstrip().startswith("import "):
                lines.pop(idx)
                with open(full, "w", encoding="utf-8", newline="\n") as f:
                    f.writelines(lines)
                return f"Removed unused import at {issue.file_path}:{issue.line}"
    return "Manual review required"


def run_health_checks(state: StudioState) -> list[HealthCheckResult]:
    results: list[HealthCheckResult] = []
    # 1. Screen routes check
    nav_issues = screen_manager.validate_navigation(state)
    errors_cnt = sum(1 for i in nav_issues if i.severity == "error")
    edges = screen_manager.extract_navigation_edges(state)
    results.append(HealthCheckResult(
        "فحص مسارات الشاشات", "Screen Routes Check",
        errors_cnt == 0,
        f"{len(edges) - errors_cnt} / {len(edges)} OK" if errors_cnt else f"{len(edges)} / {len(edges)} OK",
    ))

    # 2. UI widgets check
    empty_screens = [s["name"] for s in state.screens if not s.get("widgets")]
    results.append(HealthCheckResult(
        "فحص عناصر الواجهة", "UI Widgets Check",
        len(empty_screens) == 0,
        "All screens have widgets" if not empty_screens else f"{len(empty_screens)} empty screen(s)",
    ))

    # 3. Database connection check
    db = state.data.get("database", {})
    ok_db, ms_db, msg_db = database_manager.test_connection(
        db.get("provider", "SQLite"), db.get("url", ""), db.get("anon_key", ""), db.get("active_table", "")
    )
    results.append(HealthCheckResult(
        "الاتصال بقاعدة البيانات", "Database Connection",
        ok_db, f"{ms_db}ms — {msg_db}",
    ))

    # 4. API check
    reqs = state.data.get("apis", {}).get("requests", [])
    if reqs:
        resp = api_manager.execute_request(reqs[0], timeout=5)
        results.append(HealthCheckResult(
            "فحص API", "API Health Check",
            resp.ok, f"HTTP {resp.status_code} ({resp.latency_ms}ms)" if resp.status_code else resp.body[:60],
        ))
    else:
        results.append(HealthCheckResult("فحص API", "API Health Check", True, "No endpoints configured"))
    return results


def run_flutter_tool(flutter_sdk: str, project_dir: str, tool_cmd: str, on_output=None) -> tuple[int, str]:
    runner = SdkRunner(flutter_sdk)
    cmd_map = {
        "doctor": ["doctor"],
        "analyze": ["analyze"],
        "test": ["test"],
        "pub_get": ["pub", "get"],
        "build_apk": ["build", "apk"],
        "build_windows": ["build", "windows"],
        "build_web": ["build", "web"],
    }
    args = cmd_map.get(tool_cmd, ["analyze"])
    cwd = None if tool_cmd == "doctor" else (project_dir or None)
    code, out = runner.flutter(args, cwd=cwd, on_output=on_output)
    save_console_log(tool_cmd, out)
    return code, out


def save_console_log(tag: str, content: str) -> str:
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    p = os.path.join(paths.sub("logs"), f"test_{tag}_{stamp}.log")
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)
    return p
