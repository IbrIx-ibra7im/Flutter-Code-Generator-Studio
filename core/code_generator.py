"""Code Generator Engine: turns StudioState into a complete multi-file Flutter project."""
from __future__ import annotations

import difflib
import os
from typing import Any

from . import action_manager, api_manager, database_manager, firebase_supabase, navigation_builder, widget_library

STATE_MANAGERS = ["Provider", "Riverpod", "Bloc", "GetX"]
PLATFORMS = ["Android", "Windows", "Web", "Linux", "macOS", "iOS"]


def _snake(name: str) -> str:
    out = []
    for i, c in enumerate(name):
        if c.isupper() and i > 0:
            out.append("_" + c.lower())
        else:
            out.append(c.lower())
    return "".join(out)


def _render_screen_dart(screen: dict[str, Any], state_mgmt: str, responsive_cfg: dict[str, Any]) -> str:
    cls = screen.get("name", "HomeScreen")
    appbar_w = next((w for w in screen.get("widgets", []) if w.get("widget_type") == "AppBar"), None)
    body_widgets = [w for w in screen.get("widgets", []) if w.get("widget_type") != "AppBar"]

    appbar_line = ""
    if appbar_w:
        title = str(appbar_w.get("props", {}).get("text", screen.get("title", cls))).replace("'", "\\'")
        appbar_line = f"      appBar: AppBar(title: const Text('{title}')),\n"

    children_lines = []
    for w in body_widgets:
        steps = []
        for ev_name in ("OnPressed", "OnTap", "OnChanged", "OnSubmitted"):
            if w.get("events", {}).get(ev_name):
                steps = w["events"][ev_name]
                break
        on_pressed = action_manager.chain_to_dart(steps) if steps else "() {}"
        dart_expr = widget_library.render_widget_dart(w, on_pressed)
        children_lines.append(f"            {dart_expr},")
        children_lines.append("            const SizedBox(height: 12),")

    children_block = "\n".join(children_lines) if children_lines else "            const SizedBox(),"

    sm_import = ""
    sm_watch = ""
    if state_mgmt == "Provider":
        sm_import = "import 'package:provider/provider.dart';\nimport '../providers/app_provider.dart';\n"
        sm_watch = "    final appState = context.watch<AppProvider>();\n"
    elif state_mgmt == "Riverpod":
        sm_import = "import 'package:flutter_riverpod/flutter_riverpod.dart';\n"
    elif state_mgmt == "GetX":
        sm_import = "import 'package:get/get.dart';\n"

    base_cls = "ConsumerWidget" if state_mgmt == "Riverpod" else "StatelessWidget"
    build_sig = "Widget build(BuildContext context, WidgetRef ref)" if state_mgmt == "Riverpod" else "Widget build(BuildContext context)"

    use_resp = responsive_cfg.get("enabled", True)
    tablet_min = int(responsive_cfg.get("tablet_min", 600))
    body_inner = (
        f"SingleChildScrollView(\n"
        f"        padding: const EdgeInsets.all(20),\n"
        f"        child: Column(\n"
        f"          crossAxisAlignment: CrossAxisAlignment.stretch,\n"
        f"          children: [\n"
        f"{children_block}\n"
        f"          ],\n"
        f"        ),\n"
        f"      )"
    )
    if use_resp:
        body_code = (
            f"LayoutBuilder(\n"
            f"        builder: (context, constraints) {{\n"
            f"          final maxW = constraints.maxWidth > {tablet_min} ? 560.0 : double.infinity;\n"
            f"          return Center(\n"
            f"            child: ConstrainedBox(\n"
            f"              constraints: BoxConstraints(maxWidth: maxW),\n"
            f"              child: {body_inner},\n"
            f"            ),\n"
            f"          );\n"
            f"        }},\n"
            f"      )"
        )
    else:
        body_code = body_inner

    return f"""// generated: lib/screens/{_snake(cls)}.dart
import 'package:flutter/material.dart';
{sm_import}
class {cls} extends {base_cls} {{
  const {cls}({{super.key}});

  @override
  {build_sig} {{
{sm_watch}    return Scaffold(
{appbar_line}      body: {body_code},
    );
  }}
}}
"""


def _render_router_dart(screens: list[dict[str, Any]], has_bottom_nav: bool) -> str:
    imports = []
    routes = []
    home_cls = "HomeScreen"
    for s in screens:
        cls = s["name"]
        imports.append(f"import '../screens/{_snake(cls)}.dart';")
        routes.append(f"    '{s.get('route', '/' + _snake(cls))}': (context) => const {cls}(),")
        if s.get("is_home"):
            home_cls = cls

    if has_bottom_nav:
        imports.append("import '../screens/main_shell.dart';")
        initial = "MainShell"
    else:
        initial = home_cls

    return (
        "// generated: lib/routes/app_router.dart\n"
        "import 'package:flutter/material.dart';\n"
        + "\n".join(dict.fromkeys(imports))
        + f"\n\nclass AppRouter {{\n"
        f"  static Widget initialScreen() => const {initial}();\n\n"
        f"  static Map<String, WidgetBuilder> routes() => {{\n"
        + "\n".join(routes)
        + "\n  };\n}\n"
    )


