from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from core import updater
from .common import Worker, stylesheet
from .pages import (AboutPage, GeneratorPage, HomePage, LibraryPage, NewProjectPage, ProjectsPage, SettingsPage,
                    UpdatesPage)

NAV = [("nav_home", "⌂"), ("nav_new", "＋"), ("nav_generator", "</>"), ("nav_library", "▤"),
       ("nav_projects", "☰"), ("nav_updates", "⟳"), ("nav_settings", "⚙"), ("nav_about", "ℹ")]


class MainWindow(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        ctx.window = self
        self.current = 0
        self.setWindowTitle(f"Flutter Code Generator Studio — v{updater.APP_VERSION}")
        self.resize(1240, 780)
        self.build()

    # Builds (or rebuilds after a language/theme change) the whole UI.
    def build(self):
        c = self.ctx
        app = QApplication.instance()
        app.setLayoutDirection(Qt.RightToLeft if c.rtl else Qt.LeftToRight)
        app.setStyleSheet(stylesheet(c.settings.theme == "dark"))

        central = QWidget(); central.setObjectName("content")
        row = QHBoxLayout(central); row.setContentsMargins(0, 0, 0, 0); row.setSpacing(0)

        side = QFrame(); side.setObjectName("sidebar"); side.setFixedWidth(240)
        sl = QVBoxLayout(side); sl.setContentsMargins(14, 18, 14, 14); sl.setSpacing(6)
        brand = QHBoxLayout()
        logo = QLabel("F"); logo.setFixedSize(38, 38); logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet("background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #2563eb, stop:1 #10b981);"
                           "color: white; font-size: 20px; font-weight: bold; border-radius: 10px;")
        name = QLabel("Flutter Code\nGenerator Studio"); name.setStyleSheet("font-weight: bold;")
        brand.addWidget(logo); brand.addWidget(name, 1); sl.addLayout(brand); sl.addSpacing(16)

        self.nav_group = QButtonGroup(self)
        self.nav = []
        for i, (key, icon) in enumerate(NAV):
            b = QPushButton(f"{icon}   {c.t(key)}"); b.setObjectName("nav"); b.setCheckable(True)
            b.clicked.connect(lambda _=False, idx=i: self.go(idx))
            self.nav_group.addButton(b); self.nav.append(b); sl.addWidget(b)
        sl.addStretch()
        ver = QLabel(f"v{updater.APP_VERSION}"); ver.setStyleSheet("color: #64748b;"); sl.addWidget(ver)

        self.stack = QStackedWidget()
        self.pages = [HomePage(c), NewProjectPage(c), GeneratorPage(c), LibraryPage(c), ProjectsPage(c),
                      UpdatesPage(c), SettingsPage(c), AboutPage(c)]
        for p in self.pages:
            self.stack.addWidget(p)
            p.refresh()
        wrap = QWidget(); wl = QVBoxLayout(wrap); wl.setContentsMargins(26, 22, 26, 22); wl.addWidget(self.stack)

        row.addWidget(side); row.addWidget(wrap, 1)
        self.setCentralWidget(central)   # replaces (and deletes) the previous UI on rebuild
        self.update_badge()
        self.go(self.current)

    def rebuild(self):
        self.build()

    def go(self, i):
        self.current = i
        self.stack.setCurrentIndex(i)
        self.nav[i].setChecked(True)

    def open_generator(self, kind):
        self.pages[2].set_kind(kind)
        self.go(2)

    def update_badge(self):
        c = self.ctx
        text = f"{NAV[5][1]}   {c.t(NAV[5][0])}"
        self.nav[5].setText(text + ("   ●" if c.update and c.update.available else ""))

    def projects_changed(self):
        for i in (0, 2, 4):
            self.pages[i].refresh()

    def update_changed(self):
        self.update_badge()
        for i in (0, 5):
            self.pages[i].refresh()

    # ---- startup ----
    def startup(self):
        QTimer.singleShot(400, self._startup_checks)

    def _startup_checks(self):
        c = self.ctx
        r = updater.last_result()
        if r:
            QMessageBox.information(self, "", c.t("last_update_ok", v=r[2:].strip()) if r.startswith("ok")
                                    else c.t("last_update_failed"))
        if c.settings.auto_update and c.settings.update_url():
            c.start(Worker(lambda emit: updater.check(c.settings)), on_done=self._auto_checked)  # errors ignored

    def _auto_checked(self, info):
        self.ctx.update = info
        self.update_changed()
