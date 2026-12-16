"""Comprehensive tests for all v2.0/v2.1 features + headless PySide6 UI smoke test."""
import http.server
import json
import os
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

TMP = tempfile.mkdtemp()
os.environ["FCGS_DATA"] = os.path.join(TMP, "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from core import (
    action_manager, ai_assistant, android_tools, api_manager, code_generator,
    database_manager, firebase_supabase, github_manager, licensing,
    navigation_builder, screen_manager, security, template_engine,
    testing_manager, updater, widget_library,
)
from core.settings import Settings
from core.studio_state import StudioState


class TestStudioAndVisual(unittest.TestCase):
    def test_64_builtin_widgets_and_custom_json(self):
        self.assertEqual(len(widget_library.BUILTIN_WIDGETS), 64)
        grouped = widget_library.by_category()
        self.assertEqual(len(grouped["buttons"]), 10)
        self.assertEqual(len(grouped["navigation"]), 10)
        self.assertEqual(len(grouped["input"]), 15)
        self.assertGreaterEqual(len(grouped["display"]), 17)  # 17 + custom_banner.json
        self.assertEqual(len(grouped["layout"]), 12)
        node = widget_library.make_node("ElevatedButton", "btn_go")
        dart = widget_library.render_widget_dart(node, "() {}")
        self.assertIn("ElevatedButton(", dart)

    def test_undo_redo_and_persistence(self):
        st = StudioState()
        orig_count = len(st.screens)
        screen_manager.create_screen_from_template(st, "Details", "CustomDetails")
        self.assertEqual(len(st.screens), orig_count + 1)
        self.assertTrue(st.undo())
        self.assertEqual(len(st.screens), orig_count)
        self.assertTrue(st.redo())
        self.assertEqual(len(st.screens), orig_count + 1)
        path = st.save()
        self.assertTrue(os.path.isfile(path))
        loaded = StudioState.load()
        self.assertEqual(len(loaded.screens), orig_count + 1)

    def test_20_actions_and_chains(self):
        self.assertGreaterEqual(len(action_manager.ACTION_TYPES), 20)
        steps = [
            {"action_type": "validate", "target": "email", "branch": "always"},
            {"action_type": "sign_in", "target": "Supabase Auth", "branch": "always"},
            {"action_type": "navigate", "target": "HomeScreen", "nav_style": "go", "branch": "on_success"},
            {"action_type": "open_dialog", "target": "Error", "branch": "on_error", "confirm_before": True},
        ]
        dart = action_manager.chain_to_dart(steps)
        self.assertIn("try {", dart)
        self.assertIn("catch (e)", dart)
        self.assertIn("context.go('/home')", dart)

    def test_screen_manager_validation(self):
        st = StudioState()
        # Inject a broken link on LoginScreen
        login = st.screen_by_name("LoginScreen")
        login["widgets"][-1]["events"]["OnPressed"] = [
            {"action_type": "navigate", "target": "MissingScreen", "nav_style": "push", "branch": "always"}
        ]
        issues = screen_manager.validate_navigation(st)
        self.assertTrue(any(i.severity == "error" and "MissingScreen" in i.target for i in issues))

    def test_bottom_nav_6_styles(self):
        self.assertEqual(len(navigation_builder.NAV_STYLES), 6)
        st = StudioState()
        for style in navigation_builder.NAV_STYLES:
            st.data["bottom_nav"]["style"] = style
            code = navigation_builder.generate_bottom_nav_dart(st.data["bottom_nav"])
            self.assertIn("class AppBottomNav", code)
        shell = navigation_builder.generate_main_shell_dart(st.data["bottom_nav"])
        self.assertIn("class MainShell", shell)


