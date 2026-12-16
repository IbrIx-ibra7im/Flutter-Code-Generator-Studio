"""Database Manager: 12 providers, Table Designer, 1:N relations, live/mock CRUD, and Dart codegen."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

LOCAL_PROVIDERS = ["SQLite", "Drift", "Hive", "Isar", "SharedPreferences"]
CLOUD_PROVIDERS = ["Supabase", "Firebase Firestore", "Firebase Realtime DB", "REST API", "Custom Backend API"]
SERVER_PROVIDERS = ["PostgreSQL", "MySQL"]
ALL_PROVIDERS = LOCAL_PROVIDERS + CLOUD_PROVIDERS + SERVER_PROVIDERS

FIELD_TYPES = ["Integer", "String", "Boolean", "DateTime", "Double", "Image URL", "JSON"]

_DART_TYPES = {
    "Integer": "int",
    "String": "String",
    "Boolean": "bool",
    "DateTime": "DateTime",
    "Double": "double",
    "Image URL": "String",
    "JSON": "Map<String, dynamic>",
}

_SQL_TYPES = {
    "Integer": "INTEGER",
    "String": "TEXT",
    "Boolean": "BOOLEAN",
    "DateTime": "TIMESTAMPTZ",
    "Double": "DOUBLE PRECISION",
    "Image URL": "TEXT",
    "JSON": "JSONB",
}


def singularize(name: str) -> str:
    n = (name or "item").strip().lower()
    if n.endswith("ies") and len(n) > 3:
        return n[:-3] + "y"
    if n.endswith("ses") and len(n) > 3:
        return n[:-2]
    if n.endswith("s") and len(n) > 2:
        return n[:-1]
    return n


def pascal_case(name: str) -> str:
    return "".join(part.capitalize() for part in singularize(name).replace("-", "_").split("_") if part) or "Item"


def camel_case(name: str) -> str:
    parts = [p for p in name.strip().replace("-", "_").split("_") if p]
    if not parts:
        return "field"
    return parts[0].lower() + "".join(p.capitalize() for p in parts[1:])


def test_connection(provider: str, url: str = "", anon_key: str = "", table: str = "") -> tuple[bool, int, str]:
    """Tests database connection. Returns (ok, latency_ms, message)."""
    if provider in LOCAL_PROVIDERS:
        return True, 2, f"{provider} local storage ready"
    if provider in SERVER_PROVIDERS:
        if not url.strip().startswith("http"):
            return False, 0, f"{provider} must connect via a secure Backend REST API URL (https://...)"
    if not url.strip():
        return False, 0, "Project / Endpoint URL is required"
    target = url.rstrip("/")
    if provider == "Supabase" and table:
        target = f"{target}/rest/v1/{table}?select=*&limit=1"
    headers = {"User-Agent": "FlutterCodeGeneratorStudio"}
    if anon_key:
        headers["apikey"] = anon_key
        headers["Authorization"] = f"Bearer {anon_key}"
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(target, headers=headers, method="GET")
        with urllib.request.urlopen(req, timeout=8) as resp:
            ms = max(1, int((time.perf_counter() - t0) * 1000))
            return True, ms, f"HTTP {resp.status}"
    except urllib.error.HTTPError as e:
        ms = max(1, int((time.perf_counter() - t0) * 1000))
        if e.code in (200, 204, 401, 403):
            return e.code < 400, ms, f"HTTP {e.code} ({e.reason})"
        return False, ms, f"HTTP {e.code}: {e.reason}"
    except (urllib.error.URLError, OSError, ValueError) as e:
        ms = max(1, int((time.perf_counter() - t0) * 1000))
        return False, ms, str(e)


def generate_model_dart(table: dict[str, Any]) -> str:
    tname = table.get("name", "items")
    cls = pascal_case(tname)
    fields = table.get("fields", [])

    props = []
    ctor_params = []
    from_json = []
    to_json = []
    for f in fields:
        raw_name = f.get("name", "id")
        fname = camel_case(raw_name)
        ftype = _DART_TYPES.get(f.get("type", "String"), "String")
        nullable = bool(f.get("nullable", False))
        q = "?" if nullable else ""
        props.append(f"  final {ftype}{q} {fname};")
        ctor_params.append(f"    {'this.' if nullable else 'required this.'}{fname},")
        if ftype == "DateTime":
            if nullable:
                from_json.append(f"      {fname}: json['{raw_name}'] != null ? DateTime.tryParse(json['{raw_name}'].toString()) : null,")
                to_json.append(f"      '{raw_name}': {fname}?.toIso8601String(),")
            else:
                from_json.append(f"      {fname}: DateTime.tryParse((json['{raw_name}'] ?? '').toString()) ?? DateTime.now(),")
                to_json.append(f"      '{raw_name}': {fname}.toIso8601String(),")
        elif ftype == "Map<String, dynamic>":
            from_json.append(f"      {fname}: (json['{raw_name}'] as Map<String, dynamic>?){'' if nullable else ' ?? {}'},")
            to_json.append(f"      '{raw_name}': {fname},")
        elif ftype == "int":
            from_json.append(f"      {fname}: (json['{raw_name}'] as num?){'?.toInt()' if nullable else '?.toInt() ?? 0'},")
            to_json.append(f"      '{raw_name}': {fname},")
        elif ftype == "double":
            from_json.append(f"      {fname}: (json['{raw_name}'] as num?){'?.toDouble()' if nullable else '?.toDouble() ?? 0.0'},")
            to_json.append(f"      '{raw_name}': {fname},")
        elif ftype == "bool":
            from_json.append(f"      {fname}: json['{raw_name}'] as bool?{'' if nullable else ' ?? false'},")
            to_json.append(f"      '{raw_name}': {fname},")
        else:
            fallback_s = "" if nullable else " ?? ''"
            from_json.append(f"      {fname}: json['{raw_name}']?.toString(){fallback_s},")
            to_json.append(f"      '{raw_name}': {fname},")

    props_s = "\n".join(props)
    ctor_s = "\n".join(ctor_params)
    from_s = "\n".join(from_json)
    to_s = "\n".join(to_json)

    return f"""// generated: lib/models/{singularize(tname)}.dart
