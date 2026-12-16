"""API Integration Manager: live REST tester, JSON-to-Dart model generator, Dio/http services."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass
class ApiResponse:
    ok: bool
    status_code: int
    latency_ms: int
    size_bytes: int
    body: str
    headers: dict[str, str]


def execute_request(req_cfg: dict[str, Any], timeout: int = 15) -> ApiResponse:
    method = req_cfg.get("method", "GET").upper()
    url = (req_cfg.get("url") or "").strip()
    if not url:
        return ApiResponse(False, 0, 0, 0, "Empty URL", {})

    headers: dict[str, str] = {"User-Agent": "FlutterCodeGeneratorStudio/2.0"}
    for h in req_cfg.get("headers", []):
        if h.get("enabled", True) and h.get("key"):
            headers[str(h["key"]).strip()] = str(h.get("value", ""))

    auth_type = req_cfg.get("auth_type", "None")
    token = (req_cfg.get("auth_token") or "").strip()
    if auth_type == "Bearer" and token:
        headers["Authorization"] = f"Bearer {token}"
    elif auth_type == "API Key" and token:
        headers["X-API-Key"] = token

    body_text = (req_cfg.get("body") or "").strip()
    data = body_text.encode("utf-8") if body_text and method in ("POST", "PUT", "PATCH", "DELETE") else None
    if data and "Content-Type" not in headers:
        headers["Content-Type"] = "application/json"

    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(2_000_000)
            ms = max(1, int((time.perf_counter() - t0) * 1000))
            txt = raw.decode("utf-8", errors="replace")
            try:
                txt = json.dumps(json.loads(txt), indent=2, ensure_ascii=False)
            except ValueError:
                pass
            return ApiResponse(True, resp.status, ms, len(raw), txt, dict(resp.headers))
    except urllib.error.HTTPError as e:
        raw = e.read(500_000) if hasattr(e, "read") else b""
        ms = max(1, int((time.perf_counter() - t0) * 1000))
        txt = raw.decode("utf-8", errors="replace") or str(e)
        return ApiResponse(False, e.code, ms, len(raw), txt, dict(e.headers or {}))
    except (urllib.error.URLError, OSError, ValueError) as e:
        ms = max(1, int((time.perf_counter() - t0) * 1000))
        return ApiResponse(False, 0, ms, 0, str(e), {})


def _dart_type_for_val(v: Any) -> str:
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "double"
    if isinstance(v, list):
        return "List<dynamic>"
    if isinstance(v, dict):
        return "Map<String, dynamic>"
    return "String"


def _camel(name: str) -> str:
    parts = [p for p in str(name).replace("-", "_").split("_") if p]
    return parts[0].lower() + "".join(p.capitalize() for p in parts[1:]) if parts else "field"


def generate_dart_model_from_json(class_name: str, json_text: str) -> str:
    cls = "".join(p.capitalize() for p in class_name.replace("-", "_").split("_") if p) or "ApiModel"
    try:
        parsed = json.loads(json_text)
    except ValueError:
        parsed = {"id": 1, "name": "Sample"}

    sample = parsed
    if isinstance(parsed, dict) and isinstance(parsed.get("data"), list) and parsed["data"]:
        sample = parsed["data"][0]
    elif isinstance(parsed, list) and parsed:
        sample = parsed[0]
    if not isinstance(sample, dict):
        sample = {"value": sample}

    fields_decl, ctor_args, from_lines, to_lines = [], [], [], []
    for k, v in sample.items():
        fname = _camel(k)
        dtype = _dart_type_for_val(v)
        fields_decl.append(f"  final {dtype}? {fname};")
        ctor_args.append(f"    this.{fname},")
        if dtype == "int":
            from_lines.append(f"      {fname}: (json['{k}'] as num?)?.toInt(),")
        elif dtype == "double":
            from_lines.append(f"      {fname}: (json['{k}'] as num?)?.toDouble(),")
        else:
            from_lines.append(f"      {fname}: json['{k}'] as {dtype}?,")
        to_lines.append(f"      '{k}': {fname},")

    return (
        f"// generated: lib/models/{cls.lower()}_model.dart\n"
        f"class {cls}Model {{\n"
        + "\n".join(fields_decl)
        + f"\n\n  const {cls}Model({{\n"
        + "\n".join(ctor_args)
        + f"\n  }});\n\n  factory {cls}Model.fromJson(Map<String, dynamic> json) {{\n"
        f"    return {cls}Model(\n"
        + "\n".join(from_lines)
        + "\n    );\n  }\n\n  Map<String, dynamic> toJson() => {\n"
        + "\n".join(to_lines)
        + "\n  };\n}\n"
    )


def generate_api_service_dart(requests_list: list[dict[str, Any]], client: str = "Dio") -> str:
    methods = []
    for idx, r in enumerate(requests_list):
        method = r.get("method", "GET").upper()
        url = r.get("url", "https://api.example.com")
        raw_name = r.get("name", f"request{idx + 1}")
        fn = _camel(raw_name.replace(" ", "_"))
        if client == "Dio":
            call = (
                f"    final response = await _dio.request(\n"
                f"      '{url}',\n"
                f"      options: Options(method: '{method}'),\n"
                f"      {'data: body,' if method in ('POST', 'PUT', 'PATCH') else ''}\n"
                f"    );\n"
                f"    return response.data;"
            )
        else:
            http_fn = method.lower()
            call = (
                f"    final res = await http.{http_fn}(Uri.parse('{url}'));\n"
                f"    return jsonDecode(res.body);"
            )
        param = "Map<String, dynamic>? body" if method in ("POST", "PUT", "PATCH") else ""
        methods.append(f"  Future<dynamic> {fn}({param}) async {{\n{call}\n  }}")

    if client == "Dio":
        return (
            "// generated: lib/services/api_service.dart (Dio)\n"
            "import 'package:dio/dio.dart';\n\n"
            "class ApiService {\n"
            "  final Dio _dio = Dio(BaseOptions(connectTimeout: const Duration(seconds: 15)));\n\n"
            + "\n\n".join(methods)
            + "\n}\n"
        )
    return (
        "// generated: lib/services/api_service.dart (http)\n"
        "import 'dart:convert';\n"
        "import 'package:http/http.dart' as http;\n\n"
        "class ApiService {\n"
        + "\n\n".join(methods)
        + "\n}\n"
    )
