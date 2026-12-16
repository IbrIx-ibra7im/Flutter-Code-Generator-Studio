import hashlib, http.server, json, os, shutil, stat, sys, tempfile, threading, unittest, zipfile
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMP = tempfile.mkdtemp()
os.environ["FCGS_DATA"] = os.path.join(TMP, "data")

from core import generator, project_manager as pm, updater
from core.errors import StudioError
from core.settings import Settings

FAKE_FLUTTER_SH = """#!/bin/bash
case "$1" in
  create) for a in "$@"; do last="$a"; done; mkdir -p "$last/lib"; echo "name: x" > "$last/pubspec.yaml"; echo "Creating project";;
  pub) echo "pub $2 ok";;
  analyze) echo "No issues found!";;
esac
exit 0
"""

FAKE_FLUTTER_BAT = """@echo off
if "%1"=="create" (
  :loop
  if "%~1"=="" goto done
  set "LAST=%~1"
  shift
  goto loop
  :done
  mkdir "%LAST%\\lib" 2>nul
  echo name: x>"%LAST%\\pubspec.yaml"
  echo Creating project
  exit /b 0
)
if "%1"=="pub" (
  echo pub %2 ok
  exit /b 0
)
if "%1"=="analyze" (
  echo No issues found!
  exit /b 0
)
exit /b 0
"""

class Generator(unittest.TestCase):
    def test_login_all_options(self):
        g = generator.generate("login", options={"google": True})
        self.assertIn("class LoginPage extends StatefulWidget", g.code)
        self.assertIn("google_sign_in.dart", g.code)
        self.assertIn("_loginWithGoogle", g.code)
        self.assertNotIn("{{", g.code)
    def test_login_minimal(self):
        g = generator.generate("login", class_name="SignIn", file_name="sign_in.dart",
                               options={"email": False, "password": False, "remember": False})
        self.assertNotIn("_email", g.code); self.assertNotIn("google", g.code)
        self.assertNotIn("{{", g.code); self.assertIn("class SignIn", g.code)
    def test_dashboard_both_widget_types(self):
        s = generator.generate("dashboard", stateful=True).code
        l = generator.generate("dashboard", stateful=False).code
        self.assertIn("extends StatefulWidget", s); self.assertIn("extends StatelessWidget", l)
        self.assertNotIn("{{", s + l)
        self.assertIn("drawer:", s)
        self.assertNotIn("drawer:", generator.generate("dashboard", options={"drawer": False}).code)
    def test_validation(self):
        for kw in ({"class_name": "bad"}, {"file_name": "Bad.dart"}, {"stateful": False}):
            with self.assertRaises(StudioError): generator.generate("login", **kw)
        with self.assertRaises(StudioError): generator.generate("nope")
    def test_dart_braces_balanced(self):
        for k in generator.REGISTRY:
            for st in (True, False):
                try: c = generator.generate(k, stateful=st).code
                except StudioError: continue
                self.assertEqual(c.count("{"), c.count("}"), k)

class Projects(unittest.TestCase):
    def setUp(self):
        self.sdk = os.path.join(TMP, "sdk"); os.makedirs(os.path.join(self.sdk, "bin"), exist_ok=True)
        p = os.path.join(self.sdk, "bin", "flutter.bat")
        with open(p, "w", encoding="utf-8") as f:
            f.write(FAKE_FLUTTER_BAT if sys.platform == "win32" else FAKE_FLUTTER_SH)
        os.chmod(p, 0o755)
        self.s = Settings(flutter_sdk=self.sdk)
    def test_names(self):
        self.assertIsNone(pm.validate_name("my_app"))
        for bad in ("MyApp", "1app", "class", "my-app", ""): self.assertIsNotNone(pm.validate_name(bad))
    def test_create_flow(self):
        events = []
        o = pm.CreateOptions("demo_app", os.path.join(TMP, "proj"), ["android", "windows"],
                             packages=["http"], starter_pages=["login", "dashboard"], vscode=False)
        rec = pm.create(self.s, o, lambda i, st, out=None: events.append((i, st)))
        self.assertTrue(os.path.isfile(os.path.join(rec.path, "lib", "pages", "login_page.dart")))
        self.assertEqual([e for e in events if e[1] in ("ok", "skip", "fail")],
                         [(1,"ok"),(2,"ok"),(3,"ok"),(4,"ok"),(5,"ok"),(6,"ok"),(7,"skip")])
        self.assertEqual([r.name for r in pm.load()], ["demo_app"])
        with self.assertRaises(StudioError): pm.create(self.s, o)       # folder exists
        pm.remove(rec.path); self.assertEqual(pm.load(), [])
        self.assertTrue(os.path.isdir(rec.path))                        # files untouched
    def test_missing_sdk_reports_step_1_failure(self):
        ev = []
        with self.assertRaises(StudioError):
            pm.create(Settings(), pm.CreateOptions("x_app", TMP, ["android"]), lambda i, st, o=None: ev.append((i, st)))
        self.assertIn((1, "fail"), ev)