class TestBackendAndCodegen(unittest.TestCase):
    def test_database_manager_models_and_sql(self):
        self.assertEqual(len(database_manager.ALL_PROVIDERS), 12)
        st = StudioState()
        db = st.data["database"]
        for target in ("Models", "CRUD", "Repository", "Services", "Database Provider", "SQL Schema"):
            out = database_manager.generate_db_bundle(db, target)
            self.assertTrue(len(out) > 20, target)
        self.assertIn("CREATE TABLE IF NOT EXISTS students", database_manager.generate_sql_schema(db["tables"]))

    def test_supabase_service_role_blocked_and_firebase_check(self):
        self.assertTrue(firebase_supabase.is_service_role_key("sb_secret_123456"))
        fake_jwt = "eyJhbGciOiJIUzI1NiJ9.eyJyb2xlIjoic2VydmljZV9yb2xlIn0.sig"
        self.assertTrue(firebase_supabase.is_service_role_key(fake_jwt))
        with self.assertRaises(ValueError):
            firebase_supabase.generate_supabase_service_dart({"url": "https://x.supabase.co", "anon_key": fake_jwt})
        code = firebase_supabase.generate_supabase_service_dart({"url": "https://x.supabase.co", "anon_key": "sb_publishable_123"})
        self.assertIn("Supabase.initialize", code)

        proj = os.path.join(TMP, "fb_proj")
        os.makedirs(os.path.join(proj, "android", "app"), exist_ok=True)
        with open(os.path.join(proj, "android", "app", "google-services.json"), "w") as f:
            json.dump({"client": [{"client_info": {"android_client_info": {"package_name": "com.example.app"}}}]}, f)
        chk = firebase_supabase.check_firebase_config(proj, "com.example.app")
        self.assertEqual(chk[0].status, "ok")

    def test_api_manager_live_http_and_codegen(self):
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps({"data": [{"id": 1, "full_name": "Ahmed Ali"}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            resp = api_manager.execute_request({"method": "GET", "url": f"http://127.0.0.1:{port}/students"})
            self.assertTrue(resp.ok)
            self.assertEqual(resp.status_code, 200)
            model = api_manager.generate_dart_model_from_json("Student", resp.body)
            self.assertIn("class StudentModel", model)
            self.assertIn("fullName", model)
            svc = api_manager.generate_api_service_dart([{"name": "getStudents", "method": "GET", "url": "https://api.example.com"}], "Dio")
            self.assertIn("Dio", svc)
        finally:
            srv.shutdown()

    def test_github_dpapi_token_roundtrip(self):
        github_manager.save_token("ghp_testtoken123", "ibrahim")
        tok, usr = github_manager.load_auth()
        self.assertEqual(tok, "ghp_testtoken123")
        self.assertEqual(usr, "ibrahim")
        github_manager.clear_auth()
        self.assertEqual(github_manager.load_auth(), ("", ""))

    def test_13_templates_and_full_codegen(self):
        self.assertEqual(len(template_engine.PROJECT_TEMPLATES), 13)
        for tpl in template_engine.PROJECT_TEMPLATES:
            data = template_engine.build_project_from_template(tpl.id)
            for sm in code_generator.STATE_MANAGERS:
                data["state_management"] = sm.lower()
                files = code_generator.generate_project_files(data)
                self.assertIn("lib/main.dart", files)
                self.assertIn("pubspec.yaml", files)
                self.assertIn("lib/routes/app_router.dart", files)

        out_dir = os.path.join(TMP, "gen_flutter_app")
        files = code_generator.generate_project_files(StudioState().data)
        written = code_generator.write_generated_project(out_dir, files)
        self.assertGreater(len(written), 10)
        diff = code_generator.compute_diff(out_dir, "lib/main.dart", files["lib/main.dart"] + "\n// edit")
        self.assertIn("+// edit", diff)


class TestAiTestingUpdaterLicensingSecurity(unittest.TestCase):
    def test_ai_plan_preview_and_apply(self):
        st = StudioState()
        before_cnt = len(st.screens)
        plan = ai_assistant.build_plan("أضف شاشة حضور وغياب إلى الشريط السفلي وغيّر لون الأزرار إلى الأخضر", st)
        self.assertEqual(len(st.screens), before_cnt)  # not applied yet!
        self.assertIn("AttendanceScreen", plan.screens_to_add)
        self.assertEqual(plan.button_color, "#10B981")
        ai_assistant.apply_plan(st, plan)
        self.assertEqual(len(st.screens), before_cnt + 1)
        self.assertTrue(st.undo())
        self.assertEqual(len(st.screens), before_cnt)

    def test_testing_parser_and_autofix(self):
        sample = "  error • Undefined name 'ReportsScreen' • lib/routes/app_router.dart:18:22\n"
        issues = testing_manager.parse_analyze_output(sample)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].fix_kind, "create_screen")
        proj = os.path.join(TMP, "fix_proj")
        os.makedirs(proj, exist_ok=True)
        res = testing_manager.auto_fix_issue(proj, issues[0], StudioState())
        self.assertIn("ReportsScreen", res)
        self.assertTrue(os.path.isfile(os.path.join(proj, "lib", "screens", "reports_screen.dart")))

    def test_forced_update_policy(self):
        s = Settings(forced_update_enabled=True, forced_update_block=True, min_required_version="2.5.0", grace_period_days=0)
        block, req, _ = updater.evaluate_forced_update(s, None, online=True)
        self.assertTrue(block)
        self.assertEqual(req, "2.5.0")

    def test_rsa_licensing_and_hwid(self):
        pub, priv = licensing.generate_rsa_keypair(bits=512)
        hw = licensing.get_hardware_details()["hwid"]
        key = licensing.issue_license_key("School A", hw, "Yearly", priv_key=priv)
        st = licensing.verify_license_key(key, expected_hwid=hw, pub_key=pub, check_clock=False)
        self.assertTrue(st.valid)
        self.assertEqual(st.client, "School A")

        bad_hw = licensing.verify_license_key(key, expected_hwid="0000-0000-0000-0000", pub_key=pub, check_clock=False)
        self.assertFalse(bad_hw.valid)
        self.assertEqual(bad_hw.reason, "hwid_mismatch")

        exp_key = licensing.issue_license_key("Old", hw, "Monthly", expires_at="2020-01-01", priv_key=priv)
        exp_st = licensing.verify_license_key(exp_key, expected_hwid=hw, pub_key=pub, check_clock=False)
        self.assertFalse(exp_st.valid)
        self.assertEqual(exp_st.reason, "expired")

    def test_security_checks(self):
        s = Settings(anti_capture_detect_apps=True, anti_debug_attach=True, anti_debug_tools=True)
        rep = security.run_security_checks(s)
        self.assertIsInstance(rep.capture_tools_detected, list)
        self.assertTrue(len(security.executable_sha256()) == 64)


class TestAndroidAndApk(unittest.TestCase):
    def test_parse_emulators_and_toolchain(self):
        out = "Pixel_7_API_34 • Pixel 7 API 34 • Google • android\nMedium_Phone_API_35 • Medium Phone • Google • android\n"
        emus = android_tools.parse_flutter_emulators_output(out)
        self.assertEqual(len(emus), 2)
        self.assertEqual(emus[0].id, "Pixel_7_API_34")

        # Fake SDK setup
        fake_fl = os.path.join(TMP, "fl_sdk")
        fake_dart = os.path.join(fake_fl, "bin", "cache", "dart-sdk", "bin")
        fake_and = os.path.join(TMP, "and_sdk")
        os.makedirs(os.path.join(fake_fl, "bin"), exist_ok=True)
        os.makedirs(fake_dart, exist_ok=True)
        os.makedirs(os.path.join(fake_and, "platform-tools"), exist_ok=True)
        with open(os.path.join(fake_fl, "bin", "flutter.bat"), "w") as f:
            f.write("@echo off\nexit /b 0\n")
        with open(os.path.join(fake_dart, "dart.exe"), "w") as f:
            f.write("")
        with open(os.path.join(fake_and, "platform-tools", "adb.exe"), "w") as f:
            f.write("")
        s = Settings(flutter_sdk=fake_fl, android_sdk=fake_and)
        tc = android_tools.check_toolchain(s)
        self.assertTrue(tc.all_ok)

    def test_build_release_apk_flow_and_errors(self):
        from core.errors import StudioError

        fake_fl = os.path.join(TMP, "fl_apk")
        fake_dart = os.path.join(fake_fl, "bin", "cache", "dart-sdk", "bin")
        fake_and = os.path.join(TMP, "and_apk")
        proj = os.path.join(TMP, "apk_proj")
        os.makedirs(os.path.join(fake_fl, "bin"), exist_ok=True)
        os.makedirs(fake_dart, exist_ok=True)
        os.makedirs(os.path.join(fake_and, "platform-tools"), exist_ok=True)
        os.makedirs(os.path.join(proj, "build", "app", "outputs", "flutter-apk"), exist_ok=True)

        bat = (
            "@echo off\n"
            "if \"%1\"==\"pub\" (\n"
            "  echo Running flutter pub get...\n"
            "  exit /b 0\n"
            ")\n"
            "if \"%1\"==\"build\" (\n"
            "  echo Building release APK...\n"
            "  echo Built build\\app\\outputs\\flutter-apk\\app-release.apk (12.3MB)\n"
            "  exit /b 0\n"
            ")\n"
            "exit /b 0\n"
        )
        with open(os.path.join(fake_fl, "bin", "flutter.bat"), "w") as f:
            f.write(bat)
        with open(os.path.join(fake_dart, "dart.exe"), "w") as f:
            f.write("")
        with open(os.path.join(fake_and, "platform-tools", "adb.exe"), "w") as f:
            f.write("")
        with open(os.path.join(proj, "pubspec.yaml"), "w") as f:
            f.write("name: apk_proj\n")
        apk_file = os.path.join(proj, "build", "app", "outputs", "flutter-apk", "app-release.apk")
        with open(apk_file, "wb") as f:
            f.write(b"PK\x03\x04demo_apk")

        s = Settings(flutter_sdk=fake_fl, android_sdk=fake_and)
        logs = []
        progs = []
        res = android_tools.build_release_apk(s, proj, logs.append, lambda p, st: progs.append((p, st)))
        self.assertTrue(os.path.isfile(res.apk_path))
        self.assertEqual(progs[-1], (100, "done"))
        self.assertIn("app-release.apk", res.apk_path)

        # Missing pubspec.yaml raises E_NOT_PROJECT
        with self.assertRaises(StudioError) as ctx_err:
            android_tools.build_release_apk(s, TMP)
        self.assertEqual(ctx_err.exception.code, "E_NOT_PROJECT")

    def test_adb_install_and_run_with_mocked_tools(self):
        from unittest import mock

        apk = os.path.join(TMP, "sample.apk")
        with open(apk, "wb") as f:
            f.write(b"PK\x03\x04")
        s = Settings()
        with mock.patch.object(android_tools, "find_adb", return_value="adb.exe"), \
             mock.patch.object(android_tools, "list_running_devices", return_value=[{"serial": "emulator-5554", "avd": "Pixel_7", "detail": ""}]), \
             mock.patch.object(android_tools, "extract_apk_package", return_value=("com.demo.app", ".MainActivity")), \
             mock.patch.object(android_tools, "_run_capture", return_value=(0, "Success")):
            msg = android_tools.install_and_run_apk(s, apk)
            self.assertIn("com.demo.app", msg)
            self.assertIn("emulator-5554", msg)


class TestUiSmoke(unittest.TestCase):
    def test_mainwindow_all_26_pages_home_about_and_whatsapp(self):
        from unittest import mock
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtWidgets import QApplication, QPushButton
        from ui.context import Ctx
        from ui.main_window import MainWindow, _NAV_KEYS

        app = QApplication.instance() or QApplication([])
        ctx = Ctx()
        win = MainWindow(ctx)
        self.assertFalse(win.windowIcon().isNull())
        self.assertEqual(len(win.pages), 26)

        # Verify all 3 main Home buttons exist and navigate cleanly
        home = win.pages[0]
        cards = [b for b in home.findChildren(QPushButton) if b.objectName() == "home_card"]
        self.assertEqual(len(cards), 3)
        cards[0].click()
        self.assertEqual(win.current, _NAV_KEYS.index("nav_android_runner"))
        cards[1].click()
        self.assertEqual(win.current, _NAV_KEYS.index("nav_apk_builder"))
        cards[2].click()
        self.assertEqual(win.current, _NAV_KEYS.index("nav_about"))

        # Verify About page content & WhatsApp link
        about_page = win.pages[_NAV_KEYS.index("nav_about")]
        self.assertEqual(about_page.WHATSAPP_URL, "https://wa.me/24906840981")
        with mock.patch.object(QDesktopServices, "openUrl") as mock_open:
            about_page.whatsapp_btn.click()
            mock_open.assert_called_once()
            self.assertEqual(mock_open.call_args[0][0].toString(), "https://wa.me/24906840981")

        for i in range(len(win.pages)):
            win.go(i)
        win.toggle_theme()
        win.toggle_language()
        self.assertEqual(ctx.settings.language, "en")
        win.close()


if __name__ == "__main__":
    unittest.main(verbosity=1)
