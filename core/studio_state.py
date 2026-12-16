"""Unified workspace state for the Visual Flutter App Builder (v2.0).

Stores screens, widget trees, actions, bottom navigation, database tables,
Firebase/Supabase settings, API endpoints, responsive breakpoints, and undo/redo history.
"""
from __future__ import annotations

import copy
import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

from . import paths


def new_id(prefix: str = "w") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


@dataclass
class ActionStep:
    id: str = field(default_factory=lambda: new_id("act"))
    action_type: str = "navigate"
    label: str = ""
    target: str = ""
    nav_style: str = "push"  # push | pushReplacement | go | pop
    pass_data: str = ""
    confirm_before: bool = False
    disable_while_running: bool = False
    branch: str = "always"  # always | on_success | on_error
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class WidgetNode:
    id: str = field(default_factory=lambda: new_id("w"))
    widget_type: str = "ElevatedButton"
    name: str = ""
    category: str = "buttons"
    props: dict[str, Any] = field(default_factory=dict)
    events: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    children: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class ScreenModel:
    id: str = field(default_factory=lambda: new_id("scr"))
    name: str = "HomeScreen"
    route: str = "/home"
    title: str = "Home"
    is_home: bool = False
    template: str = "blank"
    widgets: list[dict[str, Any]] = field(default_factory=list)
    use_bottom_nav: bool = True
    background_color: str = "#FFFFFF"


def default_login_widgets() -> list[dict[str, Any]]:
    return [
        {
            "id": "w_appbar_login",
            "widget_type": "AppBar",
            "name": "appbar_login",
            "category": "navigation",
            "props": {"text": "تسجيل الدخول", "bg_color": "#2563EB", "text_color": "#FFFFFF", "visible": True},
            "events": {},
            "children": [],
        },
        {
            "id": "w_avatar_login",
            "widget_type": "Avatar",
            "name": "logo_avatar",
            "category": "display",
            "props": {"text": "F", "bg_color": "#DBEAFE", "text_color": "#2563EB", "radius": 34, "visible": True},
            "events": {},
            "children": [],
        },
        {
            "id": "w_email",
            "widget_type": "Email Field",
            "name": "email",
            "category": "input",
            "props": {
                "text": "البريد الإلكتروني",
                "hint": "user@example.com",
                "radius": 10,
                "padding": "12 / 16",
                "visible": True,
                "enabled": True,
            },
            "events": {},
            "children": [],
        },
        {
            "id": "w_password",
            "widget_type": "Password Field",
            "name": "password",
            "category": "input",
            "props": {
                "text": "كلمة المرور",
                "hint": "••••••••",
                "radius": 10,
                "padding": "12 / 16",
                "visible": True,
                "enabled": True,
            },
            "events": {},
            "children": [],
        },
        {
            "id": "w_btn_login",
            "widget_type": "ElevatedButton",
            "name": "btn_login",
            "category": "buttons",
            "props": {
                "text": "دخول",
                "button_type": "Elevated",
                "bg_color": "#2563EB",
                "text_color": "#FFFFFF",
                "font_size": 14,
                "radius": 10,
                "shadow": 4,
                "padding": "12 / 24",
                "alignment": "Center",
                "animation": "Fade",
                "visible": True,
                "enabled": True,
            },
            "events": {
                "OnPressed": [
                    {
                        "id": "act_1",
                        "action_type": "validate",
                        "label": "التحقق من الحقول",
                        "target": "email, password",
                        "branch": "always",
                        "params": {"fields": ["email", "password"]},
                    },
                    {
                        "id": "act_2",
                        "action_type": "sign_in",
                        "label": "تسجيل الدخول",
                        "target": "Supabase Auth",
                        "branch": "always",
                        "params": {"method": "signInWithPassword"},
                    },
                    {
                        "id": "act_3",
                        "action_type": "navigate",
                        "label": "نجاح: انتقال",
                        "target": "HomeScreen",
                        "nav_style": "pushReplacement",
                        "pass_data": "auth.user.id <- user_id",
                        "branch": "on_success",
                        "params": {},
                    },
                    {
                        "id": "act_4",
                        "action_type": "open_dialog",
                        "label": "فشل: Dialog",
                        "target": "خطأ في تسجيل الدخول",
                        "branch": "on_error",
                        "params": {"message": "error message + retry"},
                    },
                ]
            },
            "children": [],
        },
        {
            "id": "w_btn_forgot",
            "widget_type": "TextButton",
            "name": "btn_forgot",
            "category": "buttons",
            "props": {
                "text": "نسيت كلمة المرور؟",
                "text_color": "#2563EB",
                "font_size": 13,
                "alignment": "Center",
                "visible": True,
                "enabled": True,
            },
            "events": {
                "OnPressed": [
                    {
                        "id": "act_forgot",
                        "action_type": "navigate",
                        "label": "نسيت كلمة المرور",
                        "target": "RegisterScreen",
                        "nav_style": "push",
                        "branch": "always",
                        "params": {},
                    }
                ]
            },
            "children": [],
        },
    ]


