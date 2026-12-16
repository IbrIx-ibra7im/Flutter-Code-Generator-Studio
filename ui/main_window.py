import ctypes
import os
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFrame, QGraphicsBlurEffect, QHBoxLayout,
    QLabel, QMainWindow, QMessageBox, QPushButton, QScrollArea,
    QStackedWidget, QVBoxLayout, QWidget,
)

from core import licensing, paths, security, updater
from .common import Worker, load_app_icon, stylesheet
from .pages import (
    AboutPage, ForcedUpdateDialog, HomePage, LibraryPage, NewProjectPage,
    ProjectsPage, SettingsPage, UpdatesPage,
)
from .pages_actions_nav import ActionEditorPage, BottomNavBuilderPage
from .pages_android_apk import AndroidRunnerPage, ApkBuilderPage
from .pages_backend import (
    ApiManagerPage, DatabaseManagerPage, FirebasePage, GitHubManagerPage,
    SupabasePage,
)
from .pages_codegen_ai import (
    AiAssistantPage, CodeGeneratorEnginePage, ProjectExplorerPage,
    TemplatesResponsivePage, TestingDebuggingPage,
)
from .pages_protection import LicensingPage, ProtectionPage
from .pages_visual import ScreenManagerPage, VisualBuilderPage, WidgetLibraryPage

NAV = [
    ("nav_home", "⌂"),
    ("nav_new", "＋"),
    ("nav_visual_builder", "▣"),
    ("nav_screens", "⊞"),
    ("nav_widgets", "❖"),
    ("nav_actions", "◉"),
    ("nav_bottom_nav", "≡"),
    ("nav_database", "🗄"),
    ("nav_api", "⇄"),
    ("nav_firebase", "▲"),
    ("nav_supabase", "◆"),
    ("nav_github", "✳"),
    ("nav_generator", "⚡"),
    ("nav_templates", "▤"),
    ("nav_library", "◫"),
    ("nav_projects", "☰"),
    ("nav_android_runner", "▶"),
    ("nav_apk_builder", "📦"),
    ("nav_explorer", "⌘"),
    ("nav_testing", "✓"),
    ("nav_ai", "✦"),
    ("nav_updates", "⟳"),
    ("nav_licensing", "🔑"),
    ("nav_protection", "🛡"),
    ("nav_settings", "⚙"),
    ("nav_about", "ℹ"),
]

_NAV_KEYS = [k for k, _ in NAV]
_UPDATES_IDX = _NAV_KEYS.index("nav_updates")
_LICENSING_IDX = _NAV_KEYS.index("nav_licensing")
_SETTINGS_IDX = _NAV_KEYS.index("nav_settings")
_ABOUT_IDX = _NAV_KEYS.index("nav_about")


