"""Screen Manager: CRUD, quick templates, connection graph extraction, and route validation."""
from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from .studio_state import StudioState, new_id
from .widget_library import make_node

QUICK_SCREEN_TEMPLATES = [
    "Home", "Register", "Login", "Settings", "Profile",
    "Dashboard", "Notifications", "Search", "Details", "Splash",
]


@dataclass
class ValidationIssue:
    severity: str  # error | warning | ok
    message_ar: str
    message_en: str
    source_screen: str = ""
    target: str = ""


def _screen_name_and_route(base: str) -> tuple[str, str]:
    clean = "".join(ch for ch in base if ch.isalnum()) or "Custom"
    name = clean if clean.endswith("Screen") else f"{clean}Screen"
    slug = clean.replace("Screen", "").lower()
    return name, f"/{slug}"


def create_screen_from_template(state: StudioState, template_name: str, custom_name: str = "") -> dict[str, Any]:
    state.snapshot()
    base = custom_name.strip() or template_name
    name, route = _screen_name_and_route(base)
    existing = {s["name"] for s in state.screens}
    idx = 2
    orig = name
    while name in existing:
        name = f"{orig}{idx}"
        route = f"/{name.replace('Screen', '').lower()}"
        idx += 1

    t = template_name.lower()
    widgets: list[dict[str, Any]] = [
        make_node("AppBar", f"appbar_{t}"),
    ]
    widgets[0]["props"]["text"] = base

    if t == "login":
        widgets.extend([make_node("Email Field", "email"), make_node("Password Field", "password"), make_node("ElevatedButton", "btn_login")])
        widgets[-1]["props"]["text"] = "تسجيل الدخول"
    elif t == "register":
        widgets.extend([make_node("TextField", "full_name"), make_node("Email Field", "email"), make_node("Password Field", "password"), make_node("ElevatedButton", "btn_register")])
        widgets[-1]["props"]["text"] = "إنشاء حساب"
    elif t == "search":
        widgets.extend([make_node("Search Field", "search_input"), make_node("ListView", "results")])
    elif t == "dashboard":
        widgets.extend([make_node("Charts", "analytics_chart"), make_node("GridView", "stats_grid")])
    elif t == "settings":
        widgets.extend([make_node("Switch", "dark_mode"), make_node("Switch", "notifications")])
    elif t == "profile":
        widgets.extend([make_node("Avatar", "user_avatar"), make_node("Text", "user_name"), make_node("ElevatedButton", "btn_edit")])
    else:
        widgets.extend([make_node("Card", "main_card"), make_node("ElevatedButton", "btn_action")])

    scr = {
        "id": new_id("scr"),
        "name": name,
        "route": route,
        "title": base,
        "is_home": len(state.screens) == 0,
        "template": template_name,
        "use_bottom_nav": t in ("home", "dashboard", "profile", "search", "notifications"),
        "background_color": "#FFFFFF",
        "widgets": widgets,
    }
    state.screens.append(scr)
    state.active_screen_id = scr["id"]
    return scr


def duplicate_screen(state: StudioState, screen_id: str) -> dict[str, Any] | None:
    src = next((s for s in state.screens if s["id"] == screen_id), None)
    if not src:
        return None
    state.snapshot()
    clone = copy.deepcopy(src)
    clone["id"] = new_id("scr")
    clone["is_home"] = False
    existing = {s["name"] for s in state.screens}
    base = src["name"].replace("Screen", "")
    i = 2
    while f"{base}{i}Screen" in existing:
        i += 1
    clone["name"] = f"{base}{i}Screen"
    clone["route"] = f"/{base.lower()}{i}"
    for w in clone.get("widgets", []):
        w["id"] = new_id("w")
    state.screens.append(clone)
    return clone


def delete_screen(state: StudioState, screen_id: str) -> bool:
    if len(state.screens) <= 1:
        return False
    state.snapshot()
    before = len(state.screens)
    state.data["screens"] = [s for s in state.screens if s["id"] != screen_id]
    if not any(s.get("is_home") for s in state.screens) and state.screens:
        state.screens[0]["is_home"] = True
    state._ensure_valid_selection()
    return len(state.screens) < before


def set_home_screen(state: StudioState, screen_id: str) -> None:
    state.snapshot()
    for s in state.screens:
        s["is_home"] = s["id"] == screen_id


def extract_navigation_edges(state: StudioState) -> list[tuple[str, str, str, bool]]:
    """Returns list of (from_screen, to_screen, widget_label, is_valid)."""
    known = {s["name"] for s in state.screens}
    edges: list[tuple[str, str, str, bool]] = []
    for scr in state.screens:
        for w in scr.get("widgets", []):
            for ev_steps in w.get("events", {}).values():
                for step in ev_steps:
                    if step.get("action_type") == "navigate" and step.get("target"):
                        tgt = step["target"].strip()
                        edges.append((scr["name"], tgt, w.get("props", {}).get("text") or w.get("name", ""), tgt in known))
    return edges


def validate_navigation(state: StudioState) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    edges = extract_navigation_edges(state)
    for src, tgt, lbl, ok in edges:
        if not ok:
            issues.append(ValidationIssue(
                "error",
                f"زر '{lbl}' في {src} مرتبط بشاشة غير موجودة: {tgt}",
                f"Widget '{lbl}' in {src} links to missing screen: {tgt}",
                src, tgt,
            ))

    seen_routes: dict[str, str] = {}
    for s in state.screens:
        r = s.get("route", "")
        if r in seen_routes:
            issues.append(ValidationIssue(
                "warning",
                f"مسار مكرر {r} بين {seen_routes[r]} و {s['name']}",
                f"Duplicate route {r} between {seen_routes[r]} and {s['name']}",
                s["name"], r,
            ))
        else:
            seen_routes[r] = s["name"]

    home = next((s["name"] for s in state.screens if s.get("is_home")), state.screens[0]["name"] if state.screens else "-")
    valid_count = sum(1 for _, _, _, ok in edges if ok)
    issues.append(ValidationIssue(
        "ok",
        f"{valid_count} مسارات صحيحة · الشاشة الرئيسية: {home}",
        f"{valid_count} valid links · Home screen: {home}",
    ))
    return issues
