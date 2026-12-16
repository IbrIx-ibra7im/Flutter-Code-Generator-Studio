"""Action Editor (20 Actions + Sequential Chains) and Bottom Navigation Builder (6 Styles)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QPlainTextEdit, QPushButton, QRadioButton, QSlider, QSpinBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from core import action_manager, navigation_builder
from core.studio_state import new_id
from .common import Panel, page_header
from .pages import Page


class ActionEditorPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("actions_title"), c.t("actions_sub"))

        # Top Bar: Widget selector + Event tabs
        top = Panel()
        th = QHBoxLayout()
        top.box.addLayout(th)
        th.addWidget(QLabel("العنصر:" if c.rtl else "Widget:"))
        self.widget_combo = QComboBox()
        self.widget_combo.currentIndexChanged.connect(self.on_target_changed)
        th.addWidget(self.widget_combo, 1)

        self.active_event = "OnPressed"
        self.ev_btns = {}
        for ev in action_manager.EVENT_TABS:
            b = QPushButton(ev)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, e=ev: self.set_event(e))
            self.ev_btns[ev] = b
            th.addWidget(b)
        self.ev_btns["OnPressed"].setChecked(True)
        self.root.addWidget(top)

        # 3 Columns: 20 Actions | Sequence | Settings & Code
        cols = QHBoxLayout()
        self.root.addLayout(cols, 1)

        # Col 1: 20 Actions Catalog
        cat_panel = Panel()
        cat_panel.box.addWidget(QLabel(f"<b>{'الإجراءات · 20' if c.rtl else 'Actions · 20'}</b>"))
        self.actions_list = QListWidget()
        for a in action_manager.ACTION_TYPES[:20]:
            it = QListWidgetItem(f"{a.num:02d}  {a.ar if c.rtl else a.en}")
            it.setData(Qt.UserRole, a)
            self.actions_list.addItem(it)
        self.actions_list.itemDoubleClicked.connect(self.add_action_from_catalog)
        cat_panel.box.addWidget(self.actions_list, 1)
        add_from_cat = QPushButton("＋ " + ("إضافة إجراء" if c.rtl else "Add Action"))
        add_from_cat.clicked.connect(lambda: self.add_action_from_catalog(self.actions_list.currentItem()))
        cat_panel.box.addWidget(add_from_cat)
        cols.addWidget(cat_panel, 2)

        # Col 2: Sequence Chain
        seq_panel = Panel()
        seq_panel.box.addWidget(QLabel("<b>تسلسل الإجراءات</b>" if c.rtl else "<b>Action Sequence</b>"))
        self.seq_list = QListWidget()
        self.seq_list.currentRowChanged.connect(self.load_step_form)
        seq_panel.box.addWidget(self.seq_list, 1)

        seq_btns = QHBoxLayout()
        b_up = QPushButton("↑")
        b_dn = QPushButton("↓")
        b_del = QPushButton("🗑")
        b_del.setObjectName("danger")
        b_up.clicked.connect(lambda: self.move_step(-1))
        b_dn.clicked.connect(lambda: self.move_step(1))
        b_del.clicked.connect(self.delete_step)
        for b in (b_up, b_dn, b_del):
            seq_btns.addWidget(b)
        seq_panel.box.addLayout(seq_btns)
        cols.addWidget(seq_panel, 2)

        # Col 3: Action Settings + Generated Dart Code
        cfg_panel = Panel()
        cfg_panel.box.addWidget(QLabel("<b>إعدادات الإجراء</b>" if c.rtl else "<b>Action Settings</b>"))

        self.act_type = QComboBox()
        for a in action_manager.ACTION_TYPES:
            self.act_type.addItem(a.ar if c.rtl else a.en, a.id)
        self.target_ed = QLineEdit()
        self.nav_style = QComboBox()
        self.nav_style.addItems(action_manager.NAV_STYLES)
        self.pass_data = QLineEdit()
        self.pass_data.setPlaceholderText("auth.user.id <- user_id")
        self.branch_combo = QComboBox()
        self.branch_combo.addItems(["always", "on_success", "on_error"])
        self.confirm_cb = QCheckBox("تأكيد قبل التنفيذ" if c.rtl else "Confirm before execution")
        self.disable_cb = QCheckBox("تعطيل الزر أثناء التنفيذ" if c.rtl else "Disable button while running")

        for lbl, w in (
            ("نوع الإجراء" if c.rtl else "Action Type", self.act_type),
            ("الهدف (شاشة / جدول / رابط)" if c.rtl else "Target (Screen / Table / URL)", self.target_ed),
            ("أسلوب الانتقال" if c.rtl else "Navigation Style", self.nav_style),
            ("تمرير بيانات" if c.rtl else "Pass Data", self.pass_data),
            ("الفرع / الحالة" if c.rtl else "Branch", self.branch_combo),
        ):
            cfg_panel.box.addWidget(QLabel(lbl))
            cfg_panel.box.addWidget(w)
        cfg_panel.box.addWidget(self.confirm_cb)
        cfg_panel.box.addWidget(self.disable_cb)

        cfg_panel.box.addWidget(QLabel("<b>الكود الناتج</b>" if c.rtl else "<b>Generated Dart Code</b>"))
        self.code_preview = QPlainTextEdit()
        self.code_preview.setObjectName("code")
        self.code_preview.setReadOnly(True)
        self.code_preview.setMaximumHeight(130)
        cfg_panel.box.addWidget(self.code_preview)

        act_btns = QHBoxLayout()
        save_btn = QPushButton(c.t("save"))
        save_btn.setObjectName("success")
        save_btn.clicked.connect(self.save_step_form)
        test_btn = QPushButton(c.t("test"))
        test_btn.clicked.connect(self.test_action)
        act_btns.addWidget(save_btn)
        act_btns.addWidget(test_btn)
        cfg_panel.box.addLayout(act_btns)
        cols.addWidget(cfg_panel, 3)

        self.refresh()

    def _current_widget(self) -> dict | None:
        st = self.ctx.studio
        scr = st.active_screen()
        wid = self.widget_combo.currentData() or st.selected_widget_id
        return st.find_widget(scr, wid)

    def _steps(self) -> list[dict]:
        w = self._current_widget()
        if not w:
            return []
        return w.setdefault("events", {}).setdefault(self.active_event, [])

    def refresh(self):
        st = self.ctx.studio
        scr = st.active_screen()
        self.widget_combo.blockSignals(True)
        self.widget_combo.clear()
        if scr:
            for w in scr.get("widgets", []):
                self.widget_combo.addItem(f"{scr['name']} -> {w.get('name') or w['widget_type']}", w["id"])
            idx = self.widget_combo.findData(st.selected_widget_id)
            if idx >= 0:
                self.widget_combo.setCurrentIndex(idx)
        self.widget_combo.blockSignals(False)
        self.refresh_sequence()

    def refresh_sequence(self):
        self.seq_list.clear()
        steps = self._steps()
        for idx, s in enumerate(steps, 1):
            lbl = s.get("label") or action_manager.action_label(s.get("action_type", ""), self.ctx.settings.language)
            tgt = s.get("target", "")
            br = f"[{s.get('branch', 'always')}] " if s.get("branch", "always") != "always" else ""
            self.seq_list.addItem(f"{idx}. {br}{lbl}  ({tgt})")
        self.code_preview.setPlainText(action_manager.chain_to_dart(steps))
        if steps and self.seq_list.currentRow() < 0:
            self.seq_list.setCurrentRow(0)

    def set_event(self, ev: str):
        self.active_event = ev
        for k, b in self.ev_btns.items():
            b.setChecked(k == ev)
        self.refresh_sequence()

    def on_target_changed(self):
        wid = self.widget_combo.currentData()
        if wid:
            self.ctx.studio.selected_widget_id = wid
        self.refresh_sequence()

    def add_action_from_catalog(self, item: QListWidgetItem | None):
        if not item:
            return
        adef = item.data(Qt.UserRole)
        w = self._current_widget()
        if not w:
            return
        self.ctx.studio.snapshot()
        steps = w.setdefault("events", {}).setdefault(self.active_event, [])
        steps.append({
            "id": new_id("act"),
            "action_type": adef.id,
            "label": adef.ar if self.ctx.rtl else adef.en,
            "target": adef.default_target,
            "nav_style": "push",
            "pass_data": "",
            "branch": "always",
            "confirm_before": False,
            "disable_while_running": False,
            "params": {},
        })
        self.ctx.refresh_studio()
        self.seq_list.setCurrentRow(len(steps) - 1)

    def load_step_form(self, row: int):
        steps = self._steps()
        if not (0 <= row < len(steps)):
            return
        s = steps[row]
        idx = self.act_type.findData(s.get("action_type", "navigate"))
        if idx >= 0:
            self.act_type.setCurrentIndex(idx)
        self.target_ed.setText(str(s.get("target", "")))
        self.nav_style.setCurrentText(str(s.get("nav_style", "push")))
        self.pass_data.setText(str(s.get("pass_data", "")))
        self.branch_combo.setCurrentText(str(s.get("branch", "always")))
        self.confirm_cb.setChecked(bool(s.get("confirm_before", False)))
        self.disable_cb.setChecked(bool(s.get("disable_while_running", False)))

    def save_step_form(self):
        row = self.seq_list.currentRow()
        steps = self._steps()
        if not (0 <= row < len(steps)):
            return
        self.ctx.studio.snapshot()
        s = steps[row]
        s["action_type"] = self.act_type.currentData()
        s["label"] = self.act_type.currentText()
        s["target"] = self.target_ed.text().strip()
        s["nav_style"] = self.nav_style.currentText()
        s["pass_data"] = self.pass_data.text().strip()
        s["branch"] = self.branch_combo.currentText()
        s["confirm_before"] = self.confirm_cb.isChecked()
        s["disable_while_running"] = self.disable_cb.isChecked()
        self.ctx.refresh_studio()

    def move_step(self, delta: int):
        row = self.seq_list.currentRow()
        steps = self._steps()
        nr = row + delta
        if not (0 <= row < len(steps) and 0 <= nr < len(steps)):
            return
        self.ctx.studio.snapshot()
        steps[row], steps[nr] = steps[nr], steps[row]
        self.ctx.refresh_studio()
        self.seq_list.setCurrentRow(nr)

    def delete_step(self):
        row = self.seq_list.currentRow()
        steps = self._steps()
        if 0 <= row < len(steps):
            self.ctx.studio.snapshot()
            steps.pop(row)
            self.ctx.refresh_studio()

    def test_action(self):
        code = action_manager.chain_to_dart(self._steps())
        QMessageBox.information(self, self.ctx.t("test"), f"Valid Dart Action Handler:\n\n{code}")


# ------------------------------------------------------------------ Bottom Navigation Builder
class BottomNavBuilderPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("bottom_nav_title"), c.t("bottom_nav_sub"))

        top_grid = QHBoxLayout()
        self.root.addLayout(top_grid, 2)

        # Styles Panel
        style_panel = Panel()
        style_panel.box.addWidget(QLabel("<b>نمط الشريط (6 أنماط)</b>" if c.rtl else "<b>Bar Style (6 Styles)</b>"))
        self.style_radios = {}
        for st_name in navigation_builder.NAV_STYLES:
            r = QRadioButton(st_name)
            r.toggled.connect(self.on_config_changed)
            self.style_radios[st_name] = r
            style_panel.box.addWidget(r)
        top_grid.addWidget(style_panel, 1)

        # Tabs Table Panel
        tbl_panel = Panel()
        tbl_panel.box.addWidget(QLabel("<b>الأزرار والشاشات المرتبطة</b>" if c.rtl else "<b>Tabs & Linked Screens</b>"))
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["الاسم", "الأيقونة", "اللون", "الشاشة المرتبطة"] if c.rtl else ["Label", "Icon", "Color", "Linked Screen"]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        tbl_panel.box.addWidget(self.table, 1)

        tbtns = QHBoxLayout()
        b_add = QPushButton("＋ " + c.t("add"))
        b_del = QPushButton("✕ " + c.t("delete"))
        b_del.setObjectName("danger")
        b_apply = QPushButton("✔ " + c.t("apply"))
        b_add.clicked.connect(self.add_tab)
        b_del.clicked.connect(self.remove_tab)
        b_apply.clicked.connect(self.save_table_edits)
        for b in (b_add, b_del, b_apply):
            tbtns.addWidget(b)
        tbl_panel.box.addLayout(tbtns)
        top_grid.addWidget(tbl_panel, 3)

        # Controls Panel
        ctrl_panel = Panel()
        ctrl_panel.box.addWidget(QLabel("<b>التحكم</b>" if c.rtl else "<b>Controls</b>"))
        self.anim_combo = QComboBox()
        self.anim_combo.addItems(navigation_builder.NAV_ANIMATIONS)
        self.anim_combo.currentIndexChanged.connect(self.on_config_changed)
        self.height_sl = QSlider(Qt.Horizontal)
        self.height_sl.setRange(52, 92)
        self.height_sl.valueChanged.connect(self.on_config_changed)
        self.radius_sl = QSlider(Qt.Horizontal)
        self.radius_sl.setRange(0, 32)
        self.radius_sl.valueChanged.connect(self.on_config_changed)
        self.show_labels = QCheckBox("إظهار النصوص" if c.rtl else "Show Labels")
        self.show_labels.toggled.connect(self.on_config_changed)
        for lbl, w in (
            ("الحركة" if c.rtl else "Animation", self.anim_combo),
            ("الارتفاع" if c.rtl else "Height", self.height_sl),
            ("الحواف" if c.rtl else "Radius", self.radius_sl),
        ):
            ctrl_panel.box.addWidget(QLabel(lbl))
            ctrl_panel.box.addWidget(w)
        ctrl_panel.box.addWidget(self.show_labels)
        ctrl_panel.box.addStretch()
        top_grid.addWidget(ctrl_panel, 1)

        # Bottom Row: Style Previews + Generated Code
        bot = QHBoxLayout()
        self.root.addLayout(bot, 2)

        prev_panel = Panel()
        prev_panel.box.addWidget(QLabel("<b>معاينة الأنماط</b>" if c.rtl else "<b>Style Previews</b>"))
        self.preview_grid = QGridLayout()
        prev_panel.box.addLayout(self.preview_grid)
        bot.addWidget(prev_panel, 2)

        code_panel = Panel()
        code_panel.box.addWidget(QLabel("<b>الكود الناتج</b>" if c.rtl else "<b>Generated Dart Code</b>"))
        self.code_edit = QPlainTextEdit()
        self.code_edit.setObjectName("code")
        self.code_edit.setReadOnly(True)
        code_panel.box.addWidget(self.code_edit, 1)
        cbtns = QHBoxLayout()
        gen_bind = QPushButton("توليد وربط" if c.rtl else "Generate & Bind")
        gen_bind.setObjectName("success")
        gen_bind.clicked.connect(self.save_table_edits)
        copy_btn = QPushButton(c.t("copy"))
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(self.code_edit.toPlainText()))
        cbtns.addWidget(gen_bind)
        cbtns.addWidget(copy_btn)
        code_panel.box.addLayout(cbtns)
        bot.addWidget(code_panel, 2)

        self._loading = False
        self.refresh()

    def refresh(self):
        self._loading = True
        cfg = self.ctx.studio.data.setdefault("bottom_nav", {})
        cur_style = cfg.get("style", "NavigationBar M3")
        for sname, rad in self.style_radios.items():
            rad.setChecked(sname == cur_style)
        self.anim_combo.setCurrentText(cfg.get("animation", "Slide"))
        self.height_sl.setValue(int(cfg.get("height", 68)))
        self.radius_sl.setValue(int(cfg.get("radius", 16)))
        self.show_labels.setChecked(bool(cfg.get("show_labels", True)))

        items = cfg.get("items", [])
        self.table.setRowCount(len(items))
        screen_names = [s["name"] for s in self.ctx.studio.screens]
        for row, it in enumerate(items):
            self.table.setItem(row, 0, QTableWidgetItem(str(it.get("label", ""))))
            ico_cb = QComboBox()
            ico_cb.addItems(list(navigation_builder.FLUTTER_ICONS.keys()))
            ico_cb.setCurrentText(it.get("icon", "home"))
            self.table.setCellWidget(row, 1, ico_cb)
            self.table.setItem(row, 2, QTableWidgetItem(str(it.get("color", "#2563EB"))))
            scr_cb = QComboBox()
            scr_cb.addItems(screen_names)
            scr_cb.setCurrentText(it.get("screen", screen_names[0] if screen_names else "HomeScreen"))
            self.table.setCellWidget(row, 3, scr_cb)

        self._rebuild_previews(cfg)
        self.code_edit.setPlainText(
            navigation_builder.generate_bottom_nav_dart(cfg) + "\n" + navigation_builder.generate_main_shell_dart(cfg)
        )
        self._loading = False

    def _rebuild_previews(self, cfg: dict):
        while self.preview_grid.count():
            it = self.preview_grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        items = cfg.get("items", [])[:4]
        for idx, st_name in enumerate(navigation_builder.NAV_STYLES):
            box = QPushButton()
            lbls = "  ·  ".join(i.get("label", "Tab") for i in items)
            active = st_name == cfg.get("style")
            box.setText(f"{st_name}\n{lbls}")
            box.setStyleSheet(
                f"padding: 10px; border-radius: 10px; text-align: center; "
                f"border: {'2px solid #2563eb' if active else '1px solid #cbd5e1'};"
            )
            box.clicked.connect(lambda _=False, sn=st_name: self._select_style(sn))
            self.preview_grid.addWidget(box, idx // 2, idx % 2)

    def _select_style(self, st_name: str):
        self.style_radios[st_name].setChecked(True)

    def on_config_changed(self):
        if self._loading:
            return
        cfg = self.ctx.studio.data.setdefault("bottom_nav", {})
        for sname, rad in self.style_radios.items():
            if rad.isChecked():
                cfg["style"] = sname
        cfg["animation"] = self.anim_combo.currentText()
        cfg["height"] = self.height_sl.value()
        cfg["radius"] = self.radius_sl.value()
        cfg["show_labels"] = self.show_labels.isChecked()
        self.ctx.studio.save()
        self.refresh()

    def save_table_edits(self):
        self.ctx.studio.snapshot()
        cfg = self.ctx.studio.data.setdefault("bottom_nav", {})
        new_items = []
        for r in range(self.table.rowCount()):
            lbl_it = self.table.item(r, 0)
            clr_it = self.table.item(r, 2)
            ico_cb = self.table.cellWidget(r, 1)
            scr_cb = self.table.cellWidget(r, 3)
            new_items.append({
                "label": lbl_it.text() if lbl_it else f"Tab {r + 1}",
                "icon": ico_cb.currentText() if ico_cb else "home",
                "color": clr_it.text() if clr_it else "#2563EB",
                "screen": scr_cb.currentText() if scr_cb else "HomeScreen",
            })
        cfg["items"] = new_items
        self.ctx.refresh_studio()
        QMessageBox.information(self, self.ctx.t("bottom_nav_title"), self.ctx.t("saved"))

    def add_tab(self):
        self.ctx.studio.snapshot()
        items = self.ctx.studio.data.setdefault("bottom_nav", {}).setdefault("items", [])
        scr = self.ctx.studio.screens[0]["name"] if self.ctx.studio.screens else "HomeScreen"
        items.append({"label": f"تبويب {len(items) + 1}", "icon": "dashboard", "color": "#2563EB", "screen": scr})
        self.ctx.refresh_studio()

    def remove_tab(self):
        r = self.table.currentRow()
        items = self.ctx.studio.data.setdefault("bottom_nav", {}).get("items", [])
        if 0 <= r < len(items) and len(items) > 1:
            self.ctx.studio.snapshot()
            items.pop(r)
            self.ctx.refresh_studio()
