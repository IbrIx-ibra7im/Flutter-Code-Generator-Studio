"""Template Engine: 13 ready-to-customize project templates + Responsive Design breakpoints."""
from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from .studio_state import default_studio_data, new_id
from .widget_library import make_node

RESPONSIVE_BREAKPOINTS = [
    ("Desktop", "> 1024 px", "قائمة جانبية", "Sidebar Navigation"),
    ("Tablet", "600 – 1024 px", "عمودان", "Two Columns"),
    ("Mobile", "< 600 px", "عمود واحد", "Single Column"),
]


@dataclass(frozen=True)
class ProjectTemplate:
    id: str
    name: str
    ar: str
    description_ar: str
    description_en: str
    screens: list[str]
    table_name: str
    fields: list[tuple[str, str]]
    provider: str = "Supabase"


PROJECT_TEMPLATES: list[ProjectTemplate] = [
    ProjectTemplate("student_management", "Student Management", "إدارة الطلاب",
                    "تسجيل دخول، لوحة تحكم، شؤون الطلاب والحضور", "Login, dashboard, students & classes",
                    ["Splash", "Login", "Home", "Dashboard", "Profile", "Settings"],
                    "students", [("id", "Integer"), ("full_name", "String"), ("class_id", "Integer"), ("photo", "Image URL")]),
    ProjectTemplate("ecommerce", "E-commerce", "متجر إلكتروني",
                    "منتجات، سلة تسوق، طلبات وحساب المستخدم", "Products catalog, cart, orders & profile",
                    ["Splash", "Home", "Search", "Details", "Profile", "Settings"],
                    "products", [("id", "Integer"), ("title", "String"), ("price", "Double"), ("image_url", "Image URL")]),
    ProjectTemplate("admin_dashboard", "Admin Dashboard", "لوحة تحكم إدارية",
                    "تقارير وإحصائيات وإدارة المستخدمين", "Analytics charts, tables & user management",
                    ["Login", "Dashboard", "Home", "Search", "Notifications", "Settings"],
                    "analytics", [("id", "Integer"), ("metric", "String"), ("value", "Double"), ("recorded_at", "DateTime")]),
    ProjectTemplate("login_register", "Login & Register", "تسجيل الدخول والتسجيل",
                    "شاشات المصادقة الكاملة واستعادة كلمة المرور", "Full authentication flow with profile",
                    ["Splash", "Login", "Register", "Home", "Profile"],
                    "users", [("id", "Integer"), ("email", "String"), ("full_name", "String"), ("created_at", "DateTime")]),
    ProjectTemplate("chat_app", "Chat Application", "تطبيق محادثة",
                    "قائمة محادثات، رسائل فورية، وإشعارات", "Real-time chat list, messages & notifications",
                    ["Login", "Home", "Search", "Details", "Notifications", "Profile"],
                    "messages", [("id", "Integer"), ("sender_id", "Integer"), ("body", "String"), ("sent_at", "DateTime")]),
    ProjectTemplate("hospital_management", "Hospital Management", "إدارة المستشفيات",
                    "مرضى، أطباء، مواعيد وسجلات طبية", "Patients, doctors, appointments & records",
                    ["Login", "Dashboard", "Home", "Search", "Details", "Profile"],
                    "patients", [("id", "Integer"), ("name", "String"), ("diagnosis", "String"), ("visit_date", "DateTime")]),
    ProjectTemplate("inventory_management", "Inventory Management", "إدارة المخزون",
                    "أصناف، كميات، تنبيهات نفاد المخزون", "Items, stock levels & low-stock alerts",
                    ["Login", "Dashboard", "Home", "Search", "Notifications", "Settings"],
                    "inventory_items", [("id", "Integer"), ("sku", "String"), ("quantity", "Integer"), ("unit_price", "Double")]),
    ProjectTemplate("employee_management", "Employee Management", "إدارة الموظفين",
                    "ملفات الموظفين، الأقسام والرواتب", "Staff directory, departments & payroll",
                    ["Login", "Dashboard", "Home", "Search", "Profile", "Settings"],
                    "employees", [("id", "Integer"), ("full_name", "String"), ("department", "String"), ("salary", "Double")]),
    ProjectTemplate("attendance_system", "Attendance System", "نظام الحضور والانصراف",
                    "تسجيل الحضور اليومي وتقارير الغياب", "Daily check-in/out & attendance reports",
                    ["Login", "Home", "Dashboard", "Notifications", "Profile"],
                    "attendance", [("id", "Integer"), ("person_id", "Integer"), ("status", "String"), ("date", "DateTime")]),
    ProjectTemplate("finance_dashboard", "Finance Dashboard", "لوحة الإدارة المالية",
                    "مصروفات، إيرادات، فواتير ورسوم بيانية", "Income, expenses, invoices & charts",
                    ["Login", "Dashboard", "Home", "Details", "Settings"],
                    "transactions", [("id", "Integer"), ("title", "String"), ("amount", "Double"), ("paid_at", "DateTime")]),
    ProjectTemplate("task_manager", "Task Manager", "إدارة المهام",
                    "مهام يومية، أولويات، إشعارات وتقدم الإنجاز", "Tasks, priorities, reminders & progress",
                    ["Home", "Dashboard", "Search", "Notifications", "Profile"],
                    "tasks", [("id", "Integer"), ("title", "String"), ("completed", "Boolean"), ("due_date", "DateTime")]),
    ProjectTemplate("news_app", "News Application", "تطبيق أخبار",
                    "أخبار عاجلة، تصنيفات، بحث وتفاصيل الخبر", "Breaking news, categories, search & article",
                    ["Home", "Search", "Details", "Notifications", "Settings"],
                    "articles", [("id", "Integer"), ("headline", "String"), ("category", "String"), ("published_at", "DateTime")]),
    ProjectTemplate("restaurant_app", "Restaurant Application", "تطبيق مطعم",
                    "قائمة الطعام، الطلبات، الحجز والتقييمات", "Menu items, orders, table booking & reviews",
                    ["Splash", "Home", "Search", "Details", "Profile", "Settings"],
                    "menu_items", [("id", "Integer"), ("name", "String"), ("price", "Double"), ("image", "Image URL")]),
]