def default_studio_data() -> dict[str, Any]:
    return {
        "project_name": "student_app",
        "package_name": "com.smartcodesql.student_app",
        "project_path": "",
        "state_management": "provider",
        "platforms": ["android", "windows", "web"],
        "responsive": {
            "enabled": True,
            "desktop_min": 1024,
            "tablet_min": 600,
        },
        "screens": [
            {
                "id": "scr_splash",
                "name": "SplashScreen",
                "route": "/splash",
                "title": "Splash",
                "is_home": False,
                "template": "Splash",
                "use_bottom_nav": False,
                "background_color": "#2563EB",
                "widgets": [
                    {
                        "id": "w_splash_icon",
                        "widget_type": "Icon",
                        "name": "splash_logo",
                        "category": "display",
                        "props": {"text": "flutter_dash", "text_color": "#FFFFFF", "font_size": 56, "alignment": "Center", "visible": True},
                        "events": {},
                        "children": [],
                    },
                    {
                        "id": "w_splash_title",
                        "widget_type": "Text",
                        "name": "splash_title",
                        "category": "display",
                        "props": {"text": "Student Studio", "text_color": "#FFFFFF", "font_size": 24, "alignment": "Center", "visible": True},
                        "events": {},
                        "children": [],
                    },
                    {
                        "id": "w_splash_next",
                        "widget_type": "ElevatedButton",
                        "name": "btn_start",
                        "category": "buttons",
                        "props": {"text": "ابدأ الآن", "bg_color": "#FFFFFF", "text_color": "#2563EB", "radius": 10, "visible": True, "enabled": True},
                        "events": {
                            "OnPressed": [
                                {"id": "act_sp1", "action_type": "navigate", "label": "الانتقال لتسجيل الدخول", "target": "LoginScreen", "nav_style": "pushReplacement", "branch": "always", "params": {}}
                            ]
                        },
                        "children": [],
                    },
                ],
            },
            {
                "id": "scr_login",
                "name": "LoginScreen",
                "route": "/login",
                "title": "تسجيل الدخول",
                "is_home": False,
                "template": "Login",
                "use_bottom_nav": False,
                "background_color": "#FFFFFF",
                "widgets": default_login_widgets(),
            },
            {
                "id": "scr_register",
                "name": "RegisterScreen",
                "route": "/register",
                "title": "إنشاء حساب",
                "is_home": False,
                "template": "Register",
                "use_bottom_nav": False,
                "background_color": "#FFFFFF",
                "widgets": [
                    {"id": "w_reg_appbar", "widget_type": "AppBar", "name": "appbar_reg", "category": "navigation", "props": {"text": "حساب جديد", "bg_color": "#2563EB", "text_color": "#FFFFFF", "visible": True}, "events": {}, "children": []},
                    {"id": "w_reg_name", "widget_type": "TextField", "name": "full_name", "category": "input", "props": {"text": "الاسم الكامل", "visible": True, "enabled": True}, "events": {}, "children": []},
                    {"id": "w_reg_email", "widget_type": "Email Field", "name": "email", "category": "input", "props": {"text": "البريد الإلكتروني", "visible": True, "enabled": True}, "events": {}, "children": []},
                    {"id": "w_reg_pass", "widget_type": "Password Field", "name": "password", "category": "input", "props": {"text": "كلمة المرور", "visible": True, "enabled": True}, "events": {}, "children": []},
                    {"id": "w_reg_btn", "widget_type": "ElevatedButton", "name": "btn_register", "category": "buttons", "props": {"text": "تسجيل", "bg_color": "#10B981", "text_color": "#FFFFFF", "radius": 10, "visible": True, "enabled": True}, "events": {"OnPressed": [{"id": "act_r1", "action_type": "navigate", "label": "الانتقال للرئيسية", "target": "HomeScreen", "nav_style": "pushReplacement", "branch": "always", "params": {}}]}, "children": []},
                ],
            },
            {
                "id": "scr_home",
                "name": "HomeScreen",
                "route": "/home",
                "title": "الرئيسية",
                "is_home": True,
                "template": "Home",
                "use_bottom_nav": True,
                "background_color": "#F8FAFC",
                "widgets": [
                    {"id": "w_home_appbar", "widget_type": "AppBar", "name": "appbar_home", "category": "navigation", "props": {"text": "الرئيسية", "bg_color": "#2563EB", "text_color": "#FFFFFF", "visible": True}, "events": {}, "children": []},
                    {"id": "w_home_card", "widget_type": "Card", "name": "welcome_card", "category": "display", "props": {"text": "مرحباً بك في التطبيق", "bg_color": "#FFFFFF", "radius": 12, "visible": True}, "events": {}, "children": []},
                    {"id": "w_home_dash_btn", "widget_type": "ElevatedButton", "name": "btn_dash", "category": "buttons", "props": {"text": "لوحة التحكم", "bg_color": "#2563EB", "text_color": "#FFFFFF", "radius": 10, "visible": True, "enabled": True}, "events": {"OnPressed": [{"id": "act_h1", "action_type": "navigate", "label": "فتح اللوحة", "target": "DashboardScreen", "nav_style": "push", "branch": "always", "params": {}}]}, "children": []},
                    {"id": "w_home_notif_btn", "widget_type": "OutlinedButton", "name": "btn_notif", "category": "buttons", "props": {"text": "الإشعارات", "text_color": "#2563EB", "radius": 10, "visible": True, "enabled": True}, "events": {"OnPressed": [{"id": "act_h2", "action_type": "navigate", "label": "فتح الإشعارات", "target": "NotificationsScreen", "nav_style": "push", "branch": "always", "params": {}}]}, "children": []},
                    {"id": "w_home_prof_btn", "widget_type": "TextButton", "name": "btn_profile", "category": "buttons", "props": {"text": "الحساب الشخصي", "text_color": "#2563EB", "visible": True, "enabled": True}, "events": {"OnPressed": [{"id": "act_h3", "action_type": "navigate", "label": "فتح الحساب", "target": "ProfileScreen", "nav_style": "push", "branch": "always", "params": {}}]}, "children": []},
                ],
            },
            {
                "id": "scr_dashboard",
                "name": "DashboardScreen",
                "route": "/dashboard",
                "title": "لوحة التحكم",
                "is_home": False,
                "template": "Dashboard",
                "use_bottom_nav": True,
                "background_color": "#F8FAFC",
                "widgets": [
                    {"id": "w_dash_appbar", "widget_type": "AppBar", "name": "appbar_dash", "category": "navigation", "props": {"text": "لوحة التحكم", "bg_color": "#2563EB", "text_color": "#FFFFFF", "visible": True}, "events": {}, "children": []},
                    {"id": "w_dash_chart", "widget_type": "Charts", "name": "stats_chart", "category": "display", "props": {"text": "إحصائيات الطلاب", "bg_color": "#EFF6FF", "radius": 12, "visible": True}, "events": {}, "children": []},
                    {"id": "w_dash_det", "widget_type": "ElevatedButton", "name": "btn_details", "category": "buttons", "props": {"text": "التفاصيل", "bg_color": "#2563EB", "text_color": "#FFFFFF", "radius": 10, "visible": True, "enabled": True}, "events": {"OnPressed": [{"id": "act_d1", "action_type": "navigate", "label": "التفاصيل", "target": "DetailsScreen", "nav_style": "push", "branch": "always", "params": {}}]}, "children": []},
                ],
            },
            {
                "id": "scr_profile",
                "name": "ProfileScreen",
                "route": "/profile",
                "title": "الحساب",
                "is_home": False,
                "template": "Profile",
                "use_bottom_nav": True,
                "background_color": "#FFFFFF",
                "widgets": [
                    {"id": "w_prof_appbar", "widget_type": "AppBar", "name": "appbar_prof", "category": "navigation", "props": {"text": "الحساب", "bg_color": "#2563EB", "text_color": "#FFFFFF", "visible": True}, "events": {}, "children": []},
                    {"id": "w_prof_avatar", "widget_type": "Avatar", "name": "user_avatar", "category": "display", "props": {"text": "A", "bg_color": "#DBEAFE", "text_color": "#2563EB", "visible": True}, "events": {}, "children": []},
                    {"id": "w_prof_set", "widget_type": "ElevatedButton", "name": "btn_settings", "category": "buttons", "props": {"text": "الإعدادات", "bg_color": "#2563EB", "text_color": "#FFFFFF", "radius": 10, "visible": True, "enabled": True}, "events": {"OnPressed": [{"id": "act_p1", "action_type": "navigate", "label": "الإعدادات", "target": "SettingsScreen", "nav_style": "push", "branch": "always", "params": {}}]}, "children": []},
                ],
            },
            {
                "id": "scr_settings",
                "name": "SettingsScreen",
                "route": "/settings",
                "title": "الإعدادات",
                "is_home": False,
                "template": "Settings",
                "use_bottom_nav": False,
                "background_color": "#FFFFFF",
                "widgets": [
                    {"id": "w_set_appbar", "widget_type": "AppBar", "name": "appbar_set", "category": "navigation", "props": {"text": "الإعدادات", "bg_color": "#2563EB", "text_color": "#FFFFFF", "visible": True}, "events": {}, "children": []},
                    {"id": "w_set_sw", "widget_type": "Switch", "name": "dark_mode_switch", "category": "input", "props": {"text": "الوضع الداكن", "visible": True, "enabled": True}, "events": {}, "children": []},
                ],
            },
            {
                "id": "scr_details",
                "name": "DetailsScreen",
                "route": "/details",
                "title": "التفاصيل",
                "is_home": False,
                "template": "Details",
                "use_bottom_nav": False,
                "background_color": "#FFFFFF",
                "widgets": [
                    {"id": "w_det_appbar", "widget_type": "AppBar", "name": "appbar_det", "category": "navigation", "props": {"text": "التفاصيل", "bg_color": "#2563EB", "text_color": "#FFFFFF", "visible": True}, "events": {}, "children": []},
                    {"id": "w_det_card", "widget_type": "Card", "name": "detail_card", "category": "display", "props": {"text": "تفاصيل العنصر", "visible": True}, "events": {}, "children": []},
                ],
            },
            {
                "id": "scr_search",
                "name": "SearchScreen",
                "route": "/search",
                "title": "البحث",
                "is_home": False,
                "template": "Search",
                "use_bottom_nav": True,
                "background_color": "#FFFFFF",
                "widgets": [
                    {"id": "w_src_appbar", "widget_type": "AppBar", "name": "appbar_src", "category": "navigation", "props": {"text": "البحث", "bg_color": "#2563EB", "text_color": "#FFFFFF", "visible": True}, "events": {}, "children": []},
                    {"id": "w_src_field", "widget_type": "Search Field", "name": "search_box", "category": "input", "props": {"text": "ابحث هنا...", "visible": True, "enabled": True}, "events": {}, "children": []},
                    {"id": "w_src_list", "widget_type": "ListView", "name": "results_list", "category": "display", "props": {"text": "نتائج البحث", "visible": True}, "events": {}, "children": []},
                ],
            },
            {
                "id": "scr_notifications",
                "name": "NotificationsScreen",
                "route": "/notifications",
                "title": "الإشعارات",
                "is_home": False,
                "template": "Notifications",
                "use_bottom_nav": True,
                "background_color": "#FFFFFF",
                "widgets": [
                    {"id": "w_not_appbar", "widget_type": "AppBar", "name": "appbar_not", "category": "navigation", "props": {"text": "الإشعارات", "bg_color": "#2563EB", "text_color": "#FFFFFF", "visible": True}, "events": {}, "children": []},
                    {"id": "w_not_list", "widget_type": "ListView", "name": "notifications_list", "category": "display", "props": {"text": "قائمة الإشعارات", "visible": True}, "events": {}, "children": []},
                ],
            },
        ],
        "bottom_nav": {
            "enabled": True,
            "style": "NavigationBar M3",
            "animation": "Slide",
            "height": 68,
            "radius": 16,
            "show_labels": True,
            "selected_index": 0,
            "items": [
                {"label": "الرئيسية", "icon": "home", "color": "#2563EB", "screen": "HomeScreen"},
                {"label": "البحث", "icon": "search", "color": "#7C3AED", "screen": "SearchScreen"},
                {"label": "الإشعارات", "icon": "notifications", "color": "#D97706", "screen": "NotificationsScreen"},
                {"label": "الحساب", "icon": "person", "color": "#059669", "screen": "ProfileScreen"},
            ],
        },
        "database": {
            "provider": "Supabase",
            "url": "https://xxxx.supabase.co",
            "anon_key": "",
            "active_table": "students",
            "tables": [
                {
                    "name": "students",
                    "fields": [
                        {"name": "id", "type": "Integer", "pk": True, "fk": "", "nullable": False},
                        {"name": "full_name", "type": "String", "pk": False, "fk": "", "nullable": False},
                        {"name": "birth_date", "type": "DateTime", "pk": False, "fk": "", "nullable": True},
                        {"name": "class_id", "type": "Integer", "pk": False, "fk": "classes.id", "nullable": False},
                        {"name": "photo", "type": "Image URL", "pk": False, "fk": "", "nullable": True},
                        {"name": "meta", "type": "JSON", "pk": False, "fk": "", "nullable": True},
                    ],
                    "rows": [
                        {"id": 1, "full_name": "Ahmed Ali", "birth_date": "2004-05-12", "class_id": 3, "photo": "", "meta": "{}"},
                        {"id": 2, "full_name": "Sara Omar", "birth_date": "2005-01-20", "class_id": 2, "photo": "", "meta": "{}"},
                    ],
                },
                {
                    "name": "classes",
                    "fields": [
                        {"name": "id", "type": "Integer", "pk": True, "fk": "", "nullable": False},
                        {"name": "title", "type": "String", "pk": False, "fk": "", "nullable": False},
                    ],
                    "rows": [
                        {"id": 2, "title": "Class B"},
                        {"id": 3, "title": "Class A"},
                    ],
                },
            ],
            "relations": [{"from_table": "students", "to_table": "classes", "type": "N:1", "fk": "class_id"}],
        },
        "firebase": {
            "package_name": "com.smartcodesql.student_app",
            "services": {
                "auth": True,
                "firestore": True,
                "realtime_db": False,
                "storage": True,
                "messaging": True,
                "analytics": False,
                "crashlytics": False,
            },
        },
        "supabase": {
            "url": "https://xxxx.supabase.co",
            "anon_key": "",
            "table": "students",
            "features": {
                "sign_up": True,
                "sign_in": True,
                "sign_out": True,
                "reset_password": True,
                "crud": True,
                "realtime": False,
                "storage": True,
                "user_management": True,
                "generate_crud": True,
            },
        },
        "apis": {
            "client": "Dio",
            "active_index": 0,
            "requests": [
                {
                    "name": "Get Students",
                    "method": "GET",
                    "url": "https://api.example.com/v1/students?page=1",
                    "headers": [
                        {"key": "Content-Type", "value": "application/json", "enabled": True},
                        {"key": "Accept", "value": "application/json", "enabled": True},
                        {"key": "X-Client", "value": "flutter-app", "enabled": False},
                    ],
                    "query": [],
                    "body": "",
                    "auth_type": "Bearer",
                    "auth_token": "",
                    "bound_widget": "btn_login <- Login",
                    "last_response": json.dumps(
                        {
                            "status": "ok",
                            "data": [
                                {"id": 1, "full_name": "Ahmed Ali"},
                                {"id": 2, "full_name": "Sara Omar"},
                            ],
                            "total": 2,
                        },
                        indent=2,
                        ensure_ascii=False,
                    ),
                },
                {"name": "Login", "method": "POST", "url": "https://api.example.com/v1/auth/login", "headers": [{"key": "Content-Type", "value": "application/json", "enabled": True}], "query": [], "body": '{"email":"","password":""}', "auth_type": "None", "auth_token": "", "bound_widget": "", "last_response": '{"token":"jwt_sample","user":{"id":1,"name":"Ahmed"}}'},
                {"name": "Update Student", "method": "PUT", "url": "https://api.example.com/v1/students/1", "headers": [], "query": [], "body": '{"full_name":"Ahmed"}', "auth_type": "Bearer", "auth_token": "", "bound_widget": "", "last_response": '{"updated":true}'},
                {"name": "Delete Student", "method": "DELETE", "url": "https://api.example.com/v1/students/1", "headers": [], "query": [], "body": "", "auth_type": "Bearer", "auth_token": "", "bound_widget": "", "last_response": '{"deleted":true}'},
                {"name": "Patch Profile", "method": "PATCH", "url": "https://api.example.com/v1/profile", "headers": [], "query": [], "body": '{"bio":"Student"}', "auth_type": "Bearer", "auth_token": "", "bound_widget": "", "last_response": '{"ok":true}'},
            ],
        },
    }


