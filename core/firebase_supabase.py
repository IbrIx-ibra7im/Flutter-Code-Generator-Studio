"""Firebase & Supabase Managers: config validation, security checks, and Dart service generation."""
from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass
from typing import Any


@dataclass
class PreflightItem:
    status: str  # ok | warning | error
    name: str
    detail: str


FIREBASE_SERVICES = [
    ("auth", "Firebase Authentication", "firebase_auth"),
    ("firestore", "Cloud Firestore", "cloud_firestore"),
    ("realtime_db", "Realtime Database", "firebase_database"),
    ("storage", "Firebase Storage", "firebase_storage"),
    ("messaging", "Cloud Messaging (FCM)", "firebase_messaging"),
    ("analytics", "Analytics", "firebase_analytics"),
    ("crashlytics", "Crashlytics", "firebase_crashlytics"),
]

SUPABASE_FEATURES = [
    ("sign_up", "تسجيل المستخدمين", "User Sign Up"),
    ("sign_in", "تسجيل الدخول", "User Sign In"),
    ("sign_out", "تسجيل الخروج", "Sign Out"),
    ("reset_password", "استعادة كلمة المرور", "Password Reset"),
    ("crud", "جلب / إضافة / تعديل / حذف", "Fetch / Insert / Update / Delete"),
    ("realtime", "Realtime", "Realtime Subscriptions"),
    ("storage", "Storage ورفع الملفات", "Storage & File Upload"),
    ("user_management", "إدارة المستخدمين", "User Management"),
    ("generate_crud", "توليد أكواد CRUD", "Generate CRUD Code"),
]


def is_service_role_key(key: str) -> bool:
    """Detects Supabase service_role or secret keys that must NEVER be embedded in Flutter."""
    k = (key or "").strip()
    if not k:
        return False
    if k.startswith("sb_secret_"):
        return True
    parts = k.split(".")
    if len(parts) == 3:
        try:
            payload = parts[1] + "=" * (-len(parts[1]) % 4)
            data = json.loads(base64.urlsafe_b64decode(payload).decode("utf-8", errors="ignore"))
            if isinstance(data, dict) and data.get("role") == "service_role":
                return True
        except Exception:
            pass
    return "service_role" in k.lower()


def check_firebase_config(project_path: str, expected_package: str = "") -> list[PreflightItem]:
    """Pre-generation validation for Firebase Android/iOS/Dart files."""
    items: list[PreflightItem] = []
    if not project_path or not os.path.isdir(project_path):
        return [
            PreflightItem("error", "google-services.json", "No active Flutter project folder selected"),
            PreflightItem("warning", "firebase_options.dart", "Run `flutterfire configure` or generate starter"),
            PreflightItem("warning", "GoogleService-Info.plist", "Required when targeting iOS"),
        ]

    gs_path = os.path.join(project_path, "android", "app", "google-services.json")
    if os.path.isfile(gs_path):
        items.append(PreflightItem("ok", "google-services.json", gs_path))
        if expected_package:
            try:
                with open(gs_path, encoding="utf-8") as f:
                    data = json.load(f)
                pkgs = [
                    c.get("client_info", {}).get("android_client_info", {}).get("package_name", "")
                    for c in data.get("client", [])
                ]
                if expected_package not in pkgs:
                    items.append(PreflightItem("warning", "Package name mismatch",
                                               f"Expected {expected_package}, found {', '.join(pkgs) or 'none'}"))
            except (OSError, ValueError):
                items.append(PreflightItem("error", "google-services.json", "Invalid JSON"))
    else:
        items.append(PreflightItem("error", "google-services.json", "Missing in android/app/"))

    fo_path = os.path.join(project_path, "lib", "firebase_options.dart")
    items.append(PreflightItem(
        "ok" if os.path.isfile(fo_path) else "warning",
        "firebase_options.dart",
        fo_path if os.path.isfile(fo_path) else "Missing in lib/ (can be generated)",
    ))

    plist_path = os.path.join(project_path, "ios", "Runner", "GoogleService-Info.plist")
    items.append(PreflightItem(
        "ok" if os.path.isfile(plist_path) else "error",
        "GoogleService-Info.plist",
        plist_path if os.path.isfile(plist_path) else "Missing for iOS in ios/Runner/",
    ))
    return items


def firebase_packages(services: dict[str, bool]) -> list[str]:
    pkgs = ["firebase_core"]
    for key, _, pkg in FIREBASE_SERVICES:
        if services.get(key):
            pkgs.append(pkg)
    return pkgs