def build_project_from_template(template_id: str) -> dict[str, Any]:
    tpl = next((t for t in PROJECT_TEMPLATES if t.id == template_id), PROJECT_TEMPLATES[0])
    data = copy.deepcopy(default_studio_data())
    data["project_name"] = tpl.id
    data["package_name"] = f"com.smartcodesql.{tpl.id}"
    screens = []
    for idx, sname in enumerate(tpl.screens):
        cls = f"{sname}Screen"
        widgets = [make_node("AppBar", f"appbar_{sname.lower()}")]
        widgets[0]["props"]["text"] = sname
        if sname == "Login":
            widgets.extend([make_node("Email Field", "email"), make_node("Password Field", "password"), make_node("ElevatedButton", "btn_login")])
        elif sname == "Dashboard":
            widgets.extend([make_node("Charts", "chart_main"), make_node("DataTable", f"{tpl.table_name}_table")])
        elif sname == "Search":
            widgets.extend([make_node("Search Field", "search_box"), make_node("ListView", "search_results")])
        else:
            widgets.extend([make_node("Card", f"{sname.lower()}_card"), make_node("ElevatedButton", f"btn_{sname.lower()}")])
        screens.append({
            "id": new_id("scr"),
            "name": cls,
            "route": f"/{sname.lower()}",
            "title": sname,
            "is_home": sname == "Home" or (idx == 0 and "Home" not in tpl.screens),
            "template": sname,
            "use_bottom_nav": sname in ("Home", "Dashboard", "Search", "Notifications", "Profile"),
            "background_color": "#FFFFFF",
            "widgets": widgets,
        })
    data["screens"] = screens
    data["database"]["provider"] = tpl.provider
    data["database"]["active_table"] = tpl.table_name
    data["database"]["tables"] = [{
        "name": tpl.table_name,
        "fields": [
            {"name": fname, "type": ftype, "pk": fname == "id", "fk": "", "nullable": fname != "id"}
            for fname, ftype in tpl.fields
        ],
        "rows": [],
    }]
    return data
