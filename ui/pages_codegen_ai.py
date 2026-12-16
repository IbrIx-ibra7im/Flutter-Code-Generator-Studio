"""Code Generator Engine, 13 Templates & Responsive, Project Explorer, Testing, and AI Assistant."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QTabWidget,
    QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget,
)

from core import (
    ai_assistant, code_generator, generator, project_manager as pm,
    template_engine, testing_manager,
)
from core.errors import StudioError
from core.sdk_runner import SdkRunner
from .common import Panel, Worker, page_header, show_error
from .pages import Page, _clear


# ------------------------------------------------------------------ Code Generator Engine
class CodeGeneratorEnginePage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("generator"), c.t("generator_sub"))

        tabs = QTabWidget()
        self.root.addWidget(tabs, 1)

        # ---- Tab 1: Full Project Code Generator Engine (Page 12) ----
        full_tab = QWidget()
        ft_lay = QHBoxLayout(full_tab)

        # Left: Code Preview & Diff
        prev_p = Panel()
        hdr = QHBoxLayout()
        self.file_lbl = QLabel("<b>lib/main.dart</b>")
        self.diff_btn = QPushButton("معاينة الفروقات Diff قبل الكتابة" if c.rtl else "Preview Diff Before Write")
        self.diff_btn.clicked.connect(self.toggle_diff)
        self.showing_diff = False
        hdr.addWidget(self.file_lbl, 1)
        hdr.addWidget(self.diff_btn)
        prev_p.box.addLayout(hdr)

        self.code_view = QPlainTextEdit()
        self.code_view.setObjectName("code")
        self.code_view.setReadOnly(True)
        prev_p.box.addWidget(self.code_view, 1)
        ft_lay.addWidget(prev_p, 3)

        # Middle: Generated Project File Tree
        tree_p = Panel()
        self.files_count_lbl = QLabel("<b>ملفات المشروع</b>")
        tree_p.box.addWidget(self.files_count_lbl)
        self.file_list = QListWidget()
        self.file_list.currentTextChanged.connect(self.on_file_selected)
        tree_p.box.addWidget(self.file_list, 1)
        ft_lay.addWidget(tree_p, 2)

        # Right: State Management + Platforms + Actions
        ctrl_col = QVBoxLayout()
        sm_p = Panel()
        sm_p.box.addWidget(QLabel("<b>إدارة الحالة</b>" if c.rtl else "<b>State Management</b>"))
        self.sm_radios = {}
        for sm in code_generator.STATE_MANAGERS:
            r = QRadioButton(sm)
            r.toggled.connect(self.on_sm_changed)
            self.sm_radios[sm] = r
            sm_p.box.addWidget(r)
        ctrl_col.addWidget(sm_p)

        plat_p = Panel()
        plat_p.box.addWidget(QLabel("<b>المنصات</b>" if c.rtl else "<b>Platforms</b>"))
        self.plat_cbs = {}
        for pl in code_generator.PLATFORMS:
            cb = QCheckBox(pl)
            self.plat_cbs[pl.lower()] = cb
            plat_p.box.addWidget(cb)
        ctrl_col.addWidget(plat_p)

        act_p = Panel()
        act_p.box.addWidget(QLabel("<b>الإجراءات</b>" if c.rtl else "<b>Actions</b>"))
        self.out_dir_ed = QLineEdit()
        self.out_dir_ed.setPlaceholderText("مجلد المشروع الهدف..." if c.rtl else "Target Flutter project dir...")
        act_p.box.addWidget(self.out_dir_ed)
        b_browse = QPushButton(c.t("browse"))
        b_browse.clicked.connect(self.browse_dir)
        act_p.box.addWidget(b_browse)

        self.gen_proj_btn = QPushButton("⚡ توليد المشروع" if c.rtl else "⚡ Generate Project")
        self.gen_proj_btn.setObjectName("success")
        self.gen_proj_btn.clicked.connect(self.write_project)
        act_p.box.addWidget(self.gen_proj_btn)

        for lbl, fn in (
            ("pub get", lambda: self.run_sdk("pub_get")),
            ("flutter analyze", lambda: self.run_sdk("analyze")),
            ("فتح في VS Code" if c.rtl else "Open in VS Code", self.open_vscode),
        ):
            b = QPushButton(lbl)
            b.clicked.connect(fn)
            act_p.box.addWidget(b)
        ctrl_col.addWidget(act_p)
        ft_lay.addLayout(ctrl_col, 2)

        tabs.addTab(full_tab, "مولد المشروع الكامل (v2.0)" if c.rtl else "Full Project Engine (v2.0)")

        # ---- Tab 2: Quick Single-File Generator (Classic) ----
        single_tab = QWidget()
        st_lay = QHBoxLayout(single_tab)
        s_form = Panel()
        self.kind_cb = QComboBox()
        for k, d in generator.REGISTRY.items():
            self.kind_cb.addItem(d["title"], k)
        self.cls_ed = QLineEdit("LoginPage")
        self.fname_ed = QLineEdit("login_page.dart")
        self.sf_rad = QRadioButton("StatefulWidget")
        self.sl_rad = QRadioButton("StatelessWidget")
        self.sf_rad.setChecked(True)
        for lbl, w in ((c.t("code_type"), self.kind_cb), (c.t("class_name"), self.cls_ed), (c.t("file_name"), self.fname_ed)):
            s_form.box.addWidget(QLabel(lbl))
            s_form.box.addWidget(w)
        r_row = QHBoxLayout()
        r_row.addWidget(self.sf_rad)
        r_row.addWidget(self.sl_rad)
        s_form.box.addLayout(r_row)
        self.s_opts_box = QVBoxLayout()
        s_form.box.addLayout(self.s_opts_box)
        b_sgen = QPushButton("⚡ " + c.t("generate"))
        b_sgen.setObjectName("primary")
        b_sgen.clicked.connect(self.gen_single)
        s_form.box.addWidget(b_sgen)
        s_form.box.addStretch()
        st_lay.addWidget(s_form, 2)

        s_right = Panel()
        self.s_code = QPlainTextEdit()
        self.s_code.setObjectName("code")
        self.s_code.setReadOnly(True)
        s_right.box.addWidget(self.s_code, 1)
        st_lay.addWidget(s_right, 3)
        self.kind_cb.currentIndexChanged.connect(self._on_single_kind)
        self.s_opt_cbs = {}
        self._on_single_kind()
        tabs.addTab(single_tab, "مولد الملف الواحد" if c.rtl else "Single Template")

        self.generated_files: dict[str, str] = {}
        self._loading = False
        self.refresh()

    def set_kind(self, kind: str):
        i = self.kind_cb.findData(kind)
        if i >= 0:
            self.kind_cb.setCurrentIndex(i)

    def _on_single_kind(self):
        d = generator.REGISTRY[self.kind_cb.currentData()]
        self.cls_ed.setText(d["default_class"])
        self.fname_ed.setText(d["default_file"])
        self.sl_rad.setEnabled(not d["requires_stateful"])
        if d["requires_stateful"]:
            self.sf_rad.setChecked(True)
        _clear(self.s_opts_box)
        self.s_opt_cbs = {}
        for k, default in d["options"].items():
            cb = QCheckBox(self.ctx.t("opt_" + k))
            cb.setChecked(default)
            self.s_opt_cbs[k] = cb
            self.s_opts_box.addWidget(cb)

    def gen_single(self):
        try:
            g = generator.generate(
                self.kind_cb.currentData(), self.cls_ed.text(), self.fname_ed.text(),
                self.sf_rad.isChecked(), {k: cb.isChecked() for k, cb in self.s_opt_cbs.items()},
            )
            self.s_code.setPlainText(g.code)
        except StudioError as e:
            show_error(self, e, self.ctx.t("error"))

    def refresh(self):
        self._loading = True
        data = self.ctx.studio.data
        sm = data.get("state_management", "provider").capitalize()
        if sm.lower() == "getx":
            sm = "GetX"
        for k, r in self.sm_radios.items():
            r.setChecked(k.lower() == sm.lower())

        plats = set(data.get("platforms", []))
        for k, cb in self.plat_cbs.items():
            cb.setChecked(k in plats)

        if not self.out_dir_ed.text():
            proj_dir = data.get("project_path") or (self.ctx.projects[0].path if self.ctx.projects else "")
            self.out_dir_ed.setText(proj_dir)

        self.generated_files = code_generator.generate_project_files(data)
        self.files_count_lbl.setText(
            f"<b>{'ملفات المشروع' if self.ctx.rtl else 'Project Files'} · {len(self.generated_files)}</b>"
        )
        cur = self.file_list.currentItem().text() if self.file_list.currentItem() else "lib/main.dart"
        self.file_list.blockSignals(True)
        self.file_list.clear()
        for rel in sorted(self.generated_files.keys()):
            self.file_list.addItem(rel)
        items = self.file_list.findItems(cur, Qt.MatchExactly)
        if items:
            self.file_list.setCurrentItem(items[0])
        elif self.file_list.count() > 0:
            self.file_list.setCurrentRow(0)
        self.file_list.blockSignals(False)
        self.on_file_selected(self.file_list.currentItem().text() if self.file_list.currentItem() else "")
        self.gen_proj_btn.setEnabled(not self.ctx.codegen_locked)
        self._loading = False

    def on_sm_changed(self):
        if self._loading:
            return
        for k, r in self.sm_radios.items():
            if r.isChecked():
                self.ctx.studio.data["state_management"] = k.lower()
                self.ctx.refresh_studio()
                break

    def on_file_selected(self, rel_path: str):
        if not rel_path or rel_path not in self.generated_files:
            return
        self.file_lbl.setText(f"<b>{rel_path}</b>")
        content = self.generated_files[rel_path]
        if self.showing_diff:
            self.code_view.setPlainText(code_generator.compute_diff(self.out_dir_ed.text().strip(), rel_path, content))
        else:
            self.code_view.setPlainText(content)

    def toggle_diff(self):
        self.showing_diff = not self.showing_diff
        it = self.file_list.currentItem()
        if it:
            self.on_file_selected(it.text())

    def browse_dir(self):
        d = QFileDialog.getExistingDirectory(self, self.ctx.t("save_path"), self.out_dir_ed.text())
        if d:
            self.out_dir_ed.setText(d)

    def write_project(self):
        if self.ctx.codegen_locked:
            QMessageBox.critical(self, "Security", "Code generation is locked due to security policy.")
            return
        target = self.out_dir_ed.text().strip()
        if not target:
            QMessageBox.warning(self, self.ctx.t("error"), "Choose a target project directory first.")
            return
        written = code_generator.write_generated_project(target, self.generated_files)
        self.ctx.studio.data["project_path"] = target
        self.ctx.studio.save()
        QMessageBox.information(self, self.ctx.t("saved"), f"Generated {len(written)} files in:\n{target}")

    def run_sdk(self, cmd: str):
        target = self.out_dir_ed.text().strip()
        if not target:
            return
        w = Worker(lambda emit: testing_manager.run_flutter_tool(self.ctx.settings.flutter_sdk, target, cmd))
        self.ctx.start(w, on_done=lambda res: QMessageBox.information(self, cmd, f"Exit {res[0]}\n\n{res[1][-1200:]}"),
                       on_fail=lambda e: show_error(self, e, self.ctx.t("error")))

    def open_vscode(self):
        target = self.out_dir_ed.text().strip()
        if target:
            pm.open_in_vscode(self.ctx.settings, target)


# ------------------------------------------------------------------ Templates & Responsive Design
class TemplatesResponsivePage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("templates_title"), c.t("templates_sub"))

        # Responsive Design Panel
        resp_p = Panel()
        rh = QHBoxLayout()
        rh.addWidget(QLabel("<b>Desktop / Tablet / Mobile — Responsive Design</b>"))
        rh.addStretch()
        self.resp_cb = QCheckBox("تفعيل التصميم المتجاوب (LayoutBuilder)" if c.rtl else "Enable Responsive LayoutBuilder")
        self.resp_cb.toggled.connect(self.toggle_resp)
        rh.addWidget(self.resp_cb)
        resp_p.box.addLayout(rh)

        cards = QHBoxLayout()
        for dev, px, ar_d, en_d in template_engine.RESPONSIVE_BREAKPOINTS:
            box = Panel()
            t = QLabel(f"<b>{dev}</b>")
            t.setAlignment(Qt.AlignCenter)
            sub = QLabel(f"{px} · {ar_d if c.rtl else en_d}")
            sub.setObjectName("muted")
            sub.setAlignment(Qt.AlignCenter)
            box.box.addWidget(t)
            box.box.addWidget(sub)
            cards.addWidget(box)
        resp_p.box.addLayout(cards)
        self.root.addWidget(resp_p)

        # 13 Project Templates Grid
        tpl_p = Panel()
        tpl_p.box.addWidget(QLabel(f"<b>{'قوالب المشاريع الجاهزة · 13' if c.rtl else 'Ready Project Templates · 13'}</b>"))
        grid = QGridLayout()
        for idx, tpl in enumerate(template_engine.PROJECT_TEMPLATES):
            card = Panel()
            title = QLabel(f"<b>{tpl.name}</b>")
            desc = QLabel(tpl.description_ar if c.rtl else tpl.description_en)
            desc.setObjectName("muted")
            desc.setWordWrap(True)
            btn = QPushButton("تحميل القالب" if c.rtl else "Load Template")
            btn.setObjectName("primary")
            btn.clicked.connect(lambda _=False, tid=tpl.id: self.apply_template(tid))
            card.box.addWidget(title)
            card.box.addWidget(desc)
            card.box.addWidget(btn)
            grid.addWidget(card, idx // 4, idx % 4)
        tpl_p.box.addLayout(grid)
        self.root.addWidget(tpl_p, 1)
        self.refresh()

    def refresh(self):
        self.resp_cb.setChecked(bool(self.ctx.studio.data.get("responsive", {}).get("enabled", True)))

    def toggle_resp(self, on: bool):
        self.ctx.studio.data.setdefault("responsive", {})["enabled"] = on
        self.ctx.studio.save()

    def apply_template(self, tid: str):
        self.ctx.studio.snapshot()
        self.ctx.studio.data = template_engine.build_project_from_template(tid)
        self.ctx.studio._ensure_valid_selection()
        self.ctx.refresh_studio()
        QMessageBox.information(self, self.ctx.t("templates_title"), f"Loaded template: {tid}")
        if self.ctx.window:
            self.ctx.window.go_to_key("nav_visual_builder")


# ------------------------------------------------------------------ Project Explorer & Architecture
class ProjectExplorerPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("explorer_title"), c.t("explorer_sub"))

        cols = QHBoxLayout()
        self.root.addLayout(cols, 1)

        # Left: Live Project Files Explorer
        exp_p = Panel()
        exp_p.box.addWidget(QLabel("<b>ملفات المشروع</b>" if c.rtl else "<b>Project Files</b>"))
        top_r = QHBoxLayout()
        self.dir_ed = QLineEdit()
        b_br = QPushButton(c.t("browse"))
        b_br.clicked.connect(self.browse)
        b_ref = QPushButton("↻")
        b_ref.clicked.connect(self.refresh)
        top_r.addWidget(self.dir_ed, 1)
        top_r.addWidget(b_br)
        top_r.addWidget(b_ref)
        exp_p.box.addLayout(top_r)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemClicked.connect(self.on_file_clicked)
        exp_p.box.addWidget(self.tree, 1)
        cols.addWidget(exp_p, 2)

        # Middle: File Viewer
        view_p = Panel()
        self.cur_file_lbl = QLabel("<b>File Viewer</b>")
        view_p.box.addWidget(self.cur_file_lbl)
        self.viewer = QPlainTextEdit()
        self.viewer.setObjectName("code")
        self.viewer.setReadOnly(True)
        view_p.box.addWidget(self.viewer, 1)
        cols.addWidget(view_p, 3)

        # Right: Architecture & Implementation Phases (Page 16)
        arch_p = Panel()
        arch_p.box.addWidget(QLabel("<b>الهيكلة ومراحل التنفيذ</b>" if c.rtl else "<b>Modular Architecture & Phases</b>"))
        arch_txt = QPlainTextEdit(
            "FlutterCodeGeneratorStudio/\n"
            "├── main.py\n"
            "├── core/\n"
            "│   ├── studio_state.py        [✔]\n"
            "│   ├── widget_library.py (64) [✔]\n"
            "│   ├── screen_manager.py      [✔]\n"
            "│   ├── action_manager.py (20) [✔]\n"
            "│   ├── navigation_builder.py  [✔]\n"
            "│   ├── database_manager.py    [✔]\n"
            "│   ├── firebase_supabase.py   [✔]\n"
            "│   ├── api_manager.py         [✔]\n"
            "│   ├── github_manager.py      [✔]\n"
            "│   ├── code_generator.py      [✔]\n"
            "│   ├── template_engine.py(13) [✔]\n"
            "│   ├── ai_assistant.py        [✔]\n"
            "│   ├── testing_manager.py     [✔]\n"
            "│   ├── licensing.py           [✔]\n"
            "│   ├── security.py            [✔]\n"
            "│   └── updater.py             [✔]\n"
            "└── templates/widgets/       [✔]\n\n"
            "ملاحظة تقنية — المعاينة:\n"
            "المعاينة السريعة داخل البرنامج تتم عبر محاكاة تفاعلية (Drag & Drop).\n"
            "المعاينة الحقيقية الكاملة تتم بتشغيل flutter run عبر الاختبار والتصحيح."
        )
        arch_txt.setObjectName("code")
        arch_txt.setReadOnly(True)
        arch_p.box.addWidget(arch_txt, 1)
        cols.addWidget(arch_p, 2)

        self.refresh()

    def browse(self):
        d = QFileDialog.getExistingDirectory(self, "", self.dir_ed.text())
        if d:
            self.dir_ed.setText(d)
            self.refresh()

    def refresh(self):
        d = self.dir_ed.text().strip() or self.ctx.studio.data.get("project_path", "") or os.getcwd()
        self.dir_ed.setText(d)
        self.tree.clear()
        if not os.path.isdir(d):
            return
        root_it = QTreeWidgetItem([os.path.basename(d) or d])
        for entry in sorted(os.listdir(d)):
            if entry.startswith(".") or entry in ("__pycache__", "build"):
                continue
            full = os.path.join(d, entry)
            ch = QTreeWidgetItem([entry])
            ch.setData(0, Qt.UserRole, full)
            if os.path.isdir(full):
                for sub in sorted(os.listdir(full))[:50]:
                    sfull = os.path.join(full, sub)
                    sub_it = QTreeWidgetItem([sub])
                    sub_it.setData(0, Qt.UserRole, sfull)
                    ch.addChild(sub_it)
            root_it.addChild(ch)
        self.tree.addTopLevelItem(root_it)
        root_it.setExpanded(True)

    def on_file_clicked(self, item: QTreeWidgetItem):
        p = item.data(0, Qt.UserRole)
        if p and os.path.isfile(p):
            self.cur_file_lbl.setText(f"<b>{p}</b>")
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    self.viewer.setPlainText(f.read(100_000))
            except OSError as e:
                self.viewer.setPlainText(str(e))


# ------------------------------------------------------------------ Testing & Debugging
class TestingDebuggingPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("testing_title"), c.t("testing_sub"))

        # Toolbar
        bar = Panel()
        bh = QHBoxLayout()
        bar.box.addLayout(bh)
        for lbl, cmd in (
            ("flutter doctor", "doctor"),
            ("flutter analyze", "analyze"),
            ("flutter test", "test"),
            ("pub get", "pub_get"),
            ("Build APK", "build_apk"),
            ("Build Windows", "build_windows"),
            ("Build Web", "build_web"),
        ):
            b = QPushButton(lbl)
            if cmd == "analyze":
                b.setObjectName("success")
            b.clicked.connect(lambda _=False, cc=cmd: self.run_cli(cc))
            bh.addWidget(b)
        bh.addStretch()
        self.root.addWidget(bar)

        mid = QHBoxLayout()
        self.root.addLayout(mid, 2)

        # Console
        con_p = Panel()
        con_p.box.addWidget(QLabel("<b>سجل المخرجات Console</b>" if c.rtl else "<b>Console Output</b>"))
        self.console = QPlainTextEdit()
        self.console.setObjectName("console")
        self.console.setReadOnly(True)
        con_p.box.addWidget(self.console, 1)
        mid.addWidget(con_p, 3)

        # Project Health Checks
        hc_p = Panel()
        hc_p.box.addWidget(QLabel("<b>فحوصات المشروع</b>" if c.rtl else "<b>Project Health Checks</b>"))
        self.hc_tbl = QTableWidget(0, 3)
        self.hc_tbl.setHorizontalHeaderLabels(["Check", "Status", "Detail"])
        self.hc_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        hc_p.box.addWidget(self.hc_tbl, 1)
        b_hc = QPushButton("تشغيل كل الفحوصات" if c.rtl else "Run All Checks")
        b_hc.setObjectName("primary")
        b_hc.clicked.connect(self.run_checks)
        hc_p.box.addWidget(b_hc)
        mid.addWidget(hc_p, 2)

        # Errors & Warnings Table
        err_p = Panel()
        eh = QHBoxLayout()
        eh.addWidget(QLabel("<b>الأخطاء والتحذيرات</b>" if c.rtl else "<b>Errors & Warnings</b>"))
        eh.addStretch()
        exp_btn = QPushButton(c.t("export"))
        exp_btn.clicked.connect(self.export_log)
        eh.addWidget(exp_btn)
        err_p.box.addLayout(eh)

        self.err_tbl = QTableWidget(0, 4)
        self.err_tbl.setHorizontalHeaderLabels(["الشدة", "الملف", "الوصف", "الإجراء"] if c.rtl else ["Severity", "File", "Message", "Action"])
        self.err_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        err_p.box.addWidget(self.err_tbl, 1)
        self.root.addWidget(err_p, 1)

        self.issues: list[testing_manager.AnalyzeIssue] = []
        self.run_checks()

    def _target_dir(self) -> str:
        return self.ctx.studio.data.get("project_path") or (self.ctx.projects[0].path if self.ctx.projects else "")

    def run_cli(self, cmd: str):
        self.console.clear()
        self.console.appendPlainText(f"$ flutter {cmd.replace('_', ' ')} ...")
        tdir = self._target_dir()
        w = Worker(lambda emit: testing_manager.run_flutter_tool(
            self.ctx.settings.flutter_sdk, tdir, cmd, on_output=lambda line: emit(line)
        ))
        self.ctx.start(w, on_progress=lambda ln: self.console.appendPlainText(ln.rstrip("\n")),
                       on_done=self._on_cli_done, on_fail=lambda e: show_error(self, e, self.ctx.t("error")))

    def _on_cli_done(self, res):
        _code, out = res
        self.issues = testing_manager.parse_analyze_output(out)
        self.err_tbl.setRowCount(len(self.issues))
        for r, iss in enumerate(self.issues):
            self.err_tbl.setItem(r, 0, QTableWidgetItem(iss.severity))
            self.err_tbl.setItem(r, 1, QTableWidgetItem(f"{iss.file_path}:{iss.line}"))
            self.err_tbl.setItem(r, 2, QTableWidgetItem(iss.message))
            lbl = "إنشاء الشاشة" if iss.fix_kind == "create_screen" else "إصلاح تلقائي"
            btn = QPushButton(lbl)
            btn.clicked.connect(lambda _=False, ii=iss: self.fix_issue(ii))
            self.err_tbl.setCellWidget(r, 3, btn)

    def fix_issue(self, iss):
        res = testing_manager.auto_fix_issue(self._target_dir(), iss, self.ctx.studio)
        self.ctx.refresh_studio()
        QMessageBox.information(self, "Auto-Fix", res)

    def run_checks(self):
        res = testing_manager.run_health_checks(self.ctx.studio)
        self.hc_tbl.setRowCount(len(res))
        for r, hc in enumerate(res):
            self.hc_tbl.setItem(r, 0, QTableWidgetItem(hc.name_ar if self.ctx.rtl else hc.name_en))
            self.hc_tbl.setItem(r, 1, QTableWidgetItem("✔" if hc.ok else "✘"))
            self.hc_tbl.setItem(r, 2, QTableWidgetItem(hc.detail))

    def export_log(self):
        p = testing_manager.save_console_log("exported", self.console.toPlainText())
        QMessageBox.information(self, self.ctx.t("export"), f"Saved log:\n{p}")


# ------------------------------------------------------------------ Smart AI Assistant
class AiAssistantPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("ai_title"), c.t("ai_sub"))

        cols = QHBoxLayout()
        self.root.addLayout(cols, 1)

        # Left: Plan Preview (Not applied yet)
        plan_p = Panel()
        plan_p.box.addWidget(QLabel("<b>معاينة التغييرات — لم تُطبّق بعد</b>" if c.rtl else "<b>Change Preview — Not Applied Yet</b>"))
        self.plan_tbl = QTableWidget(8, 2)
        self.plan_tbl.setHorizontalHeaderLabels(["البند", "التفاصيل"] if c.rtl else ["Item", "Details"])
        self.plan_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        plan_p.box.addWidget(self.plan_tbl, 1)

        plan_p.box.addWidget(QLabel("<b>الفروقات Diff</b>"))
        self.diff_view = QPlainTextEdit()
        self.diff_view.setObjectName("code")
        self.diff_view.setReadOnly(True)
        self.diff_view.setMaximumHeight(130)
        plan_p.box.addWidget(self.diff_view)

        pbtns = QHBoxLayout()
        self.approve_btn = QPushButton("✓ موافقة وتطبيق" if c.rtl else "✓ Approve & Apply")
        self.approve_btn.setObjectName("success")
        self.approve_btn.setEnabled(False)
        self.approve_btn.clicked.connect(self.approve_plan)
        self.reject_btn = QPushButton("✕ رفض" if c.rtl else "✕ Reject")
        self.reject_btn.setObjectName("danger")
        self.reject_btn.setEnabled(False)
        self.reject_btn.clicked.connect(self.reject_plan)
        pbtns.addWidget(self.approve_btn)
        pbtns.addWidget(self.reject_btn)
        plan_p.box.addLayout(pbtns)
        plan_p.box.addWidget(QLabel("قبل التطبيق تُنشأ نسخة احتياطية تلقائياً ويمكن التراجع Undo." if c.rtl else "Snapshot created automatically before apply (Undo supported)."))
        cols.addWidget(plan_p, 2)

        # Right: Chat + Prompt Input
        chat_p = Panel()
        chat_p.box.addWidget(QLabel("<b>المحادثة</b>" if c.rtl else "<b>Conversation</b>"))
        self.chat_view = QPlainTextEdit()
        self.chat_view.setReadOnly(True)
        chat_p.box.addWidget(self.chat_view, 1)

        inp_row = QHBoxLayout()
        self.prompt_ed = QLineEdit()
        self.prompt_ed.setPlaceholderText("أدخل أمراً نصياً... مثال: أضف شاشة حضور وغياب وغيّر لون الأزرار إلى الأخضر" if c.rtl else "Enter prompt... e.g. Add Attendance screen and change button color to green")
        self.prompt_ed.returnPressed.connect(self.send_prompt)
        send_btn = QPushButton(c.t("send"))
        send_btn.setObjectName("primary")
        send_btn.clicked.connect(self.send_prompt)
        inp_row.addWidget(self.prompt_ed, 1)
        inp_row.addWidget(send_btn)
        chat_p.box.addLayout(inp_row)
        cols.addWidget(chat_p, 3)

        self.current_plan: ai_assistant.AiPlan | None = None

    def send_prompt(self):
        txt = self.prompt_ed.text().strip()
        if not txt:
            return
        self.prompt_ed.clear()
        self.chat_view.appendPlainText(f"{'أنت' if self.ctx.rtl else 'You'}: {txt}")
        s = self.ctx.settings
        w = Worker(lambda emit: ai_assistant.build_plan(txt, self.ctx.studio, s.ai_api_key, s.ai_model))
        self.ctx.start(w, on_done=self._on_plan)

    def _on_plan(self, plan: ai_assistant.AiPlan):
        self.current_plan = plan
        self.chat_view.appendPlainText(f"{'مساعد' if self.ctx.rtl else 'Assistant'}: {plan.summary_ar if self.ctx.rtl else plan.summary_en}\n")
        rows = [
            ("الشاشات المضافة" if self.ctx.rtl else "Screens Added", ", ".join(plan.screens_to_add) or "0"),
            ("الجداول المضافة" if self.ctx.rtl else "Tables Added", ", ".join(plan.tables_to_add) or "0"),
            ("العلاقات" if self.ctx.rtl else "Relations", ", ".join(plan.relations) or "-"),
            ("CRUD", f"{plan.crud_count}"),
            ("التنقل السفلي" if self.ctx.rtl else "Bottom Nav", ", ".join(plan.bottom_nav_add) or "-"),
            ("قاعدة البيانات" if self.ctx.rtl else "Database", plan.database_provider),
            ("ملفات جديدة" if self.ctx.rtl else "+ New files", f"+ {plan.new_files_count}"),
            ("ملفات معدّلة" if self.ctx.rtl else "~ Modified files", f"~ {plan.modified_files_count}"),
        ]
        self.plan_tbl.setRowCount(len(rows))
        for r, (k, v) in enumerate(rows):
            self.plan_tbl.setItem(r, 0, QTableWidgetItem(k))
            self.plan_tbl.setItem(r, 1, QTableWidgetItem(v))
        self.diff_view.setPlainText(plan.diff_preview)
        self.approve_btn.setEnabled(True)
        self.reject_btn.setEnabled(True)

    def approve_plan(self):
        if not self.current_plan:
            return
        ai_assistant.apply_plan(self.ctx.studio, self.current_plan)
        self.ctx.refresh_studio()
        self.approve_btn.setEnabled(False)
        self.reject_btn.setEnabled(False)
        self.chat_view.appendPlainText("✔ تم تطبيق الخطة وحفظ نقطة التراجع Undo.\n" if self.ctx.rtl else "✔ Plan applied (Undo snapshot saved).\n")

    def reject_plan(self):
        self.current_plan = None
        self.approve_btn.setEnabled(False)
        self.reject_btn.setEnabled(False)
        self.diff_view.clear()
        self.chat_view.appendPlainText("✕ تم رفض الخطة.\n" if self.ctx.rtl else "✕ Plan rejected.\n")