def generate_firebase_service_dart(cfg: dict[str, Any]) -> str:
    services = cfg.get("services", {})
    imports = ["import 'package:firebase_core/firebase_core.dart';"]
    if services.get("auth"):
        imports.append("import 'package:firebase_auth/firebase_auth.dart';")
    if services.get("firestore"):
        imports.append("import 'package:cloud_firestore/cloud_firestore.dart';")
    if services.get("storage"):
        imports.append("import 'package:firebase_storage/firebase_storage.dart';")
    if services.get("messaging"):
        imports.append("import 'package:firebase_messaging/firebase_messaging.dart';")

    methods = [
        "  static Future<void> initialize() async {\n    await Firebase.initializeApp();\n  }",
    ]
    if services.get("auth"):
        methods.append(
            "  static Future<UserCredential> signIn(String email, String password) =>\n"
            "      FirebaseAuth.instance.signInWithEmailAndPassword(email: email, password: password);\n\n"
            "  static Future<void> signOut() => FirebaseAuth.instance.signOut();"
        )
    if services.get("firestore"):
        methods.append(
            "  static Future<List<Map<String, dynamic>>> fetchCollection(String name) async {\n"
            "    final snap = await FirebaseFirestore.instance.collection(name).get();\n"
            "    return snap.docs.map((d) => {'id': d.id, ...d.data()}).toList();\n"
            "  }"
        )
    if services.get("messaging"):
        methods.append(
            "  static Future<String?> getFcmToken() => FirebaseMessaging.instance.getToken();"
        )

    return "\n".join(imports) + "\n\nclass FirebaseService {\n" + "\n\n".join(methods) + "\n}\n"


def generate_supabase_service_dart(cfg: dict[str, Any]) -> str:
    url = cfg.get("url", "https://xxxx.supabase.co").strip()
    anon_key = cfg.get("anon_key", "").strip()
    if is_service_role_key(anon_key):
        raise ValueError("Refusing to embed a Supabase service_role/secret key in Flutter code!")
    table = cfg.get("table", "students").strip() or "students"
    feat = cfg.get("features", {})

    methods = [
        f"  static const String supabaseUrl = '{url}';",
        f"  static const String supabaseAnonKey = '{anon_key or 'YOUR_PUBLISHABLE_ANON_KEY'}';",
        "  static SupabaseClient get client => Supabase.instance.client;",
        "\n  static Future<void> initialize() async {\n"
        "    await Supabase.initialize(url: supabaseUrl, anonKey: supabaseAnonKey);\n"
        "  }",
    ]
    if feat.get("sign_up"):
        methods.append(
            "  Future<AuthResponse> signUp(String email, String password) =>\n"
            "      client.auth.signUp(email: email, password: password);"
        )
    if feat.get("sign_in"):
        methods.append(
            "  Future<AuthResponse> signIn(String email, String password) =>\n"
            "      client.auth.signInWithPassword(email: email, password: password);"
        )
    if feat.get("sign_out"):
        methods.append("  Future<void> signOut() => client.auth.signOut();")
    if feat.get("reset_password"):
        methods.append(
            "  Future<void> resetPassword(String email) =>\n"
            "      client.auth.resetPasswordForEmail(email);"
        )
    if feat.get("crud", True):
        methods.append(
            f"  Future<List<Map<String, dynamic>>> fetchAll() async {{\n"
            f"    final res = await client.from('{table}').select();\n"
            f"    return List<Map<String, dynamic>>.from(res);\n"
            f"  }}\n\n"
            f"  Future<void> insertRow(Map<String, dynamic> data) =>\n"
            f"      client.from('{table}').insert(data);\n\n"
            f"  Future<void> updateRow(dynamic id, Map<String, dynamic> data) =>\n"
            f"      client.from('{table}').update(data).eq('id', id);\n\n"
            f"  Future<void> deleteRow(dynamic id) =>\n"
            f"      client.from('{table}').delete().eq('id', id);"
        )
    if feat.get("realtime"):
        methods.append(
            f"  Stream<List<Map<String, dynamic>>> watchRows() =>\n"
            f"      client.from('{table}').stream(primaryKey: ['id']);"
        )
    if feat.get("storage"):
        methods.append(
            "  Future<String> uploadFile(String bucket, String path, dynamic file) async {\n"
            "    await client.storage.from(bucket).upload(path, file);\n"
            "    return client.storage.from(bucket).getPublicUrl(path);\n"
            "  }"
        )

    return (
        "// generated: lib/services/supabase_service.dart\n"
        "import 'package:supabase_flutter/supabase_flutter.dart';\n\n"
        "class SupabaseService {\n" + "\n\n".join(methods) + "\n}\n"
    )