class MainWindow(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        ctx.window = self
        self.current = 0
        self.setWindowTitle(f"Flutter Code Generator Studio — v{updater.APP_VERSION}")
        self._hicon_big = None
        self._hicon_small = None
        icon = load_app_icon()
        if not icon.isNull():
            self.setWindowIcon(icon)
        self.resize(1360, 840)
        self._sec_timer = QTimer(self)
        self._sec_timer.timeout.connect(self._periodic_security_scan)
        self._exe_hash = security.executable_sha256()
        self.build()

    # Builds (or rebuilds after a language/theme change) the whole UI.
    def build(self):
        c = self.ctx
        app = QApplication.instance()
        app.setLayoutDirection(Qt.RightToLeft if c.rtl else Qt.LeftToRight)
        app.setStyleSheet(stylesheet(c.settings.theme == "dark"))

        central = QWidget()
        central.setObjectName("content")
        row = QHBoxLayout(central)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(250)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 16, 12, 12)
        sl.setSpacing(4)

        brand = QHBoxLayout()
        logo = QLabel("F")
        logo.setFixedSize(38, 38)
        logo.setAlignment(Qt.AlignCenter)
        png_path = paths.resource("assets", "app_icon.png")
        ico_path = paths.resource("assets", "app_icon.ico")
        img_path = png_path if os.path.isfile(png_path) else ico_path
        pix = QPixmap(img_path) if os.path.isfile(img_path) else QPixmap()
        if not pix.isNull():
            logo.setPixmap(pix.scaled(38, 38, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            logo.setStyleSheet("border-radius: 10px;")
        else:
            logo.setStyleSheet(
                "background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #2563eb, stop:1 #10b981);"
                "color: white; font-size: 20px; font-weight: bold; border-radius: 10px;"
            )
        name = QLabel("Flutter Code\nGenerator Studio")
        name.setStyleSheet("font-weight: bold;")
        brand.addWidget(logo)
        brand.addWidget(name, 1)
        sl.addLayout(brand)
        sl.addSpacing(8)

        nav_scroll = QScrollArea()
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.NoFrame)
        nav_scroll.setStyleSheet("background: transparent;")
        nav_inner = QWidget()
        nav_inner.setStyleSheet("background: transparent;")
        nl = QVBoxLayout(nav_inner)
        nl.setContentsMargins(0, 0, 0, 0)
        nl.setSpacing(3)

        self.nav_group = QButtonGroup(self)
        self.nav = []
        for i, (key, icon) in enumerate(NAV):
            b = QPushButton(f"{icon}   {c.t(key)}")
            b.setObjectName("nav")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, idx=i: self.go(idx))
            self.nav_group.addButton(b)
            self.nav.append(b)
            nl.addWidget(b)
        nl.addStretch()
        nav_scroll.setWidget(nav_inner)
        sl.addWidget(nav_scroll, 1)

        # Sidebar footer: v2.0.0 · Theme toggle · Language toggle
        foot = QHBoxLayout()
        ver = QLabel(f"v{updater.APP_VERSION}")
        ver.setStyleSheet("color: #64748b; font-size: 11px;")
        theme_btn = QPushButton("☀" if c.settings.theme == "dark" else "☾")
        theme_btn.setFixedWidth(36)
        theme_btn.setStyleSheet("background: #1e293b; color: #cbd5e1; border: none; padding: 4px; border-radius: 6px;")
        theme_btn.clicked.connect(self.toggle_theme)
        lang_btn = QPushButton("EN" if c.settings.language == "ar" else "AR")
        lang_btn.setFixedWidth(40)
        lang_btn.setStyleSheet("background: #1e293b; color: #cbd5e1; border: none; padding: 4px; border-radius: 6px;")
        lang_btn.clicked.connect(self.toggle_language)
        foot.addWidget(ver, 1)
        foot.addWidget(theme_btn)
        foot.addWidget(lang_btn)
        sl.addLayout(foot)

        self.stack = QStackedWidget()
        self.pages = [
            HomePage(c),
            NewProjectPage(c),
            VisualBuilderPage(c),
            ScreenManagerPage(c),
            WidgetLibraryPage(c),
            ActionEditorPage(c),
            BottomNavBuilderPage(c),
            DatabaseManagerPage(c),
            ApiManagerPage(c),
            FirebasePage(c),
            SupabasePage(c),
            GitHubManagerPage(c),
            CodeGeneratorEnginePage(c),
            TemplatesResponsivePage(c),
            LibraryPage(c),
            ProjectsPage(c),
            AndroidRunnerPage(c),
            ApkBuilderPage(c),
            ProjectExplorerPage(c),
            TestingDebuggingPage(c),
            AiAssistantPage(c),
            UpdatesPage(c),
            LicensingPage(c),
            ProtectionPage(c),
            SettingsPage(c),
            AboutPage(c),
        ]
        for p in self.pages:
            self.stack.addWidget(p)

        self.content_wrap = QWidget()
        wl = QVBoxLayout(self.content_wrap)
        wl.setContentsMargins(24, 20, 24, 20)
        wl.addWidget(self.stack)

        row.addWidget(side)
        row.addWidget(self.content_wrap, 1)
        self.setCentralWidget(central)
        self.update_badge()
        self.apply_license_enforcement()
        self.apply_security_policies()
        self.go(self.current)

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_win32_icon()

    def _apply_win32_icon(self):
        if sys.platform != "win32":
            return
        ico_path = paths.resource("assets", "app_icon.ico")
        if not os.path.isfile(ico_path):
            return
        try:
            u32 = ctypes.windll.user32
            IMAGE_ICON, LR_LOADFROMFILE = 1, 0x0010
            WM_SETICON, ICON_SMALL, ICON_BIG = 0x0080, 0, 1
            GCLP_HICON, GCLP_HICONSM = -14, -34
            hwnd = int(self.winId())
            if not self._hicon_big:
                self._hicon_big = u32.LoadImageW(None, ico_path, IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
            if not self._hicon_small:
                self._hicon_small = u32.LoadImageW(None, ico_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
            if self._hicon_big:
                u32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, self._hicon_big)
                if hasattr(u32, "SetClassLongPtrW"):
                    u32.SetClassLongPtrW(hwnd, GCLP_HICON, self._hicon_big)
            if self._hicon_small:
                u32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, self._hicon_small)
                if hasattr(u32, "SetClassLongPtrW"):
                    u32.SetClassLongPtrW(hwnd, GCLP_HICONSM, self._hicon_small)
        except Exception:
            pass

    def rebuild(self):
        self.build()
        self._apply_win32_icon()

    def toggle_theme(self):
        self.ctx.settings.theme = "light" if self.ctx.settings.theme == "dark" else "dark"
        self.ctx.settings.save()
        self.rebuild()

    def toggle_language(self):
        self.ctx.settings.language = "en" if self.ctx.settings.language == "ar" else "ar"
        self.ctx.settings.save()
        self.rebuild()

    def go(self, i: int):
        if not (0 <= i < len(self.pages)):
            return
        if not self.ctx.license.valid and i not in (_LICENSING_IDX, _UPDATES_IDX, _SETTINGS_IDX, _ABOUT_IDX):
            i = _LICENSING_IDX
        self.current = i
        self.stack.setCurrentIndex(i)
        self.nav[i].setChecked(True)
        self.pages[i].refresh()

    def go_to_key(self, key: str):
        if key in _NAV_KEYS:
            self.go(_NAV_KEYS.index(key))

    def open_generator(self, kind):
        idx = _NAV_KEYS.index("nav_generator")
        self.pages[idx].set_kind(kind)
        self.go(idx)

    def show_settings_saved(self):
        self.pages[_SETTINGS_IDX].show_saved_feedback()

    def update_badge(self):
        c = self.ctx
        text = f"{NAV[_UPDATES_IDX][1]}   {c.t(NAV[_UPDATES_IDX][0])}"
        self.nav[_UPDATES_IDX].setText(text + ("   ●" if c.update and c.update.available else ""))

    def projects_changed(self):
        for key in ("nav_home", "nav_generator", "nav_projects"):
            idx = _NAV_KEYS.index(key)
            self.pages[idx].refresh()

    def studio_changed(self):
        for key in ("nav_visual_builder", "nav_screens", "nav_actions", "nav_bottom_nav",
                    "nav_database", "nav_api", "nav_firebase", "nav_supabase", "nav_generator"):
            idx = _NAV_KEYS.index(key)
            self.pages[idx].refresh()

    def update_changed(self):
        self.update_badge()
        for key in ("nav_home", "nav_updates"):
            self.pages[_NAV_KEYS.index(key)].refresh()

    def apply_license_enforcement(self):
        valid = self.ctx.license.valid
        for idx, btn in enumerate(self.nav):
            if idx in (_LICENSING_IDX, _UPDATES_IDX, _SETTINGS_IDX, _ABOUT_IDX):
                btn.setEnabled(True)
            else:
                btn.setEnabled(valid)

    def apply_security_policies(self):
        s = self.ctx.settings
        hide = bool(s.anti_capture_hide_window or s.anti_capture_hide_stream)
        security.apply_window_capture_protection(int(self.winId()), hide)
        if s.anti_debug_periodic:
            self._sec_timer.start(30_000)
        else:
            self._sec_timer.stop()
        self._periodic_security_scan()

    def _periodic_security_scan(self):
        s = self.ctx.settings
        if not any((s.anti_capture_detect_apps, s.anti_debug_attach, s.anti_debug_tools, s.anti_tamper_hash)):
            self.content_wrap.setGraphicsEffect(None)
            self.ctx.codegen_locked = False
            return
        rep = security.run_security_checks(s, self._exe_hash)
        if rep.has_capture_risk:
            if s.anti_capture_close_on_detect:
                QApplication.quit()
                return
            if s.anti_capture_blur_sensitive:
                eff = QGraphicsBlurEffect()
                eff.setBlurRadius(12)
                self.content_wrap.setGraphicsEffect(eff)
        else:
            self.content_wrap.setGraphicsEffect(None)

        if rep.has_debug_risk:
            if s.anti_debug_reaction == "close":
                QApplication.quit()
            elif s.anti_debug_reaction == "relicense":
                self.ctx.license = licensing.LicenseStatus(False, "security_lock", "", "", "", "", "", 0)
                self.apply_license_enforcement()
                self.go(_LICENSING_IDX)
            else:
                self.ctx.codegen_locked = True
        else:
            self.ctx.codegen_locked = False

    # ---- startup ----
    def startup(self):
        QTimer.singleShot(400, self._startup_checks)

    def _startup_checks(self):
        c = self.ctx
        r = updater.last_result()
        if r:
            QMessageBox.information(
                self, "",
                c.t("last_update_ok", v=r[2:].strip()) if r.startswith("ok") else c.t("last_update_failed"),
            )
        if (c.settings.auto_update or c.settings.forced_update_check_startup) and c.settings.update_url():
            c.start(
                Worker(lambda emit: updater.check(c.settings)),
                on_done=self._auto_checked,
                on_fail=lambda _e: self._evaluate_forced(online=False),
            )
        else:
            self._evaluate_forced(online=False)

    def _auto_checked(self, info):
        self.ctx.update = info
        self.update_changed()
        self._evaluate_forced(online=True)

    def _evaluate_forced(self, online: bool):
        must_block, req_ver, _left = updater.evaluate_forced_update(self.ctx.settings, self.ctx.update, online=online)
        if must_block:
            ForcedUpdateDialog(self.ctx, req_ver, self.ctx.update, self).exec()