class Updates(unittest.TestCase):
    def test_default_repository_update_url(self):
        settings = Settings()
        self.assertEqual(settings.update_url(),
                         "https://raw.githubusercontent.com/IbrIx-ibra7im/"
                         "Flutter-Code-Generator-Studio/main/update.json")
        settings.github_repo = "https://github.com/USERNAME/REPOSITORY"
        self.assertEqual(settings.update_url(),
                         "https://raw.githubusercontent.com/IbrIx-ibra7im/"
                         "Flutter-Code-Generator-Studio/main/update.json")
        settings.github_repo = "https://github.com/IbrIx-ibra7im/Flutter-Code-Generator-Studio.git"
        self.assertEqual(settings.update_url(),
                         "https://raw.githubusercontent.com/IbrIx-ibra7im/"
                         "Flutter-Code-Generator-Studio/main/update.json")
        self.assertEqual(settings.latest_release_url(),
                         "https://api.github.com/repos/IbrIx-ibra7im/"
                         "Flutter-Code-Generator-Studio/releases/latest")

    def test_release_fallback_when_manifest_missing(self):
        release = updater.UpdateInfo("1.0.0", "2026-12-13", 0, "", "", [])
        missing_manifest = StudioError("not found", code="E_MANIFEST_NOT_FOUND")
        with mock.patch.object(updater, "fetch_manifest", side_effect=missing_manifest), \
                mock.patch.object(updater, "fetch_latest_release", return_value=release) as fetch_release:
            self.assertIs(updater.check(Settings()), release)
            fetch_release.assert_called_once()

    def test_parse_release_without_update_asset_when_already_current(self):
        raw = json.dumps({"tag_name": "v1.0.0", "published_at": "2026-12-13T19:00:00Z", "assets": []})
        info = updater.parse_release(raw)
        self.assertFalse(info.available)
        self.assertEqual(info.version, "v1.0.0")

    def test_parse_new_release_asset_with_sha256(self):
        digest = "a" * 64
        raw = json.dumps({
            "tag_name": "v2.1.0",
            "published_at": "2026-12-13T19:00:00Z",
            "assets": [{
                "name": "FCGS-2.1.0.zip",
                "digest": "sha256:" + digest,
                "browser_download_url": "https://github.com/example/release.zip",
                "size": 42,
            }],
        })
        info = updater.parse_release(raw)
        self.assertTrue(info.available)
        self.assertEqual(info.sha256, digest)
        self.assertEqual(info.size, 42)

    @classmethod
    def setUpClass(cls):
        cls.web = os.path.join(TMP, "web"); os.makedirs(cls.web)
        with zipfile.ZipFile(os.path.join(cls.web, "u.zip"), "w") as z: z.writestr("app.exe", "x" * 300000)
        cls.digest = hashlib.sha256(open(os.path.join(cls.web, "u.zip"), "rb").read()).hexdigest()
        h = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=cls.web, **k)
        h.log_message = lambda *a: None
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.write_manifest(cls.digest)
    @classmethod
    def write_manifest(cls, digest):
        with open(os.path.join(cls.web, "update.json"), "w", encoding="utf-8") as f:
            json.dump({"version": "2.1.0", "date": "2026-12-12", "size": 1, "sha256": digest, "notes": ["a"],
                       "url": f"http://127.0.0.1:{cls.port}/u.zip"}, f)
    def test_versions(self):
        self.assertEqual(updater.compare("1.1.0", "1.0.0"), 1); self.assertEqual(updater.compare("v1.0.0", "1.0.0"), 0)
        self.assertEqual(updater.compare("1.9.9", "1.10.0"), -1); self.assertIsNone(updater.compare("x", "1.0.0"))
    def test_manifest_validation(self):
        with self.assertRaises(StudioError): updater.parse_manifest('{"version":"1.1.0","url":"http://x","sha256":"%s"}' % self.digest)
        with self.assertRaises(StudioError): updater.parse_manifest('{"version":"1.1.0","url":"https://x","sha256":"abc"}')
        with self.assertRaises(StudioError): updater.parse_manifest("not json")
    def test_full_download_verify_backup_script(self):
        info = updater.fetch_manifest(f"http://127.0.0.1:{self.port}/update.json", require_https=False)
        self.assertTrue(info.available)
        prog = []
        f = updater.download(info, prog.append, dest_dir=TMP, require_https=False)
        self.assertEqual(prog[-1].percent, 100)
        updater.verify(f, info.sha256)                                   # good hash passes
        fake_app = os.path.join(TMP, "app"); os.makedirs(fake_app); open(os.path.join(fake_app, "a.txt"), "w").write("1")
        bak = updater.backup(fake_app, os.path.join(TMP, "bk")); self.assertTrue(os.path.isfile(os.path.join(bak, "a.txt")))
        bat = updater.build_install_script(info, f, bak, fake_app, "My App.exe")
        self.assertNotIn("@", bat.replace("@echo", "")); self.assertIn("\r\n", bat); self.assertIn("My App.exe", bat)
        with self.assertRaises(StudioError) as c: updater.verify_bad = updater.verify(f, "0" * 64)
        self.assertEqual(c.exception.code, "E_HASH_MISMATCH"); self.assertFalse(os.path.exists(f))  # discarded
    def test_cancel(self):
        info = updater.fetch_manifest(f"http://127.0.0.1:{self.port}/update.json", require_https=False)
        ev = threading.Event(); ev.set()
        with self.assertRaises(StudioError) as c: updater.download(info, None, ev, TMP, require_https=False)
        self.assertEqual(c.exception.code, "E_CANCEL")
    def test_refuses_http_download(self):
        info = updater.UpdateInfo("1.1.0", "", 1, "http://x/u.zip", "0" * 64)
        with self.assertRaises(StudioError): updater.download(info)

if __name__ == "__main__":
    unittest.main(verbosity=1)