class StudioState:
    """Mutable workspace state with undo/redo and JSON persistence."""

    MAX_UNDO = 30

    def __init__(self, data: dict[str, Any] | None = None):
        self.data: dict[str, Any] = copy.deepcopy(data) if data else default_studio_data()
        self.undo_stack: list[dict[str, Any]] = []
        self.redo_stack: list[dict[str, Any]] = []
        self.active_screen_id: str = self.screens[0]["id"] if self.screens else ""
        self.selected_widget_id: str = ""

    @staticmethod
    def _file() -> str:
        return os.path.join(paths.sub("workspace"), "studio_state.json")

    @classmethod
    def load(cls) -> "StudioState":
        p = cls._file()
        if os.path.isfile(p):
            try:
                with open(p, encoding="utf-8") as f:
                    raw = json.load(f)
                if isinstance(raw, dict) and raw.get("screens"):
                    return cls(raw)
            except (OSError, ValueError):
                pass
        return cls()

    def save(self) -> str:
        p = self._file()
        with open(p, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)
        return p

    def snapshot(self) -> None:
        self.undo_stack.append(copy.deepcopy(self.data))
        if len(self.undo_stack) > self.MAX_UNDO:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def can_undo(self) -> bool:
        return bool(self.undo_stack)

    def can_redo(self) -> bool:
        return bool(self.redo_stack)

    def undo(self) -> bool:
        if not self.undo_stack:
            return False
        self.redo_stack.append(copy.deepcopy(self.data))
        self.data = self.undo_stack.pop()
        self._ensure_valid_selection()
        return True

    def redo(self) -> bool:
        if not self.redo_stack:
            return False
        self.undo_stack.append(copy.deepcopy(self.data))
        self.data = self.redo_stack.pop()
        self._ensure_valid_selection()
        return True

    def _ensure_valid_selection(self) -> None:
        ids = [s["id"] for s in self.screens]
        if self.active_screen_id not in ids:
            self.active_screen_id = ids[0] if ids else ""
        scr = self.active_screen()
        if scr:
            wids = [w["id"] for w in scr.get("widgets", [])]
            if self.selected_widget_id not in wids:
                self.selected_widget_id = wids[0] if wids else ""

    @property
    def screens(self) -> list[dict[str, Any]]:
        return self.data.setdefault("screens", [])

    def active_screen(self) -> dict[str, Any] | None:
        for s in self.screens:
            if s["id"] == self.active_screen_id:
                return s
        return self.screens[0] if self.screens else None

    def screen_by_name(self, name: str) -> dict[str, Any] | None:
        for s in self.screens:
            if s["name"] == name:
                return s
        return None

    def find_widget(self, screen: dict[str, Any] | None, widget_id: str) -> dict[str, Any] | None:
        if not screen:
            return None
        for w in screen.get("widgets", []):
            if w["id"] == widget_id:
                return w
        return None
