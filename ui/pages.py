import os
import threading

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
                               QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QRadioButton, QScrollArea,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QAbstractItemView)
from PySide6.QtGui import QDesktopServices

from core import generator, project_manager as pm, updater
from core.errors import StudioError
from core.sdk_runner import SdkRunner
from core.settings import Settings
from .common import Panel, Worker, fmt_bytes, fmt_seconds, page_header, show_error

ICON = {"pending": "○", "run": "⏳", "ok": "✔", "fail": "✘", "skip": "–"}


def _clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            _clear(item.layout())


def _last_opened(ctx, ts):
    d = pm.days_since(ts)
    return ctx.t("today") if d <= 0 else ctx.t("yesterday") if d == 1 else ctx.t("days_ago", n=d)


class Page(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        self.root.setSpacing(12)

    def refresh(self):
        pass


# ------------------------------------------------------------------ home
class HomePage(Page):
    def refresh(self):
        c = self.ctx
        _clear(self.root)
        page_header(self.root, c.t("dashboard"), c.t("welcome"))

        stats = QHBoxLayout()
        sdk_ok = c.settings.flutter_ok()
        for value, label in ((str(len(c.projects)), c.t("projects")),
                             (str(len(generator.REGISTRY)), c.t("templates")),
                             (c.t("connected") if sdk_ok else c.t("not_set"), "Flutter SDK")):
            p = Panel()
            v = QLabel(value); v.setObjectName("big")
            p.box.addWidget(v); p.box.addWidget(QLabel(label))
            stats.addWidget(p)
        self.root.addLayout(stats)

        q = QHBoxLayout()
        for key, idx, primary in (("nav_new", 1, True), ("nav_generator", 2, False),
                                  ("nav_projects", 4, False), ("nav_library", 3, False)):
            b = QPushButton(c.t(key))
            if primary:
                b.setObjectName("primary")
            b.clicked.connect(lambda _=False, i=idx: c.window.go(i))
            q.addWidget(b)
        q.addStretch()
        self.root.addWidget(QLabel(c.t("quick_actions")))
        self.root.addLayout(q)

        self.root.addWidget(QLabel(c.t("recent")))
        p = Panel()
        if not c.projects:
            p.box.addWidget(QLabel(c.t("no_projects")))
        for r in c.projects[:5]:
            row = QHBoxLayout()
            row.addWidget(QLabel(f"<b>{r.name}</b>"))
            path = QLabel(r.path); path.setObjectName("muted"); path.setLayoutDirection(Qt.LeftToRight)
            row.addWidget(path, 1)
            row.addWidget(QLabel(_last_opened(c, r.last_opened)))
            row.addWidget(QLabel(c.t("status_ready" if r.status == "ready" else "status_analysis")))
            p.box.addLayout(row)
        self.root.addWidget(p)

        if c.update and c.update.available:
            b = Panel()
            row = QHBoxLayout()
            row.addWidget(QLabel("⟳  " + c.t("update_available", v=c.update.version)), 1)
            btn = QPushButton(c.t("update_now")); btn.setObjectName("primary")
            btn.clicked.connect(lambda: c.window.go(5))
            row.addWidget(btn)
            b.box.addLayout(row)
            self.root.addWidget(b)
        self.root.addStretch()


# ------------------------------------------------------------------ new project
class NewProjectPage(Page):
    PKGS = ["http", "provider", "supabase_flutter", "firebase_core", "google_sign_in"]

    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("new_project"), c.t("new_project_sub"))
        body = QHBoxLayout()
        self.root.addLayout(body, 1)

        form = Panel()
        self.name = QLineEdit("my_flutter_app"); self.name.setLayoutDirection(Qt.LeftToRight)
        self.dir = QLineEdit(c.settings.projects_dir); self.dir.setLayoutDirection(Qt.LeftToRight)
        browse = QPushButton(c.t("browse")); browse.clicked.connect(self.browse)
        form.box.addWidget(QLabel(c.t("project_name"))); form.box.addWidget(self.name)
        form.box.addWidget(QLabel(c.t("save_path")))
        row = QHBoxLayout(); row.addWidget(self.dir, 1); row.addWidget(browse); form.box.addLayout(row)

        form.box.addWidget(QLabel(c.t("platforms")))
        self.plat = {}
        row = QHBoxLayout()
        for k, on in (("android", True), ("windows", True), ("web", False)):
            self.plat[k] = QCheckBox(k.capitalize()); self.plat[k].setChecked(on); row.addWidget(self.plat[k])
        row.addStretch(); form.box.addLayout(row)

        form.box.addWidget(QLabel(c.t("packages")))
        self.pkg = {}
        grid = QGridLayout()
        for i, k in enumerate(self.PKGS):
            self.pkg[k] = QCheckBox(k); self.pkg[k].setChecked(k in ("http", "provider"))
            grid.addWidget(self.pkg[k], i // 3, i % 3)
        form.box.addLayout(grid)
        self.extra = QLineEdit(); self.extra.setLayoutDirection(Qt.LeftToRight)
        self.extra.setPlaceholderText(c.t("extra_packages"))
        form.box.addWidget(self.extra)

        form.box.addWidget(QLabel(c.t("starter_pages")))
        self.starter = {k: QCheckBox(k.capitalize()) for k in ("login", "dashboard")}
        row = QHBoxLayout()
        for cb in self.starter.values():
            row.addWidget(cb)
        row.addStretch(); form.box.addLayout(row)

        form.box.addWidget(QLabel(c.t("after_create")))
        self.post = {"pub_get": QCheckBox("flutter pub get"), "analyze": QCheckBox("flutter analyze"),
                     "vscode": QCheckBox(c.t("open_vscode")), "run": QCheckBox("flutter run")}
        for k in ("pub_get", "analyze", "vscode"):
            self.post[k].setChecked(True)
        grid = QGridLayout()
        for i, cb in enumerate(self.post.values()):
            grid.addWidget(cb, i // 2, i % 2)
        form.box.addLayout(grid)
        form.box.addStretch()
        self.btn = QPushButton(c.t("create_project")); self.btn.setObjectName("primary")
        self.btn.clicked.connect(self.create)
        form.box.addWidget(self.btn)

        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(form)
        body.addWidget(scroll, 3)

        prog = Panel()
        t = QLabel(c.t("progress")); t.setObjectName("big"); prog.box.addWidget(t)
        self.steps = []
        for i in range(1, 8):
            lab = QLabel(f"{ICON['pending']}  {c.t('step_%d' % i)}")
            self.steps.append(lab); prog.box.addWidget(lab)
        self.console = QPlainTextEdit(); self.console.setObjectName("console"); self.console.setReadOnly(True)
        self.console.setLayoutDirection(Qt.LeftToRight)
        prog.box.addWidget(self.console, 1)
        body.addWidget(prog, 2)

    def browse(self):
        d = QFileDialog.getExistingDirectory(self, self.ctx.t("save_path"), self.dir.text())
        if d:
            self.dir.setText(d)

    def _set_step(self, i, state):
        self.steps[i - 1].setText(f"{ICON[state]}  {self.ctx.t('step_%d' % i)}")

    def create(self):
        c = self.ctx
        extras = [e.strip() for e in self.extra.text().split(",") if e.strip()]
        opts = pm.CreateOptions(
            name=self.name.text().strip(), dir=self.dir.text().strip(),
            platforms=[k for k, cb in self.plat.items() if cb.isChecked()],
            packages=[k for k, cb in self.pkg.items() if cb.isChecked()] + extras,
            starter_pages=[k for k, cb in self.starter.items() if cb.isChecked()],
            pub_get=self.post["pub_get"].isChecked(), analyze=self.post["analyze"].isChecked(),
            vscode=self.post["vscode"].isChecked(), run=self.post["run"].isChecked())
        self.console.clear()
        for i in range(1, 8):
            self._set_step(i, "pending")
        self.btn.setEnabled(False)

        def job(emit):
            return pm.create(c.settings, opts, lambda i, st, out=None: emit((i, st, out)))

        c.start(Worker(job), self.on_event, self.on_done, self.on_fail)

    def on_event(self, ev):
        i, state, out = ev
        self._set_step(i, state)
        if out:
            self.console.appendPlainText(out.rstrip("\n"))

    def on_done(self, rec):
        self.btn.setEnabled(True)
        self.ctx.refresh_projects()
        QMessageBox.information(self, self.ctx.t("new_project"), self.ctx.t("project_created"))

    def on_fail(self, err):
        self.btn.setEnabled(True)
        show_error(self, err, self.ctx.t("error"))


# ------------------------------------------------------------------ generator
class GeneratorPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        self.current = None
        page_header(self.root, c.t("generator"), c.t("generator_sub"))
        body = QHBoxLayout(); self.root.addLayout(body, 1)

        form = Panel()
        self.kind = QComboBox()
        for k, d in generator.REGISTRY.items():
            self.kind.addItem(d["title"], k)
        self.cls = QLineEdit(); self.cls.setLayoutDirection(Qt.LeftToRight)
        self.file = QLineEdit(); self.file.setLayoutDirection(Qt.LeftToRight)
        self.stateful = QRadioButton("StatefulWidget"); self.stateless = QRadioButton("StatelessWidget")
        self.stateful.setChecked(True)
        grp = QButtonGroup(self); grp.addButton(self.stateful); grp.addButton(self.stateless)
        for label, w in ((c.t("code_type"), self.kind), (c.t("class_name"), self.cls), (c.t("file_name"), self.file)):
            form.box.addWidget(QLabel(label)); form.box.addWidget(w)
        form.box.addWidget(QLabel(c.t("widget_type")))
        row = QHBoxLayout(); row.addWidget(self.stateful); row.addWidget(self.stateless); form.box.addLayout(row)
        form.box.addWidget(QLabel(c.t("options")))
        self.opts_box = QVBoxLayout(); form.box.addLayout(self.opts_box)
        form.box.addStretch()
        gen = QPushButton("⚡ " + c.t("generate")); gen.setObjectName("primary"); gen.clicked.connect(self.generate)
        form.box.addWidget(gen)
        body.addWidget(form, 2)

        right = Panel()
        self.code = QPlainTextEdit(); self.code.setObjectName("code"); self.code.setReadOnly(True)
        self.code.setLayoutDirection(Qt.LeftToRight)
        right.box.addWidget(self.code, 1)
        row = QHBoxLayout()
        copy = QPushButton(c.t("copy")); copy.clicked.connect(self.copy)
        self.proj = QComboBox()
        save = QPushButton(c.t("save_to_project")); save.clicked.connect(self.save)
        row.addWidget(copy); row.addWidget(self.proj, 1); row.addWidget(save)
        right.box.addLayout(row)
        body.addWidget(right, 3)

        self.opt_cbs = {}
        self.kind.currentIndexChanged.connect(self.on_kind)
        self.on_kind()
        self.refresh()

    def set_kind(self, kind):
        i = self.kind.findData(kind)
        if i >= 0:
            self.kind.setCurrentIndex(i)

    def on_kind(self):
        d = generator.REGISTRY[self.kind.currentData()]
        self.cls.setText(d["default_class"]); self.file.setText(d["default_file"])
        self.stateless.setEnabled(not d["requires_stateful"])
        if d["requires_stateful"]:
            self.stateful.setChecked(True)
        _clear(self.opts_box)
        self.opt_cbs = {}
        for k, default in d["options"].items():
            cb = QCheckBox(self.ctx.t("opt_" + k)); cb.setChecked(default)
            self.opt_cbs[k] = cb; self.opts_box.addWidget(cb)
        self.current = None; self.code.clear()

    def refresh(self):
        self.proj.clear()
        self.proj.addItem(self.ctx.t("choose_project"), None)
        for r in self.ctx.projects:
            self.proj.addItem(r.name, r.path)

    def generate(self):
        try:
            self.current = generator.generate(
                self.kind.currentData(), self.cls.text(), self.file.text(), self.stateful.isChecked(),
                {k: cb.isChecked() for k, cb in self.opt_cbs.items()})
            self.code.setPlainText(self.current.code)
        except StudioError as e:
            show_error(self, e, self.ctx.t("error"))

    def copy(self):
        if self.current:
            QApplication.clipboard().setText(self.current.code)

    def save(self):
        path = self.proj.currentData()
        if not self.current or not path:
            return
        try:
            try:
                generator.save_to_project(path, self.current)
            except StudioError as e:
                if e.code != "E_EXISTS":
                    raise
                if QMessageBox.question(self, "", self.ctx.t("overwrite_q")) != QMessageBox.Yes:
                    return
                generator.save_to_project(path, self.current, overwrite=True)
            QMessageBox.information(self, "", self.ctx.t("saved"))
        except StudioError as e:
            show_error(self, e, self.ctx.t("error"))


# ------------------------------------------------------------------ library
class LibraryPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        page_header(self.root, ctx.t("library"), ctx.t("library_sub"))
        grid = QGridLayout()
        for i, (k, d) in enumerate(generator.REGISTRY.items()):
            p = Panel()
            t = QLabel(d["title"]); t.setObjectName("big")
            f = QLabel(d["default_file"]); f.setObjectName("muted")
            b = QPushButton(ctx.t("use_template")); b.clicked.connect(lambda _=False, kk=k: ctx.window.open_generator(kk))
            p.box.addWidget(t); p.box.addWidget(f); p.box.addWidget(b)
            grid.addWidget(p, i // 3, i % 3)
        self.root.addLayout(grid)
        self.root.addStretch()


# ------------------------------------------------------------------ previous projects
class ProjectsPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        page_header(self.root, ctx.t("projects_title"), ctx.t("projects_sub"))
        row = QHBoxLayout()
        self.search = QLineEdit(); self.search.setPlaceholderText(ctx.t("search"))
        self.search.textChanged.connect(self.refresh)
        new = QPushButton("+ " + ctx.t("new_project")); new.setObjectName("primary")
        new.clicked.connect(lambda: ctx.window.go(1))
        row.addWidget(self.search, 1); row.addWidget(new)
        self.root.addLayout(row)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([ctx.t("projects"), ctx.t("save_path"), ctx.t("platform_col"),
                                              ctx.t("last_opened"), "", ctx.t("actions")])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.root.addWidget(self.table, 1)
        self.refresh()

    def refresh(self):
        c = self.ctx
        q = self.search.text().lower()
        recs = [r for r in c.projects if q in r.name.lower()]
        self.table.setRowCount(len(recs))
        for row, r in enumerate(recs):
            vals = [r.name, r.path, " + ".join(p.capitalize() for p in r.platforms),
                    _last_opened(c, r.last_opened), c.t("status_ready" if r.status == "ready" else "status_analysis")]
            for col, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if col == 1:
                    it.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                self.table.setItem(row, col, it)
            cell = QWidget(); h = QHBoxLayout(cell); h.setContentsMargins(4, 2, 4, 2)
            for label, fn, obj in ((c.t("run"), self.run_project, ""), (c.t("analyze"), self.analyze, ""),
                                   ("VS Code", self.vscode, ""), ("✕", self.remove, "danger")):
                b = QPushButton(label)
                if obj:
                    b.setObjectName(obj); b.setToolTip(c.t("remove"))
                b.clicked.connect(lambda _=False, f=fn, rec=r: f(rec))
                h.addWidget(b)
            self.table.setCellWidget(row, 5, cell)
            self.table.setRowHeight(row, 46)

    def run_project(self, r):
        try:
            SdkRunner(self.ctx.settings.flutter_sdk).run(r.path)
            pm.touch(r.path); self.ctx.refresh_projects()
        except StudioError as e:
            show_error(self, e, self.ctx.t("error"))

    def vscode(self, r):
        try:
            pm.open_in_vscode(self.ctx.settings, r.path); self.ctx.refresh_projects()
        except OSError as e:
            show_error(self, e, self.ctx.t("error"))

    def remove(self, r):
        pm.remove(r.path); self.ctx.refresh_projects()

    def analyze(self, r):
        c = self.ctx
        w = Worker(lambda emit: SdkRunner(c.settings.flutter_sdk).analyze(r.path))
        c.start(w, on_done=lambda res: self.analysis_done(r, res), on_fail=lambda e: show_error(self, e, c.t("error")))

    def analysis_done(self, r, res):
        clean, n, out = res
        pm.set_status(r.path, "ready" if clean else "analysis")
        self.ctx.refresh_projects()
        box = QMessageBox(self)
        box.setWindowTitle(r.name)
        box.setText(self.ctx.t("analysis_clean") if clean else self.ctx.t("analysis_issues", n=n))
        box.setDetailedText(out[-4000:])
        box.exec()


# ------------------------------------------------------------------ settings
class SettingsPage(Page):
    ROWS = [("flutter_sdk", "flutter_sdk", "dir"), ("dart_sdk", "dart_sdk", "dir"), ("vscode", "vscode", "file"),
            ("android_studio", "android_studio", "file"), ("github_repo", "github_repo", None),
            ("projects_dir", "projects_dir", "dir")]

    def __init__(self, ctx):
        super().__init__(ctx)
        c, s = ctx, ctx.settings
        page_header(self.root, c.t("settings"), c.t("settings_sub"))
        p = Panel(); self.root.addWidget(p)
        grid = QGridLayout(); p.box.addLayout(grid)
        self.edits, self.checks = {}, {}
        for r, (field, label, kind) in enumerate(self.ROWS):
            grid.addWidget(QLabel(c.t(label)), r, 0)
            e = QLineEdit(getattr(s, field)); e.setLayoutDirection(Qt.LeftToRight)
            self.edits[field] = e; grid.addWidget(e, r, 1)
            chk = QLabel(); self.checks[field] = chk; grid.addWidget(chk, r, 2)
            if kind:
                b = QPushButton(c.t("browse")); b.clicked.connect(lambda _=False, f=field, k=kind: self.browse(f, k))
                grid.addWidget(b, r, 3)
        grid.setColumnStretch(1, 1)
        self.auto = QCheckBox(c.t("auto_update")); self.auto.setChecked(s.auto_update); p.box.addWidget(self.auto)
        self.lang = QComboBox(); self.lang.addItem("العربية (RTL)", "ar"); self.lang.addItem("English (LTR)", "en")
        self.lang.setCurrentIndex(self.lang.findData(s.language))
        self.theme = QComboBox(); self.theme.addItem(c.t("light"), "light"); self.theme.addItem(c.t("dark"), "dark")
        self.theme.setCurrentIndex(self.theme.findData(s.theme))
        for label, w in ((c.t("language"), self.lang), (c.t("theme"), self.theme)):
            row = QHBoxLayout(); row.addWidget(QLabel(label)); row.addWidget(w, 1); p.box.addLayout(row)
        self.save_button = QPushButton(c.t("save_settings"))
        self.save_button.setObjectName("primary")
        self.save_button.clicked.connect(self.save)
        p.box.addWidget(self.save_button)
        self.root.addStretch()
        self.update_checks()
        for e in self.edits.values():
            e.textChanged.connect(self.update_checks)

    def browse(self, field, kind):
        cur = self.edits[field].text()
        if kind == "dir":
            v = QFileDialog.getExistingDirectory(self, "", cur)
        else:
            v, _ = QFileDialog.getOpenFileName(self, "", cur, "Executable (*.exe)")
        if v:
            self.edits[field].setText(os.path.normpath(v))

    def collect(self):
        s = Settings(**{f: e.text().strip() for f, e in self.edits.items()})
        s.auto_update = self.auto.isChecked(); s.language = self.lang.currentData(); s.theme = self.theme.currentData()
        return s

    def update_checks(self):
        ok = self.collect().check()
        for f, lab in self.checks.items():
            if f in ok:
                lab.setText("✔" if ok[f] else "✘")
                lab.setStyleSheet("color:#10b981" if ok[f] else "color:#dc2626")

    def save(self):
        try:
            changed = self.ctx.save_settings(self.collect())
        except OSError as e:
            show_error(self, e, self.ctx.t("error"))
            return
        if changed:
            self.ctx.window.rebuild()
            self.ctx.window.pages[6].show_saved_feedback()
        else:
            self.ctx.window.projects_changed()
            self.show_saved_feedback()

    def show_saved_feedback(self):
        self.save_button.setText("✔ " + self.ctx.t("saved"))
        self.save_button.setObjectName("success")
        self.save_button.setEnabled(False)
        self.save_button.style().unpolish(self.save_button)
        self.save_button.style().polish(self.save_button)
        QTimer.singleShot(1500, self._reset_save_button)

    def _reset_save_button(self):
        self.save_button.setText(self.ctx.t("save_settings"))
        self.save_button.setObjectName("primary")
        self.save_button.setEnabled(True)
        self.save_button.style().unpolish(self.save_button)
        self.save_button.style().polish(self.save_button)


# ------------------------------------------------------------------ updates
class UpdatesPage(Page):
    def refresh(self):
        c = self.ctx
        _clear(self.root)
        page_header(self.root, c.t("updates"), c.t("updates_sub"))
        p = Panel()
        row = QHBoxLayout()
        row.addWidget(QLabel(f"{c.t('current_version')}: <b>{updater.APP_VERSION}</b>"), 1)
        self.check_btn = QPushButton(c.t("check_now")); self.check_btn.clicked.connect(self.check)
        row.addWidget(self.check_btn)
        p.box.addLayout(row)
        self.root.addWidget(p)
        self.status = QLabel(); self.status.setWordWrap(True); self.root.addWidget(self.status)
        info = c.update
        if info and info.available:
            d = Panel()
            big = QLabel(f"{updater.APP_VERSION}  →  <b style='color:#10b981'>{info.version}</b>"); big.setObjectName("big")
            d.box.addWidget(big)
            d.box.addWidget(QLabel(f"{c.t('update_size')}: {fmt_bytes(info.size) if info.size else '?'}"))
            d.box.addWidget(QLabel(f"{c.t('release_date')}: {info.date}"))
            d.box.addWidget(QLabel("SHA-256: " + info.sha256[:16] + "…"))
            d.box.addWidget(QLabel(c.t("whats_new")))
            for n in info.notes:
                d.box.addWidget(QLabel("•  " + n))
            note = QLabel(c.t("backup_note")); note.setObjectName("muted"); d.box.addWidget(note)
            go = QPushButton(c.t("update_now")); go.setObjectName("primary"); go.clicked.connect(self.open_dialog)
            d.box.addWidget(go)
            self.root.addWidget(d)
        elif info:
            self.status.setText("✔ " + c.t("up_to_date"))
        self.root.addStretch()

    def check(self):
        c = self.ctx
        self.check_btn.setEnabled(False); self.status.setText("…")
        w = Worker(lambda emit: updater.check(c.settings))
        c.start(w, on_done=self.on_checked, on_fail=self.on_check_fail)

    def on_checked(self, info):
        self.ctx.update = info
        self.ctx.window.update_changed()

    def on_check_fail(self, err):
        self.refresh()
        self.status.setText("✘ " + err.message + (f"\n{err.detail}" if err.detail else ""))

    def open_dialog(self):
        UpdateDialog(self.ctx, self.ctx.update, self).exec()


class UpdateDialog(QDialog):
    def __init__(self, ctx, info, parent=None):
        super().__init__(parent)
        self.ctx, self.info, self.running = ctx, info, False
        self.cancel_ev = threading.Event()
        self.setWindowTitle(ctx.t("update_available", v=info.version)); self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        self.title = QLabel(ctx.t("update_available", v=info.version)); self.title.setObjectName("big")
        lay.addWidget(self.title)
        self.percent = QLabel("0%"); self.percent.setObjectName("h1"); self.percent.setAlignment(Qt.AlignCenter)
        self.bar = QProgressBar(); self.stats = QLabel(); self.stats.setAlignment(Qt.AlignCenter)
        self.phase = QLabel(ctx.t("backup_note")); self.phase.setObjectName("muted"); self.phase.setWordWrap(True)
        for w in (self.percent, self.bar, self.stats):
            w.hide(); lay.addWidget(w)
        lay.addWidget(self.phase)
        row = QHBoxLayout()
        self.go = QPushButton(ctx.t("update_now")); self.go.setObjectName("primary"); self.go.clicked.connect(self.start)
        self.later = QPushButton(ctx.t("later")); self.later.clicked.connect(self.reject)
        row.addWidget(self.go); row.addWidget(self.later); lay.addLayout(row)

    def start(self):
        c = self.ctx
        self.running = True
        self.go.hide(); self.later.setText(c.t("cancel_download"))
        for w in (self.percent, self.bar, self.stats):
            w.show()
        self.title.setText(c.t("downloading"))
        info, cancel = self.info, self.cancel_ev

        def job(emit):
            updater.run_pipeline(info, lambda p: emit(("p", p)), cancel, lambda ph: emit(("phase", ph)))

        c.start(Worker(job), self.on_event, self.on_done, self.on_fail)

    def on_event(self, ev):
        kind, v = ev
        c = self.ctx
        if kind == "p":
            self.percent.setText(f"{v.percent}%"); self.bar.setValue(v.percent)
            self.stats.setText(f"{c.t('downloaded')}: {fmt_bytes(v.downloaded)} / {fmt_bytes(v.total)}   |   "
                               f"{c.t('speed')}: {v.bytes_per_sec / 1048576:.1f} MB/s   |   "
                               f"{c.t('remaining')}: {fmt_seconds(v.remaining_seconds)}")
        else:
            self.title.setText({"downloading": c.t("downloading"), "verifying": c.t("verifying"),
                                "backup": c.t("backup_note"), "installing": c.t("installing")}[v])
            if v in ("verifying", "backup", "installing"):
                self.later.setEnabled(False)   # too late to cancel

    def on_done(self, _):
        QApplication.quit()   # the installer script takes over and restarts the app

    def on_fail(self, err):
        self.running = False
        if err.code != "E_CANCEL":
            show_error(self, err, self.ctx.t("error"))
        self.reject()

    def reject(self):
        if self.running:
            self.cancel_ev.set()   # worker raises E_CANCEL, on_fail closes the dialog
        else:
            super().reject()


# ------------------------------------------------------------------ about
class AboutPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        page_header(self.root, ctx.t("about"), ctx.t("about_text"))
        p = Panel(); p.box.addWidget(QLabel("Flutter Code Generator Studio"))
        p.box.addWidget(QLabel(f"v{updater.APP_VERSION}"))
        actions = QHBoxLayout()
        developer = QPushButton(ctx.t("developer"))
        developer.clicked.connect(self.show_developer_info)
        whatsapp = QPushButton(ctx.t("whatsapp"))
        whatsapp.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://wa.me/249906840981"))
        )
        actions.addWidget(developer)
        actions.addWidget(whatsapp)
        p.box.addLayout(actions)
        self.root.addWidget(p)
        self.root.addStretch()

    def show_developer_info(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(self.ctx.t("developer"))
        dialog.setMinimumWidth(520)
        layout = QVBoxLayout(dialog)
        info = QLabel(self.ctx.t("developer_info"))
        info.setWordWrap(True)
        info.setTextFormat(Qt.RichText)
        layout.addWidget(info)
        close = QPushButton(self.ctx.t("close"))
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        dialog.exec()