def _render_state_provider(state_mgmt: str) -> tuple[str, str]:
    if state_mgmt == "Riverpod":
        return (
            "lib/providers/app_provider.dart",
            "// generated: lib/providers/app_provider.dart (Riverpod)\n"
            "import 'package:flutter_riverpod/flutter_riverpod.dart';\n\n"
            "final loadingProvider = StateProvider<bool>((ref) => false);\n",
        )
    if state_mgmt == "Bloc":
        return (
            "lib/providers/app_cubit.dart",
            "// generated: lib/providers/app_cubit.dart (Bloc/Cubit)\n"
            "import 'package:flutter_bloc/flutter_bloc.dart';\n\n"
            "class AppCubit extends Cubit<bool> {\n"
            "  AppCubit() : super(false);\n"
            "  void setLoading(bool v) => emit(v);\n"
            "}\n",
        )
    if state_mgmt == "GetX":
        return (
            "lib/providers/app_controller.dart",
            "// generated: lib/providers/app_controller.dart (GetX)\n"
            "import 'package:get/get.dart';\n\n"
            "class AppController extends GetxController {\n"
            "  final loading = false.obs;\n"
            "}\n",
        )
    return (
        "lib/providers/app_provider.dart",
        "// generated: lib/providers/app_provider.dart (Provider)\n"
        "import 'package:flutter/foundation.dart';\n\n"
        "class AppProvider extends ChangeNotifier {\n"
        "  bool loading = false;\n"
        "  void setLoading(bool v) {\n    loading = v;\n    notifyListeners();\n  }\n}\n",
    )


def _render_pubspec(project_data: dict[str, Any], state_mgmt: str) -> str:
    name = project_data.get("project_name", "student_app")
    deps = ["  flutter:\n    sdk: flutter", "  cupertino_icons: ^1.0.8"]
    if state_mgmt == "Provider":
        deps.append("  provider: ^6.1.2")
    elif state_mgmt == "Riverpod":
        deps.append("  flutter_riverpod: ^2.5.1")
    elif state_mgmt == "Bloc":
        deps.append("  flutter_bloc: ^8.1.6")
    elif state_mgmt == "GetX":
        deps.append("  get: ^4.6.6")

    db_prov = project_data.get("database", {}).get("provider", "")
    if db_prov == "Supabase" or project_data.get("supabase", {}).get("url"):
        deps.append("  supabase_flutter: ^2.5.0")
    fb_svcs = project_data.get("firebase", {}).get("services", {})
    if any(fb_svcs.values()):
        for pkg in firebase_supabase.firebase_packages(fb_svcs):
            deps.append(f"  {pkg}: any")

    api_client = project_data.get("apis", {}).get("client", "Dio")
    deps.append("  dio: ^5.4.3" if api_client == "Dio" else "  http: ^1.2.1")

    deps_block = "\n".join(dict.fromkeys(deps))
    return f"""name: {name}
description: Generated by Flutter Code Generator Studio v2.0
publish_to: 'none'
version: 1.0.0+1

environment:
  sdk: '>=3.3.0 <4.0.0'

dependencies:
{deps_block}

dev_dependencies:
  flutter_test:
    sdk: flutter
  flutter_lints: ^4.0.0

flutter:
  uses-material-design: true
"""


