"""Smart AI Assistant: Plan-Preview-Apply workflow with automatic backup & undo."""
from __future__ import annotations

import copy
import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from . import code_generator, screen_manager
from .studio_state import StudioState, new_id
from .widget_library import make_node


@dataclass
class AiPlan:
    prompt: str
    summary_ar: str
    summary_en: str
    screens_to_add: list[str] = field(default_factory=list)
    tables_to_add: list[str] = field(default_factory=list)
    relations: list[str] = field(default_factory=list)
    crud_count: int = 0
    bottom_nav_add: list[str] = field(default_factory=list)
    database_provider: str = ""
    button_color: str = ""
    new_files_count: int = 0
    modified_files_count: int = 0
    diff_preview: str = ""
    proposed_data: dict[str, Any] = field(default_factory=dict)


def _apply_prompt_locally(prompt: str, current_data: dict[str, Any]) -> AiPlan:
    p_low = prompt.lower()
    temp_state = StudioState(current_data)
    proposed = temp_state.data

    screens_added: list[str] = []
    tables_added: list[str] = []
    relations: list[str] = []
    bnav_added: list[str] = []
    db_prov = proposed.get("database", {}).get("provider", "Supabase")
    btn_color = ""

    # Detect database provider mention
    for cand in ("supabase", "firebase", "sqlite", "hive", "drift"):
        if cand in p_low:
            db_prov = "Firebase Firestore" if cand == "firebase" else cand.capitalize()
            if cand == "sqlite":
                db_prov = "SQLite"
            proposed.setdefault("database", {})["provider"] = db_prov

    # Detect screen keywords (Arabic + English)
    screen_hints = [
        (["تسجيل دخول", "دخول", "login"], "Login"),
        (["لوحة تحكم", "dashboard"], "Dashboard"),
        (["حضور", "غياب", "attendance"], "Attendance"),
        (["إعدادات", "settings"], "Settings"),
        (["حساب", "ملف شخصي", "profile"], "Profile"),
        (["إشعارات", "notifications"], "Notifications"),
        (["بحث", "search"], "Search"),
        (["تفاصيل", "details"], "Details"),
        (["تسجيل جديد", "register"], "Register"),
    ]
    existing_names = {s["name"] for s in temp_state.screens}
    for keywords, tpl_name in screen_hints:
        if any(k in p_low or k in prompt for k in keywords):
            target_cls = f"{tpl_name}Screen"
            if target_cls not in existing_names:
                screen_manager.create_screen_from_template(temp_state, tpl_name)
                screens_added.append(target_cls)
                existing_names.add(target_cls)
            if tpl_name == "Attendance" and ("شريط" in prompt or "تنقل" in prompt or "nav" in p_low):
                items = proposed.setdefault("bottom_nav", {}).setdefault("items", [])
                if not any(it.get("screen") == target_cls for it in items):
                    items.append({"label": "الحضور", "icon": "dashboard", "color": "#10B981", "screen": target_cls})
                    bnav_added.append(target_cls)

    # Detect table creation hints
    table_hints = [
        (["طلاب", "student"], "students", [("id", "Integer"), ("full_name", "String"), ("class_id", "Integer")]),
        (["حضور", "غياب", "attendance"], "attendance", [("id", "Integer"), ("student_id", "Integer"), ("status", "String"), ("date", "DateTime")]),
        (["فصل", "فصول", "class"], "classes", [("id", "Integer"), ("title", "String")]),
        (["منتج", "منتجات", "product"], "products", [("id", "Integer"), ("title", "String"), ("price", "Double")]),
        (["مهام", "task"], "tasks", [("id", "Integer"), ("title", "String"), ("done", "Boolean")]),
    ]
    existing_tables = {t["name"] for t in proposed.get("database", {}).get("tables", [])}
    for keywords, tname, fields in table_hints:
        if any(k in p_low or k in prompt for k in keywords) and tname not in existing_tables:
            proposed.setdefault("database", {}).setdefault("tables", []).append({
                "name": tname,
                "fields": [{"name": fn, "type": ft, "pk": fn == "id", "fk": "", "nullable": fn != "id"} for fn, ft in fields],
                "rows": [],
            })
            tables_added.append(tname)
            existing_tables.add(tname)

    if "attendance" in existing_tables and "students" in existing_tables:
        relations.append("attendance -> students")

    # Detect color changes (e.g. "أخضر" / "green" / "أحمر" / "red" / "#hex")
    color_map = [
        (["أخضر", "اخضر", "green"], "#10B981"),
        (["أزرق", "ازرق", "blue"], "#2563EB"),
        (["أحمر", "احمر", "red"], "#DC2626"),
        (["برتقالي", "orange"], "#F59E0B"),
        (["بنفسجي", "purple"], "#7C3AED"),
    ]
    m_hex = re.search(r"#[0-9a-fA-F]{6}", prompt)
    if m_hex:
        btn_color = m_hex.group(0).upper()
    else:
        for kws, hx in color_map:
            if any(k in p_low or k in prompt for k in kws):
                btn_color = hx
                break
    if btn_color:
        for scr in proposed.get("screens", []):
            for w in scr.get("widgets", []):
                if w.get("category") == "buttons":
                    w.setdefault("props", {})["bg_color"] = btn_color

    # Fallback: if prompt didn't match any known entity, add a custom feature widget on active screen
    if not screens_added and not tables_added and not btn_color:
        if proposed.get("screens"):
            w = make_node("Card", "ai_generated_card")
            w["props"]["text"] = prompt[:48]
            proposed["screens"][0]["widgets"].append(w)

    files_after = code_generator.generate_project_files(proposed)
    files_before = code_generator.generate_project_files(current_data)
    new_cnt = sum(1 for k in files_after if k not in files_before)
    mod_cnt = sum(1 for k, v in files_after.items() if k in files_before and files_before[k] != v)

    diff_lines = [
        f"pubspec.yaml (+ {db_prov.lower()} / provider)",
        f"lib/main.dart (+ initialize {db_prov})",
    ]
    for s in screens_added:
        diff_lines.append(f"+ lib/screens/{s.lower()}.dart")
    for t in tables_added:
        diff_lines.append(f"+ lib/models/{t}.dart & repository")
    if btn_color:
        diff_lines.append(f"~ button backgroundColor -> {btn_color}")

    summary_ar = (
        f"جهّزت خطة التعديل ({len(proposed.get('screens', []))} شاشات، "
        f"{len(proposed.get('database', {}).get('tables', []))} جداول). "
        "لم أغيّر أي ملف بعد — راجع المعاينة ثم وافق أو عدّل."
    )
    summary_en = (
        f"Prepared plan ({len(proposed.get('screens', []))} screens, "
        f"{len(proposed.get('database', {}).get('tables', []))} tables). "
        "No files modified yet — review the preview and approve or edit."
    )

    return AiPlan(
        prompt=prompt,
        summary_ar=summary_ar,
        summary_en=summary_en,
        screens_to_add=screens_added,
        tables_to_add=tables_added,
        relations=relations,
        crud_count=len(proposed.get("database", {}).get("tables", [])),
        bottom_nav_add=bnav_added,
        database_provider=db_prov,
        button_color=btn_color,
        new_files_count=new_cnt,
        modified_files_count=mod_cnt,
        diff_preview="\n".join(diff_lines),
        proposed_data=proposed,
    )


def build_plan(prompt: str, state: StudioState, api_key: str = "", model: str = "gpt-4o-mini") -> AiPlan:
    """Creates a previewable AI change plan without mutating `state`."""
    plan = _apply_prompt_locally(prompt, state.data)
    if api_key.strip():
        # Optional live OpenAI-compatible enrichment for summary notes
        try:
            body = json.dumps({
                "model": model or "gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": "You are a Flutter architecture assistant. Give a 2-line implementation summary."},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": 180,
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=body,
                headers={"Authorization": f"Bearer {api_key.strip()}", "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                j = json.loads(resp.read(200_000).decode("utf-8"))
                txt = j["choices"][0]["message"]["content"].strip()
                if txt:
                    plan.summary_ar = txt
                    plan.summary_en = txt
        except Exception:
            pass  # safely fall back to local plan
    return plan


def apply_plan(state: StudioState, plan: AiPlan) -> None:
    """Snapshots undo history before applying the approved plan."""
    state.snapshot()
    state.data = copy.deepcopy(plan.proposed_data)
    state._ensure_valid_selection()