class {cls} {{
{props_s}

  const {cls}({{
{ctor_s}
  }});

  factory {cls}.fromJson(Map<String, dynamic> json) {{
    return {cls}(
{from_s}
    );
  }}

  Map<String, dynamic> toJson() {{
    return {{
{to_s}
    }};
  }}
}}
"""


def generate_repository_dart(table: dict[str, Any], provider: str = "Supabase") -> str:
    tname = table.get("name", "items")
    singular = singularize(tname)
    cls = pascal_case(tname)

    if provider == "Supabase":
        body = f"""  final SupabaseClient _client = Supabase.instance.client;

  Future<List<{cls}>> getAll() async {{
    final rows = await _client.from('{tname}').select().order('id');
    return (rows as List).map((e) => {cls}.fromJson(Map<String, dynamic>.from(e))).toList();
  }}

  Future<void> create({cls} item) async {{
    await _client.from('{tname}').insert(item.toJson()..remove('id'));
  }}

  Future<void> update(int id, {cls} item) async {{
    await _client.from('{tname}').update(item.toJson()).eq('id', id);
  }}

  Future<void> delete(int id) async {{
    await _client.from('{tname}').delete().eq('id', id);
  }}"""
        imp = "import 'package:supabase_flutter/supabase_flutter.dart';\n"
    elif provider == "Firebase Firestore":
        body = f"""  final CollectionReference<Map<String, dynamic>> _col =
      FirebaseFirestore.instance.collection('{tname}');

  Future<List<{cls}>> getAll() async {{
    final snap = await _col.get();
    return snap.docs.map((d) => {cls}.fromJson(d.data())).toList();
  }}

  Future<void> create({cls} item) async {{
    await _col.add(item.toJson());
  }}

  Future<void> update(String docId, {cls} item) async {{
    await _col.doc(docId).update(item.toJson());
  }}

  Future<void> delete(String docId) async {{
    await _col.doc(docId).delete();
  }}"""
        imp = "import 'package:cloud_firestore/cloud_firestore.dart';\n"
    else:
        body = f"""  final List<{cls}> _items = [];

  Future<List<{cls}>> getAll() async => List.unmodifiable(_items);

  Future<void> create({cls} item) async => _items.add(item);

  Future<void> update(int index, {cls} item) async {{
    if (index >= 0 && index < _items.length) _items[index] = item;
  }}

  Future<void> delete(int index) async {{
    if (index >= 0 && index < _items.length) _items.removeAt(index);
  }}"""
        imp = ""

    return f"""// generated: lib/repositories/{singular}_repository.dart ({provider})
{imp}import '../models/{singular}.dart';

class {cls}Repository {{
{body}
}}
"""


def generate_sql_schema(tables: list[dict[str, Any]]) -> str:
    stmts = []
    for t in tables:
        cols = []
        for f in t.get("fields", []):
            sql_t = _SQL_TYPES.get(f.get("type", "String"), "TEXT")
            line = f"  {f['name']} {sql_t}"
            if f.get("pk"):
                line += " PRIMARY KEY"
            if not f.get("nullable", True) and not f.get("pk"):
                line += " NOT NULL"
            if f.get("fk"):
                ref_tbl, _, ref_col = f["fk"].partition(".")
                if ref_tbl and ref_col:
                    line += f" REFERENCES {ref_tbl}({ref_col})"
            cols.append(line)
        stmts.append(f"CREATE TABLE IF NOT EXISTS {t['name']} (\n" + ",\n".join(cols) + "\n);")
    return "\n\n".join(stmts)


def generate_db_bundle(db_cfg: dict[str, Any], target: str = "Models") -> str:
    """Generates Dart/SQL code for the selected Database target button."""
    provider = db_cfg.get("provider", "Supabase")
    tables = db_cfg.get("tables", [])
    if not tables:
        return "// No tables defined."
    if target == "Models":
        return "\n".join(generate_model_dart(t) for t in tables)
    if target in ("CRUD", "Repository"):
        return "\n".join(generate_repository_dart(t, provider) for t in tables)
    if target == "Services":
        return "\n".join([
            f"// generated: lib/services/database_service.dart ({provider})",
            f"class DatabaseService {{\n  static const String provider = '{provider}';\n  static const String endpoint = '{db_cfg.get('url', '')}';\n}}\n",
        ])
    if target == "Database Provider":
        t0 = tables[0]
        cls = pascal_case(t0["name"])
        sng = singularize(t0["name"])
        return f"""// generated: lib/providers/database_provider.dart
import 'package:flutter/foundation.dart';
import '../models/{sng}.dart';
import '../repositories/{sng}_repository.dart';

class DatabaseProvider extends ChangeNotifier {{
  final {cls}Repository _repo = {cls}Repository();
  List<{cls}> items = [];
  bool loading = false;

  Future<void> fetchAll() async {{
    loading = true;
    notifyListeners();
    try {{
      items = await _repo.getAll();
    }} finally {{
      loading = false;
      notifyListeners();
    }}
  }}
}}
"""
    return generate_sql_schema(tables)
