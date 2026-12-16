"""Android Emulator Runner & Flutter-to-APK Builder UI pages."""
from __future__ import annotations

import os
import subprocess
import sys

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QProgressBar,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QAbstractItemView,
)

from core import android_tools
from core.errors import StudioError
from .common import Panel, Worker, fmt_bytes, page_header, show_error, svg_icon
from .pages import Page


# ------------------------------------------------------------------ Android Emulator & APK Runner
class AndroidRunnerPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("android_runner_title"), c.t("android_runner_sub"))

        # Top Controls
        top = Panel()
        th = QHBoxLayout()
        top.box.addLayout(th)
        self.refresh_btn = QPushButton("↻  " + c.t("discover_emulators"))
        self.refresh_btn.setObjectName("primary")
        self.refresh_btn.clicked.connect(self.discover)

        self.launch_btn = QPushButton(c.t("launch_emulator"))
        self.launch_btn.setIcon(svg_icon("play", "#10b981", 18))
        self.launch_btn.setObjectName("success")
        self.launch_btn.clicked.connect(self.launch_selected)

        self.stop_btn = QPushButton("■  " + c.t("stop_emulator"))
        self.stop_btn.setObjectName("danger")
        self.stop_btn.clicked.connect(self.stop_selected)

        self.emu_status_lbl = QLabel(f"{c.t('emu_status')}: —")
        self.emu_status_lbl.setObjectName("badge_warn")

        th.addWidget(self.refresh_btn)
        th.addWidget(self.launch_btn)
        th.addWidget(self.stop_btn)
        th.addStretch()
        th.addWidget(self.emu_status_lbl)
        self.root.addWidget(top)

        # Emulators Table + APK / Flutter Runner
        mid = QHBoxLayout()
        self.root.addLayout(mid, 2)

        emu_panel = Panel()
        emu_panel.box.addWidget(QLabel(f"<b>{'محاكيات Android المتاحة' if c.rtl else 'Available Android Emulators'}</b>"))
        self.emu_table = QTableWidget(0, 4)
        self.emu_table.setHorizontalHeaderLabels(
            ["المحاكي", "المعرف", "الحالة", "التفاصيل"] if c.rtl else ["Emulator", "ID", "Status", "Details"]
        )
        self.emu_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.emu_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.emu_table.verticalHeader().setVisible(False)
        self.emu_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.emu_table.itemSelectionChanged.connect(self._update_selected_badge)
        emu_panel.box.addWidget(self.emu_table, 1)
        mid.addWidget(emu_panel, 3)

        # Right column: Run APK or Flutter Project
        run_col = QVBoxLayout()

        apk_panel = Panel()
        apk_panel.box.addWidget(QLabel(f"<b>{c.t('install_run_apk')}</b>"))
        apk_panel.box.addWidget(QLabel(c.t("apk_file")))
        row_apk = QHBoxLayout()
        self.apk_ed = QLineEdit()
        self.apk_ed.setLayoutDirection(Qt.LeftToRight)
        self.apk_ed.setPlaceholderText("app-release.apk")
        b_apk = QPushButton(c.t("choose_apk"))
        b_apk.setIcon(svg_icon("folder", "#2563eb", 16))
        b_apk.clicked.connect(self.browse_apk)
        row_apk.addWidget(self.apk_ed, 1)
        row_apk.addWidget(b_apk)
        apk_panel.box.addLayout(row_apk)

        self.run_apk_btn = QPushButton(c.t("install_run_apk"))
        self.run_apk_btn.setIcon(svg_icon("android", "#ffffff", 18))
        self.run_apk_btn.setObjectName("primary")
        self.run_apk_btn.clicked.connect(self.install_and_run_apk)
        apk_panel.box.addWidget(self.run_apk_btn)
        run_col.addWidget(apk_panel)

        proj_panel = Panel()
        proj_panel.box.addWidget(QLabel(f"<b>{c.t('run_flutter_on_emu')}</b>"))
        self.proj_cb = QComboBox()
        proj_panel.box.addWidget(self.proj_cb)
        b_run_fl = QPushButton(c.t("run_flutter_on_emu"))
        b_run_fl.setIcon(svg_icon("play", "#2563eb", 16))
        b_run_fl.clicked.connect(self.run_flutter_proj)
        proj_panel.box.addWidget(b_run_fl)
        proj_panel.box.addStretch()
        run_col.addWidget(proj_panel)
        mid.addLayout(run_col, 2)

        # Console Log
        log_panel = Panel()
        log_panel.box.addWidget(QLabel(f"<b>{'سجل Android / ADB' if c.rtl else 'Android / ADB Log'}</b>"))
        self.console = QPlainTextEdit()
        self.console.setObjectName("console")
        self.console.setReadOnly(True)
        self.console.setMaximumHeight(170)
        log_panel.box.addWidget(self.console)
        self.root.addWidget(log_panel)

        self.emulators: list[android_tools.EmulatorInfo] = []
        self.refresh()

    def refresh(self):
        self.proj_cb.clear()
        self.proj_cb.addItem(self.ctx.t("choose_project"), "")
        for p in self.ctx.projects:
            self.proj_cb.addItem(f"{p.name} ({p.path})", p.path)
        self.discover()

    def _selected_emulator(self) -> android_tools.EmulatorInfo | None:
        r = self.emu_table.currentRow()
        if 0 <= r < len(self.emulators):
            return self.emulators[r]
        return self.emulators[0] if self.emulators else None

    def _update_selected_badge(self):
        em = self._selected_emulator()
        c = self.ctx
        if not em:
            self.emu_status_lbl.setText(f"{c.t('emu_status')}: —")
            self.emu_status_lbl.setObjectName("badge_warn")
        elif em.running:
            self.emu_status_lbl.setText(f"{c.t('emu_status')}: ● {c.t('emu_running')} ({em.serial})")
            self.emu_status_lbl.setObjectName("badge_ok")
        else:
            self.emu_status_lbl.setText(f"{c.t('emu_status')}: ○ {c.t('emu_stopped')}")
            self.emu_status_lbl.setObjectName("badge_warn")
        self.emu_status_lbl.style().unpolish(self.emu_status_lbl)
        self.emu_status_lbl.style().polish(self.emu_status_lbl)

    def discover(self):
        self.refresh_btn.setEnabled(False)
        w = Worker(lambda emit: android_tools.list_emulators(self.ctx.settings))
        self.ctx.start(w, on_done=self._on_discovered, on_fail=self._on_discover_fail)

    def _on_discover_fail(self, err):
        self.refresh_btn.setEnabled(True)
        self.console.appendPlainText(f"Discovery warning: {err.message}")

    def _on_discovered(self, items: list[android_tools.EmulatorInfo]):
        self.refresh_btn.setEnabled(True)
        self.emulators = items
        c = self.ctx
        self.emu_table.setRowCount(len(items))
        for r, em in enumerate(items):
            status_txt = f"● {c.t('emu_running')} ({em.serial})" if em.running else f"○ {c.t('emu_stopped')}"
            self.emu_table.setItem(r, 0, QTableWidgetItem(em.name))
            self.emu_table.setItem(r, 1, QTableWidgetItem(em.id))
            self.emu_table.setItem(r, 2, QTableWidgetItem(status_txt))
            self.emu_table.setItem(r, 3, QTableWidgetItem(em.details))
        if items:
            self.emu_table.selectRow(0)
        else:
            self.console.appendPlainText(
                "لم يتم العثور على محاكيات Android. أنشئ AVD من Android Studio أو تأكد من مسار Android SDK في الإعدادات."
                if c.rtl else
                "No Android emulators found. Create an AVD in Android Studio or set Android SDK path in Settings."
            )
        self._update_selected_badge()

    def launch_selected(self):
        em = self._selected_emulator()
        if not em:
            QMessageBox.warning(
                self, self.ctx.t("launch_emulator"),
                "اختر محاكياً أولاً أو اضغط تحديث لاكتشاف المحاكيات." if self.ctx.rtl else "Select an emulator first.",
            )
            return
        self.launch_btn.setEnabled(False)
        w = Worker(lambda emit: android_tools.launch_emulator(self.ctx.settings, em.id))
        self.ctx.start(
            w,
            on_done=lambda msg: (
                self.launch_btn.setEnabled(True),
                self.console.appendPlainText(msg),
                QMessageBox.information(self, self.ctx.t("launch_emulator"), msg),
                self.discover(),
            ),
            on_fail=lambda e: (self.launch_btn.setEnabled(True), show_error(self, e, self.ctx.t("error"))),
        )

    def stop_selected(self):
        em = self._selected_emulator()
        if not em or not em.running or not em.serial:
            QMessageBox.information(
                self, self.ctx.t("stop_emulator"),
                "المحاكي المحدد متوقف بالفعل." if self.ctx.rtl else "Selected emulator is already stopped.",
            )
            return
        w = Worker(lambda emit: android_tools.stop_emulator(self.ctx.settings, em.serial))
        self.ctx.start(
            w,
            on_done=lambda msg: (
                self.console.appendPlainText(msg),
                QMessageBox.information(self, self.ctx.t("stop_emulator"), msg),
                self.discover(),
            ),
            on_fail=lambda e: show_error(self, e, self.ctx.t("error")),
        )

    def browse_apk(self):
        path, _ = QFileDialog.getOpenFileName(self, self.ctx.t("choose_apk"), "", "Android Package (*.apk)")
        if path:
            self.apk_ed.setText(os.path.normpath(path))

    def install_and_run_apk(self):
        apk = self.apk_ed.text().strip()
        if not apk:
            QMessageBox.warning(self, self.ctx.t("error"), "اختر ملف APK أولاً." if self.ctx.rtl else "Select an APK file first.")
            return
        em = self._selected_emulator()
        serial = em.serial if em and em.running else ""
        self.run_apk_btn.setEnabled(False)
        self.console.clear()
        w = Worker(lambda emit: android_tools.install_and_run_apk(self.ctx.settings, apk, serial, emit))
        self.ctx.start(
            w,
            on_progress=lambda txt: self.console.appendPlainText(txt.rstrip("\n")),
            on_done=lambda msg: (
                self.run_apk_btn.setEnabled(True),
                QMessageBox.information(self, self.ctx.t("install_run_apk"), msg),
            ),
            on_fail=lambda e: (self.run_apk_btn.setEnabled(True), show_error(self, e, self.ctx.t("error"))),
        )

    def run_flutter_proj(self):
        pdir = self.proj_cb.currentData() or self.ctx.studio.data.get("project_path", "")
        em = self._selected_emulator()
        serial = em.serial if em and em.running else ""
        try:
            android_tools.run_flutter_on_device(self.ctx.settings, pdir, serial)
            self.console.appendPlainText(f"Started `flutter run` for {pdir} ({serial or 'default device'})")
        except StudioError as e:
            show_error(self, e, self.ctx.t("error"))