def generate_project_files(project_data: dict[str, Any]) -> dict[str, str]:
    """Builds the full dictionary of relative_path -> file_content for the Flutter project."""
    files: dict[str, str] = {}
    sm = project_data.get("state_management", "Provider").capitalize()
    if sm.lower() == "getx":
        sm = "GetX"
    resp_cfg = project_data.get("responsive", {"enabled": True, "tablet_min": 600, "desktop_min": 1024})
    screens = project_data.get("screens", [])

    # 1. Screens
    for s in screens:
        rel = f"lib/screens/{_snake(s['name'])}.dart"
        files[rel] = _render_screen_dart(s, sm, resp_cfg)

    # 2. Bottom nav + MainShell
    bnav = project_data.get("bottom_nav", {})
    has_bnav = bool(bnav.get("enabled", True) and bnav.get("items"))
    if has_bnav:
        files["lib/widgets/app_bottom_nav.dart"] = navigation_builder.generate_bottom_nav_dart(bnav)
        files["lib/screens/main_shell.dart"] = navigation_builder.generate_main_shell_dart(bnav)

    # 3. Models & Repositories from Database
    db_cfg = project_data.get("database", {})
    db_prov = db_cfg.get("provider", "Supabase")
    for tbl in db_cfg.get("tables", []):
        sng = database_manager.singularize(tbl["name"])
        files[f"lib/models/{sng}.dart"] = database_manager.generate_model_dart(tbl)
        files[f"lib/repositories/{sng}_repository.dart"] = database_manager.generate_repository_dart(tbl, db_prov)

    # 4. API Service & Model
    api_cfg = project_data.get("apis", {})
    reqs = api_cfg.get("requests", [])
    if reqs:
        files["lib/services/api_service.dart"] = api_manager.generate_api_service_dart(reqs, api_cfg.get("client", "Dio"))
        sample_resp = reqs[0].get("last_response", "{}")
        files["lib/models/api_response_model.dart"] = api_manager.generate_dart_model_from_json("ApiItem", sample_resp)

    # 5. Supabase & Firebase Services
    supa_cfg = project_data.get("supabase", {})
    if supa_cfg.get("url") and not firebase_supabase.is_service_role_key(supa_cfg.get("anon_key", "")):
        files["lib/services/supabase_service.dart"] = firebase_supabase.generate_supabase_service_dart(supa_cfg)
    fb_cfg = project_data.get("firebase", {})
    if any(fb_cfg.get("services", {}).values()):
        files["lib/services/firebase_service.dart"] = firebase_supabase.generate_firebase_service_dart(fb_cfg)

    # 6. State Provider, Router, Theme, Constants, Main, Pubspec
    p_rel, p_code = _render_state_provider(sm)
    files[p_rel] = p_code
    files["lib/routes/app_router.dart"] = _render_router_dart(screens, has_bnav)
    files["lib/theme/app_theme.dart"] = (
        "// generated: lib/theme/app_theme.dart\n"
        "import 'package:flutter/material.dart';\n\n"
        "class AppTheme {\n"
        "  static ThemeData light() => ThemeData(\n"
        "        useMaterial3: true,\n"
        "        colorSchemeSeed: const Color(0xFF2563EB),\n"
        "        brightness: Brightness.light,\n"
        "      );\n\n"
        "  static ThemeData dark() => ThemeData(\n"
        "        useMaterial3: true,\n"
        "        colorSchemeSeed: const Color(0xFF2563EB),\n"
        "        brightness: Brightness.dark,\n"
        "      );\n"
        "}\n"
    )
    files["lib/constants/app_constants.dart"] = (
        "// generated: lib/constants/app_constants.dart\n"
        f"class AppConstants {{\n"
        f"  static const String appName = '{project_data.get('project_name', 'student_app')}';\n"
        f"  static const int desktopBreakpoint = {int(resp_cfg.get('desktop_min', 1024))};\n"
        f"  static const int tabletBreakpoint = {int(resp_cfg.get('tablet_min', 600))};\n"
        "}\n"
    )

    main_wrap = "const MyApp()"
    main_imports = "import 'package:flutter/material.dart';\nimport 'routes/app_router.dart';\nimport 'theme/app_theme.dart';\n"
    if sm == "Provider":
        main_imports += "import 'package:provider/provider.dart';\nimport 'providers/app_provider.dart';\n"
        main_wrap = "ChangeNotifierProvider(create: (_) => AppProvider(), child: const MyApp())"
    elif sm == "Riverpod":
        main_imports += "import 'package:flutter_riverpod/flutter_riverpod.dart';\n"
        main_wrap = "const ProviderScope(child: MyApp())"

    app_widget = "GetMaterialApp" if sm == "GetX" else "MaterialApp"
    if sm == "GetX":
        main_imports += "import 'package:get/get.dart';\n"

    files["lib/main.dart"] = f"""// generated: lib/main.dart
{main_imports}
void main() {{
  WidgetsFlutterBinding.ensureInitialized();
  runApp({main_wrap});
}}

class MyApp extends StatelessWidget {{
  const MyApp({{super.key}});

  @override
  Widget build(BuildContext context) {{
    return {app_widget}(
      debugShowCheckedModeBanner: false,
      title: '{project_data.get('project_name', 'student_app')}',
      theme: AppTheme.light(),
      darkTheme: AppTheme.dark(),
      home: AppRouter.initialScreen(),
      routes: AppRouter.routes(),
    );
  }}
}}
"""
    files["pubspec.yaml"] = _render_pubspec(project_data, sm)
    return files


def compute_diff(project_dir: str, rel_path: str, new_content: str) -> str:
    target = os.path.join(project_dir, rel_path) if project_dir else ""
    old_lines: list[str] = []
    if target and os.path.isfile(target):
        try:
            with open(target, encoding="utf-8", errors="replace") as f:
                old_lines = f.read().splitlines()
        except OSError:
            old_lines = []
    new_lines = new_content.splitlines()
    diff = list(difflib.unified_diff(
        old_lines, new_lines,
        fromfile=f"a/{rel_path}", tofile=f"b/{rel_path}", lineterm="",
    ))
    return "\n".join(diff) if diff else f"+ New file ({len(new_lines)} lines)"


def write_generated_project(project_dir: str, files: dict[str, str]) -> list[str]:
    if not project_dir:
        raise ValueError("Project output directory is empty")
    written = []
    for rel, content in files.items():
        full = os.path.join(project_dir, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        written.append(full)
    return written