# ------------------------------------------------------------------ Flutter-to-APK Release Builder
class ApkBuilderPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("apk_builder_title"), c.t("apk_builder_sub"))

        # Project Selection + Toolchain Check
        cfg_p = Panel()
        cfg_p.box.addWidget(QLabel(f"<b>{c.t('flutter_project_folder')}</b>"))
        r_proj = QHBoxLayout()
        self.proj_combo = QComboBox()
        self.proj_combo.currentIndexChanged.connect(self._on_combo_picked)
        self.dir_ed = QLineEdit()
        self.dir_ed.setLayoutDirection(Qt.LeftToRight)
        self.dir_ed.setPlaceholderText(r"D:\my_flutter_app")
        b_browse = QPushButton(c.t("browse"))
        b_browse.setIcon(svg_icon("folder", "#2563eb", 16))
        b_browse.clicked.connect(self.browse_project)
        r_proj.addWidget(self.proj_combo, 1)
        r_proj.addWidget(self.dir_ed, 2)
        r_proj.addWidget(b_browse)
        cfg_p.box.addLayout(r_proj)

        # Toolchain verification row
        tc_row = QHBoxLayout()
        self.lbl_flutter = QLabel("Flutter SDK: —")
        self.lbl_dart = QLabel("Dart SDK: —")
        self.lbl_android = QLabel("Android SDK: —")
        for lab in (self.lbl_flutter, self.lbl_dart, self.lbl_android):
            tc_row.addWidget(lab)
        tc_row.addStretch()
        b_chk = QPushButton(c.t("check_toolchain"))
        b_chk.clicked.connect(self.verify_sdks)
        tc_row.addWidget(b_chk)
        cfg_p.box.addLayout(tc_row)

        # Build action + Progress bar
        act_row = QHBoxLayout()
        self.build_btn = QPushButton(c.t("start_build_apk"))
        self.build_btn.setIcon(svg_icon("apk", "#ffffff", 20))
        self.build_btn.setIconSize(QSize(20, 20))
        self.build_btn.setObjectName("primary")
        self.build_btn.clicked.connect(self.start_build)
        self.stage_lbl = QLabel(c.t("build_progress"))
        self.stage_lbl.setObjectName("muted")
        act_row.addWidget(self.build_btn)
        act_row.addWidget(self.stage_lbl, 1)
        cfg_p.box.addLayout(act_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        cfg_p.box.addWidget(self.progress)
        self.root.addWidget(cfg_p)

        # Build Logs
        log_p = Panel()
        log_p.box.addWidget(QLabel(f"<b>{c.t('build_logs')}</b>"))
        self.logs = QPlainTextEdit()
        self.logs.setObjectName("console")
        self.logs.setReadOnly(True)
        log_p.box.addWidget(self.logs, 1)
        self.root.addWidget(log_p, 1)

        # Result Bar: Output APK Path + Open Folder + Copy Path
        res_p = Panel()
        res_r = QHBoxLayout()
        self.out_apk_ed = QLineEdit()
        self.out_apk_ed.setReadOnly(True)
        self.out_apk_ed.setLayoutDirection(Qt.LeftToRight)
        self.out_apk_ed.setPlaceholderText("build\\app\\outputs\\flutter-apk\\app-release.apk")
        self.open_folder_btn = QPushButton(c.t("open_apk_folder"))
        self.open_folder_btn.setIcon(svg_icon("folder", "#10b981", 16))
        self.open_folder_btn.setEnabled(False)
        self.open_folder_btn.clicked.connect(self.open_apk_folder)
        self.copy_path_btn = QPushButton(c.t("copy_apk_path"))
        self.copy_path_btn.setIcon(svg_icon("copy", "#2563eb", 16))
        self.copy_path_btn.setEnabled(False)
        self.copy_path_btn.clicked.connect(self.copy_apk_path)
        res_r.addWidget(QLabel("APK:"))
        res_r.addWidget(self.out_apk_ed, 1)
        res_r.addWidget(self.open_folder_btn)
        res_r.addWidget(self.copy_path_btn)
        res_p.box.addLayout(res_r)
        self.root.addWidget(res_p)

        self.refresh()

    def refresh(self):
        self.proj_combo.blockSignals(True)
        self.proj_combo.clear()
        self.proj_combo.addItem(self.ctx.t("choose_project"), "")
        for p in self.ctx.projects:
            self.proj_combo.addItem(p.name, p.path)
        self.proj_combo.blockSignals(False)
        if not self.dir_ed.text().strip():
            default_dir = self.ctx.studio.data.get("project_path", "") or (self.ctx.projects[0].path if self.ctx.projects else "")
            self.dir_ed.setText(default_dir)
        self.verify_sdks()

    def _on_combo_picked(self):
        p = self.proj_combo.currentData()
        if p:
            self.dir_ed.setText(p)

    def browse_project(self):
        d = QFileDialog.getExistingDirectory(self, self.ctx.t("flutter_project_folder"), self.dir_ed.text())
        if d:
            self.dir_ed.setText(os.path.normpath(d))

    def verify_sdks(self):
        tc = android_tools.check_toolchain(self.ctx.settings)
        for lab, name, ok in (
            (self.lbl_flutter, "Flutter SDK", tc.flutter_ok),
            (self.lbl_dart, "Dart SDK", tc.dart_ok),
            (self.lbl_android, "Android SDK", tc.android_ok),
        ):
            lab.setText(f"{'✔' if ok else '✘'} {name}")
            lab.setObjectName("badge_ok" if ok else "badge_err")
            lab.style().unpolish(lab)
            lab.style().polish(lab)

    def start_build(self):
        pdir = self.dir_ed.text().strip()
        if not pdir:
            QMessageBox.warning(self, self.ctx.t("error"), "اختر مجلد مشروع Flutter أولاً." if self.ctx.rtl else "Select a Flutter project folder first.")
            return
        self.logs.clear()
        self.progress.setValue(0)
        self.out_apk_ed.clear()
        self.open_folder_btn.setEnabled(False)
        self.copy_path_btn.setEnabled(False)
        self.build_btn.setEnabled(False)

        def job(emit):
            return android_tools.build_release_apk(
                self.ctx.settings,
                pdir,
                on_output=lambda txt: emit(("log", txt)),
                on_progress=lambda pct, st: emit(("prog", (pct, st))),
            )

        self.ctx.start(Worker(job), self.on_build_event, self.on_build_done, self.on_build_fail)

    def on_build_event(self, ev):
        kind, payload = ev
        if kind == "log":
            self.logs.appendPlainText(payload.rstrip("\n"))
        elif kind == "prog":
            pct, st = payload
            self.progress.setValue(pct)
            names_ar = {"checking": "التحقق من الأدوات...", "pub_get": "تشغيل flutter pub get...", "building": "بناء Release APK...", "done": "اكتمل البناء!"}
            names_en = {"checking": "Checking SDKs...", "pub_get": "Running flutter pub get...", "building": "Building Release APK...", "done": "Build completed!"}
            self.stage_lbl.setText((names_ar if self.ctx.rtl else names_en).get(st, st))

    def on_build_done(self, res: android_tools.ApkBuildResult):
        self.build_btn.setEnabled(True)
        self.progress.setValue(100)
        self.out_apk_ed.setText(res.apk_path)
        self.open_folder_btn.setEnabled(True)
        self.copy_path_btn.setEnabled(True)
        size_s = fmt_bytes(res.size_bytes) if res.size_bytes else "?"
        QMessageBox.information(
            self,
            self.ctx.t("apk_ready"),
            f"{self.ctx.t('apk_ready')} ({size_s}, {res.duration_sec}s)\n\n{res.apk_path}",
        )

    def on_build_fail(self, err):
        self.build_btn.setEnabled(True)
        self.stage_lbl.setText("✘ " + err.message)
        show_error(self, err, self.ctx.t("error"))

    def open_apk_folder(self):
        apk = self.out_apk_ed.text().strip()
        if not apk:
            return
        if sys.platform == "win32" and os.path.isfile(apk):
            subprocess.Popen(["explorer", f"/select,{os.path.normpath(apk)}"])
        else:
            folder = os.path.dirname(apk)
            if os.path.isdir(folder):
                QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def copy_apk_path(self):
        apk = self.out_apk_ed.text().strip()
        if apk:
            QApplication.clipboard().setText(apk)
            QMessageBox.information(self, self.ctx.t("copy"), self.ctx.t("copied"))
