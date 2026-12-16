"""Visual App Builder, 64-Widget Library, and Screen Manager (with Connection Graph)."""
from __future__ import annotations

from PySide6.QtCore import QMimeData, QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QDrag, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDialog, QFrame, QGraphicsEllipseItem,
    QGraphicsLineItem, QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem,
    QGraphicsView, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
    QSlider, QSpinBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from core import screen_manager, widget_library
from core.studio_state import new_id
from .common import Panel, page_header
from .pages import Page, _clear


class _DraggablePaletteList(QListWidget):
    def startDrag(self, supportedActions):
        item = self.currentItem()
        if not item:
            return
        wtype = item.data(Qt.UserRole)
        if not wtype:
            return
        drag = QDrag(self)
        mime = QMimeData()
        mime.setText(wtype)
        drag.setMimeData(mime)
        drag.exec(Qt.CopyAction)


class _DeviceCanvas(QFrame):
    """Interactive phone/tablet/desktop preview frame accepting drag-and-drop & clicks."""

    def __init__(self, on_select, on_drop_widget):
        super().__init__()
        self.on_select = on_select
        self.on_drop_widget = on_drop_widget
        self.setAcceptDrops(True)
        self.setObjectName("panel")
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(10, 10, 10, 10)
        self.root.setSpacing(8)

    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event):
        wtype = event.mimeData().text().strip()
        if wtype:
            self.on_drop_widget(wtype)
            event.acceptProposedAction()

    def render_screen(self, screen: dict, selected_id: str, bottom_nav: dict, device_mode: str) -> None:
        _clear(self.root)
        sizes = {"phone": (360, 660), "tablet": (520, 680), "desktop": (680, 620)}
        w_px, h_px = sizes.get(device_mode, (360, 660))
        self.setFixedSize(w_px, h_px)
        bg = screen.get("background_color", "#FFFFFF")
        self.setStyleSheet(
            f"#panel {{ background: {bg}; border: 8px solid #0f172a; border-radius: 28px; }}"
        )

        # AppBar first if present
        appbars = [w for w in screen.get("widgets", []) if w.get("widget_type") == "AppBar"]
        others = [w for w in screen.get("widgets", []) if w.get("widget_type") != "AppBar"]

        for w in appbars:
            self._add_widget_tile(w, w["id"] == selected_id, is_appbar=True)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent;")
        inner = QWidget()
        inner_lay = QVBoxLayout(inner)
        inner_lay.setSpacing(10)
        inner_lay.setContentsMargins(8, 8, 8, 8)
        for w in others:
            self._add_widget_tile(w, w["id"] == selected_id, target_layout=inner_lay)
        inner_lay.addStretch()
        scroll.setWidget(inner)
        self.root.addWidget(scroll, 1)

        if screen.get("use_bottom_nav") and bottom_nav.get("enabled") and bottom_nav.get("items"):
            bar = QFrame()
            bar.setStyleSheet("background: #f8fafc; border-top: 1px solid #cbd5e1; border-radius: 10px;")
            bh = QHBoxLayout(bar)
            bh.setContentsMargins(6, 6, 6, 6)
            for idx, it in enumerate(bottom_nav["items"][:5]):
                lbl = QLabel(f"{it.get('label', 'Tab')}")
                lbl.setAlignment(Qt.AlignCenter)
                clr = it.get("color", "#2563EB") if idx == 0 else "#64748b"
                lbl.setStyleSheet(f"color: {clr}; font-size: 11px; font-weight: {'bold' if idx == 0 else 'normal'};")
                bh.addWidget(lbl)
            self.root.addWidget(bar)

    def _add_widget_tile(self, w: dict, selected: bool, is_appbar: bool = False, target_layout=None) -> None:
        props = w.get("props", {})
        if props.get("visible") is False:
            return
        wtype = w.get("widget_type", "Widget")
        text = str(props.get("text", wtype))
        bg = props.get("bg_color", "#2563EB" if wtype == "ElevatedButton" else "#F8FAFC")
        fg = props.get("text_color", "#FFFFFF" if wtype in ("ElevatedButton", "AppBar") else "#0F172A")
        radius = int(props.get("radius", 10))
        fsize = int(props.get("font_size", 14))

        btn = QPushButton()
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda _=False, wid=w["id"]: self.on_select(wid))

        if is_appbar:
            btn.setText(text)
            btn.setMinimumHeight(46)
            btn.setStyleSheet(
                f"background: {bg}; color: {fg}; font-size: 16px; font-weight: bold; "
                f"border-radius: 12px; border: {'2px solid #f59e0b' if selected else 'none'};"
            )
            self.root.addWidget(btn)
            return

        if wtype in ("TextField", "TextFormField", "Email Field", "Password Field", "Search Field", "Number Field"):
            disp = "••••••••" if "Password" in wtype else text
            btn.setText(f"  {disp}")
            btn.setMinimumHeight(42)
            btn.setStyleSheet(
                f"text-align: left; background: #ffffff; color: #475569; font-size: 13px; "
                f"border: {'2px solid #2563eb' if selected else '1px solid #cbd5e1'}; border-radius: {radius}px;"
            )
        elif wtype in ("ElevatedButton", "FilledButton", "Gradient Button", "Animated Button", "Loading Button", "Custom Button"):
            btn.setText(text)
            btn.setMinimumHeight(42)
            btn.setStyleSheet(
                f"background: {bg}; color: {fg}; font-size: {fsize}px; font-weight: bold; "
                f"border: {'2px solid #f59e0b' if selected else 'none'}; border-radius: {radius}px;"
            )
        elif wtype in ("TextButton", "OutlinedButton"):
            btn.setText(text)
            btn.setMinimumHeight(36)
            border = "1px solid #2563eb" if wtype == "OutlinedButton" else "none"
            btn.setStyleSheet(
                f"background: transparent; color: {fg}; font-size: {fsize}px; "
                f"border: {'2px dashed #2563eb' if selected else border}; border-radius: {radius}px;"
            )
        elif wtype == "Avatar":
            btn.setText(text[:2] or "F")
            btn.setFixedSize(64, 64)
            btn.setStyleSheet(
                f"background: {bg}; color: {fg}; font-size: 22px; font-weight: bold; "
                f"border-radius: 32px; border: {'2px solid #2563eb' if selected else 'none'};"
            )
            row = QHBoxLayout()
            row.addStretch()
            row.addWidget(btn)
            row.addStretch()
            target_layout.addLayout(row)
            return
        else:
            btn.setText(f"[{wtype}] {text}")
            btn.setMinimumHeight(46)
            btn.setStyleSheet(
                f"background: {bg}; color: {fg}; font-size: {fsize}px; "
                f"border: {'2px solid #2563eb' if selected else '1px solid #e2e8f0'}; border-radius: {radius}px;"
            )
        target_layout.addWidget(btn)


class VisualBuilderPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        self.device_mode = "phone"
        page_header(self.root, c.t("visual_builder"), c.t("visual_builder_sub"))

        # Top Toolbar
        bar = Panel()
        bh = QHBoxLayout()
        bar.box.addLayout(bh)

        self.undo_btn = QPushButton("↩ " + c.t("undo"))
        self.redo_btn = QPushButton("↪ " + c.t("redo"))
        self.undo_btn.clicked.connect(self.do_undo)
        self.redo_btn.clicked.connect(self.do_redo)

        self.screen_combo = QComboBox()
        self.screen_combo.currentIndexChanged.connect(self.on_screen_changed)

        self.dev_btns = {}
        for mode, lbl, dims in (("phone", c.t("phone"), "390×844"), ("tablet", c.t("tablet"), "768×1024"), ("desktop", c.t("desktop"), "1280×800")):
            b = QPushButton(f"{lbl}")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, m=mode: self.set_device(m))
            self.dev_btns[mode] = b
        self.dev_btns["phone"].setChecked(True)
        self.dims_lbl = QLabel("390×844")
        self.dims_lbl.setObjectName("muted")

        preview_btn = QPushButton("▶ " + c.t("live_preview"))
        preview_btn.setObjectName("success")
        preview_btn.clicked.connect(self.open_live_preview)

        save_btn = QPushButton("💾 " + c.t("save"))
        save_btn.setObjectName("primary")
        save_btn.clicked.connect(self.save_workspace)

        bh.addWidget(self.undo_btn)
        bh.addWidget(self.redo_btn)
        bh.addWidget(self.screen_combo)
        for b in self.dev_btns.values():
            bh.addWidget(b)
        bh.addWidget(self.dims_lbl)
        bh.addStretch()
        bh.addWidget(preview_btn)
        bh.addWidget(save_btn)
        self.root.addWidget(bar)

        # Main 3-column workspace
        cols = QHBoxLayout()
        self.root.addLayout(cols, 1)

        # Col 1: Widget Palette + Screen Layers
        left = Panel()
        left.setFixedWidth(250)
        self.palette_search = QLineEdit()
        self.palette_search.setPlaceholderText(c.t("search"))
        self.palette_search.textChanged.connect(self.populate_palette)
        left.box.addWidget(QLabel("<b>مكتبة العناصر · اسحب وأفلت</b>" if c.rtl else "<b>Widgets · Drag & Drop</b>"))
        left.box.addWidget(self.palette_search)

        self.cat_combo = QComboBox()
        self.cat_combo.addItem("الكل (64+)" if c.rtl else "All (64+)", "all")
        for cid, ar, en, _ in widget_library.CATEGORIES:
            self.cat_combo.addItem(ar if c.rtl else en, cid)
        self.cat_combo.currentIndexChanged.connect(self.populate_palette)
        left.box.addWidget(self.cat_combo)

        self.palette = _DraggablePaletteList()
        self.palette.setDragEnabled(True)
        self.palette.itemDoubleClicked.connect(lambda it: self.add_widget(it.data(Qt.UserRole)))
        left.box.addWidget(self.palette, 1)

        left.box.addWidget(QLabel(f"<b>{c.t('screen_layers')}</b>"))
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemClicked.connect(self.on_tree_clicked)
        left.box.addWidget(self.tree, 1)

        tree_btns = QHBoxLayout()
        b_up = QPushButton("↑")
        b_dn = QPushButton("↓")
        b_del = QPushButton("🗑")
        b_del.setObjectName("danger")
        b_up.clicked.connect(lambda: self.move_widget(-1))
        b_dn.clicked.connect(lambda: self.move_widget(1))
        b_del.clicked.connect(self.delete_selected_widget)
        for b in (b_up, b_dn, b_del):
            tree_btns.addWidget(b)
        left.box.addLayout(tree_btns)
        cols.addWidget(left)

        # Col 2: Interactive Device Canvas
        canvas_wrap = Panel()
        cw_top = QHBoxLayout()
        cw_top.addWidget(QLabel("Canvas · Drag & Drop"))
        cw_top.addStretch()
        self.canvas_meta = QLabel("iPhone 14 · 390×844 · Hot Reload ✓")
        self.canvas_meta.setObjectName("muted")
        cw_top.addWidget(self.canvas_meta)
        canvas_wrap.box.addLayout(cw_top)

        canvas_scroll = QScrollArea()
        canvas_scroll.setWidgetResizable(True)
        canvas_scroll.setFrameShape(QFrame.NoFrame)
        holder = QWidget()
        holder_lay = QHBoxLayout(holder)
        holder_lay.addStretch()
        self.canvas = _DeviceCanvas(self.select_widget, self.add_widget)
        holder_lay.addWidget(self.canvas)
        holder_lay.addStretch()
        canvas_scroll.setWidget(holder)
        canvas_wrap.box.addWidget(canvas_scroll, 1)
        cols.addWidget(canvas_wrap, 1)

        # Col 3: Properties Inspector
        right = Panel()
        right.setFixedWidth(280)
        right.box.addWidget(QLabel(f"<b>{c.t('properties')}</b>"))
        self.prop_header = QLabel("-")
        self.prop_header.setObjectName("muted")
        right.box.addWidget(self.prop_header)

        prop_scroll = QScrollArea()
        prop_scroll.setWidgetResizable(True)
        prop_scroll.setFrameShape(QFrame.NoFrame)
        pw = QWidget()
        self.prop_form = QVBoxLayout(pw)
        self.prop_name = QLineEdit()
        self.prop_text = QLineEdit()
        self.prop_bg = QLineEdit("#2563EB")
        self.prop_fg = QLineEdit("#FFFFFF")
        self.prop_size = QSpinBox()
        self.prop_size.setRange(8, 72)
        self.prop_size.setValue(14)
        self.prop_radius = QSlider(Qt.Horizontal)
        self.prop_radius.setRange(0, 36)
        self.prop_shadow = QSlider(Qt.Horizontal)
        self.prop_shadow.setRange(0, 16)
        self.prop_align = QComboBox()
        self.prop_align.addItems(["Center", "Start", "End", "Stretch"])
        self.prop_anim = QComboBox()
        self.prop_anim.addItems(["Fade", "Slide", "Scale", "None"])
        self.prop_visible = QCheckBox("إظهار" if c.rtl else "Visible")
        self.prop_enabled = QCheckBox("تفعيل" if c.rtl else "Enabled")

        for lbl, w in (
            ("ID / Name", self.prop_name),
            ("النص / Title" if c.rtl else "Text", self.prop_text),
        ):
            self.prop_form.addWidget(QLabel(lbl))
            self.prop_form.addWidget(w)

        for lbl, ed in (("لون الخلفية" if c.rtl else "Background", self.prop_bg), ("لون النص" if c.rtl else "Text Color", self.prop_fg)):
            self.prop_form.addWidget(QLabel(lbl))
            r = QHBoxLayout()
            r.addWidget(ed, 1)
            pick = QPushButton("🎨")
            pick.setFixedWidth(36)
            pick.clicked.connect(lambda _=False, e=ed: self.pick_color(e))
            r.addWidget(pick)
            self.prop_form.addLayout(r)

        for lbl, w in (
            ("حجم الخط" if c.rtl else "Font Size", self.prop_size),
            ("Radius", self.prop_radius),
            ("Shadow", self.prop_shadow),
            ("المحاذاة" if c.rtl else "Alignment", self.prop_align),
            ("Animation", self.prop_anim),
        ):
            self.prop_form.addWidget(QLabel(lbl))
            self.prop_form.addWidget(w)

        self.prop_form.addWidget(self.prop_visible)
        self.prop_form.addWidget(self.prop_enabled)

        apply_btn = QPushButton("✔ " + c.t("apply"))
        apply_btn.clicked.connect(self.apply_properties)
        self.prop_form.addWidget(apply_btn)

        act_btn = QPushButton(c.t("setup_action"))
        act_btn.setObjectName("primary")
        act_btn.clicked.connect(self.open_action_editor)
        self.prop_form.addWidget(act_btn)
        self.prop_form.addStretch()

        prop_scroll.setWidget(pw)
        right.box.addWidget(prop_scroll, 1)
        cols.addWidget(right)

        self.populate_palette()
        self.refresh()

    def populate_palette(self):
        self.palette.clear()
        q = self.palette_search.text().strip().lower()
        cat = self.cat_combo.currentData()
        for w in widget_library.all_widgets():
            if cat != "all" and w.category != cat:
                continue
            if q and q not in w.name.lower():
                continue
            it = QListWidgetItem(f"{w.icon}  {w.name}")
            it.setData(Qt.UserRole, w.name)
            self.palette.addItem(it)

    def refresh(self):
        st = self.ctx.studio
        self.undo_btn.setEnabled(st.can_undo())
        self.redo_btn.setEnabled(st.can_redo())
        self.screen_combo.blockSignals(True)
        self.screen_combo.clear()
        for s in st.screens:
            self.screen_combo.addItem(s["name"], s["id"])
        idx = self.screen_combo.findData(st.active_screen_id)
        if idx >= 0:
            self.screen_combo.setCurrentIndex(idx)
        self.screen_combo.blockSignals(False)

        scr = st.active_screen()
        self.tree.clear()
        if scr:
            root_it = QTreeWidgetItem([f"Scaffold ({scr['name']})"])
            for w in scr.get("widgets", []):
                ch = QTreeWidgetItem([f"{w.get('name') or w['widget_type']} · {w['widget_type']}"])
                ch.setData(0, Qt.UserRole, w["id"])
                root_it.addChild(ch)
            self.tree.addTopLevelItem(root_it)
            root_it.setExpanded(True)

            if not st.selected_widget_id and scr.get("widgets"):
                st.selected_widget_id = scr["widgets"][0]["id"]
            self.canvas.render_screen(scr, st.selected_widget_id, st.data.get("bottom_nav", {}), self.device_mode)
            self.load_properties()

    def on_screen_changed(self):
        sid = self.screen_combo.currentData()
        if sid:
            self.ctx.studio.active_screen_id = sid
            self.ctx.studio.selected_widget_id = ""
            self.refresh()

    def set_device(self, mode: str):
        self.device_mode = mode
        for m, b in self.dev_btns.items():
            b.setChecked(m == mode)
        dims = {"phone": "390×844", "tablet": "768×1024", "desktop": "1280×800"}[mode]
        self.dims_lbl.setText(dims)
        self.canvas_meta.setText(f"{mode.capitalize()} · {dims} · Hot Reload ✓")
        self.refresh()

    def select_widget(self, widget_id: str):
        self.ctx.studio.selected_widget_id = widget_id
        self.refresh()

    def on_tree_clicked(self, item: QTreeWidgetItem):
        wid = item.data(0, Qt.UserRole)
        if wid:
            self.select_widget(wid)

    def add_widget(self, widget_type: str):
        if not widget_type:
            return
        st = self.ctx.studio
        scr = st.active_screen()
        if not scr:
            return
        st.snapshot()
        node = widget_library.make_node(widget_type)
        scr.setdefault("widgets", []).append(node)
        st.selected_widget_id = node["id"]
        self.ctx.refresh_studio()

    def move_widget(self, delta: int):
        st = self.ctx.studio
        scr = st.active_screen()
        if not scr or not st.selected_widget_id:
            return
        widgets = scr.get("widgets", [])
        idx = next((i for i, w in enumerate(widgets) if w["id"] == st.selected_widget_id), -1)
        new_idx = idx + delta
        if idx < 0 or not (0 <= new_idx < len(widgets)):
            return
        st.snapshot()
        widgets[idx], widgets[new_idx] = widgets[new_idx], widgets[idx]
        self.ctx.refresh_studio()

    def delete_selected_widget(self):
        st = self.ctx.studio
        scr = st.active_screen()
        if not scr or not st.selected_widget_id:
            return
        st.snapshot()
        scr["widgets"] = [w for w in scr.get("widgets", []) if w["id"] != st.selected_widget_id]
        st.selected_widget_id = scr["widgets"][0]["id"] if scr["widgets"] else ""
        self.ctx.refresh_studio()

    def load_properties(self):
        st = self.ctx.studio
        scr = st.active_screen()
        w = st.find_widget(scr, st.selected_widget_id)
        if not w:
            self.prop_header.setText("-")
            return
        props = w.get("props", {})
        self.prop_header.setText(f"{w['widget_type']} · {w.get('name', '')}")
        self.prop_name.setText(str(w.get("name", "")))
        self.prop_text.setText(str(props.get("text", "")))
        self.prop_bg.setText(str(props.get("bg_color", "#2563EB")))
        self.prop_fg.setText(str(props.get("text_color", "#FFFFFF")))
        self.prop_size.setValue(int(props.get("font_size", 14)))
        self.prop_radius.setValue(int(props.get("radius", 10)))
        self.prop_shadow.setValue(int(props.get("shadow", 2)))
        self.prop_align.setCurrentText(str(props.get("alignment", "Center")))
        self.prop_anim.setCurrentText(str(props.get("animation", "Fade")))
        self.prop_visible.setChecked(bool(props.get("visible", True)))
        self.prop_enabled.setChecked(bool(props.get("enabled", True)))

    def apply_properties(self):
        st = self.ctx.studio
        scr = st.active_screen()
        w = st.find_widget(scr, st.selected_widget_id)
        if not w:
            return
        st.snapshot()
        w["name"] = self.prop_name.text().strip() or w["name"]
        props = w.setdefault("props", {})
        props["text"] = self.prop_text.text()
        props["bg_color"] = self.prop_bg.text().strip() or "#2563EB"
        props["text_color"] = self.prop_fg.text().strip() or "#FFFFFF"
        props["font_size"] = self.prop_size.value()
        props["radius"] = self.prop_radius.value()
        props["shadow"] = self.prop_shadow.value()
        props["alignment"] = self.prop_align.currentText()
        props["animation"] = self.prop_anim.currentText()
        props["visible"] = self.prop_visible.isChecked()
        props["enabled"] = self.prop_enabled.isChecked()
        self.ctx.refresh_studio()

    def pick_color(self, line_edit: QLineEdit):
        c = QColorDialog.getColor(QColor(line_edit.text() or "#2563EB"), self)
        if c.isValid():
            line_edit.setText(c.name().upper())

    def do_undo(self):
        if self.ctx.studio.undo():
            self.ctx.refresh_studio()

    def do_redo(self):
        if self.ctx.studio.redo():
            self.ctx.refresh_studio()

    def save_workspace(self):
        p = self.ctx.studio.save()
        QMessageBox.information(self, self.ctx.t("save"), f"{self.ctx.t('saved')}\n{p}")

    def open_action_editor(self):
        if self.ctx.window:
            self.ctx.window.go_to_key("nav_actions")

    def open_live_preview(self):
        from core import code_generator

        scr = self.ctx.studio.active_screen()
        if not scr:
            return
        files = code_generator.generate_project_files(self.ctx.studio.data)
        snake = "".join(("_" + ch.lower() if ch.isupper() and i > 0 else ch.lower()) for i, ch in enumerate(scr["name"]))
        code = files.get(f"lib/screens/{snake}.dart", "// empty")
        dlg = QDialog(self)
        dlg.setWindowTitle(f"{self.ctx.t('live_preview')} — {scr['name']}")
        dlg.resize(640, 520)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(f"Screen: <b>{scr['name']}</b> ({scr.get('route', '/')})"))
        ed = QPlainTextEdit(code)
        ed.setObjectName("code")
        ed.setReadOnly(True)
        lay.addWidget(ed, 1)
        close = QPushButton(self.ctx.t("close"))
        close.clicked.connect(dlg.accept)
        lay.addWidget(close)
        dlg.exec()


# ------------------------------------------------------------------ 64-Widget Library Page
class WidgetLibraryPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("widgets_title"), c.t("widgets_sub"))

        cols = QHBoxLayout()
        self.root.addLayout(cols, 1)

        grouped = widget_library.by_category()
        for cid, ar, en, color in reversed(widget_library.CATEGORIES) if c.rtl else widget_library.CATEGORIES:
            items = grouped.get(cid, [])
            p = Panel()
            hdr = QLabel(f"{ar if c.rtl else en}   ({len(items)})")
            hdr.setAlignment(Qt.AlignCenter)
            hdr.setStyleSheet(f"background: {color}; color: white; font-weight: bold; padding: 8px; border-radius: 10px;")
            p.box.addWidget(hdr)

            lw = QListWidget()
            for w in items:
                it = QListWidgetItem(f"{w.icon}  {w.name}" + (" ★" if w.custom else ""))
                it.setData(Qt.UserRole, w)
                lw.addItem(it)
            lw.itemClicked.connect(self.on_select)
            lw.itemDoubleClicked.connect(self.on_add_to_screen)
            p.box.addWidget(lw, 1)
            cols.addWidget(p)

        info = Panel()
        row = QHBoxLayout()
        info.box.addLayout(row)
        self.detail = QLabel(
            "انقر على أي عنصر لعرض خصائصه وكود Dart، أو انقر مرتين لإضافته للشاشة الحالية. "
            f"يمكنك إضافة عناصر JSON مخصصة في: {widget_library.custom_widgets_dir()}"
            if c.rtl else
            "Click any widget to inspect its Dart template, or double-click to add it to the active screen. "
            f"Drop custom JSON widgets into: {widget_library.custom_widgets_dir()}"
        )
        self.detail.setWordWrap(True)
        self.add_btn = QPushButton("＋ " + ("إضافة للشاشة الحالية" if c.rtl else "Add to Active Screen"))
        self.add_btn.setObjectName("primary")
        self.add_btn.setEnabled(False)
        self.add_btn.clicked.connect(self.add_selected)
        self.selected_wdef = None
        row.addWidget(self.detail, 1)
        row.addWidget(self.add_btn)
        self.root.addWidget(info)

    def on_select(self, item: QListWidgetItem):
        w = item.data(Qt.UserRole)
        self.selected_wdef = w
        self.add_btn.setEnabled(True)
        ev = ", ".join(w.events) or "None"
        self.detail.setText(f"<b>{w.name}</b> | Events: {ev}<br><code>{w.dart_template[:140]}...</code>")

    def on_add_to_screen(self, item: QListWidgetItem):
        self.selected_wdef = item.data(Qt.UserRole)
        self.add_selected()

    def add_selected(self):
        if not self.selected_wdef:
            return
        st = self.ctx.studio
        scr = st.active_screen()
        if not scr:
            return
        st.snapshot()
        node = widget_library.make_node(self.selected_wdef.name)
        scr.setdefault("widgets", []).append(node)
        st.selected_widget_id = node["id"]
        self.ctx.refresh_studio()
        if self.ctx.window:
            self.ctx.window.go_to_key("nav_visual_builder")


# ------------------------------------------------------------------ Screen Manager
class ScreenManagerPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("screens_title"), c.t("screens_sub"))

        body = QHBoxLayout()
        self.root.addLayout(body, 1)

        # Left: Connection Diagram + Navigation Validator
        left_col = QVBoxLayout()
        diag_panel = Panel()
        diag_panel.box.addWidget(QLabel("<b>مخطط الارتباط بين الشاشات</b>" if c.rtl else "<b>Screen Connection Diagram</b>"))
        self.scene = QGraphicsScene()
        self.graph_view = QGraphicsView(self.scene)
        self.graph_view.setRenderHint(QPainter.Antialiasing)
        self.graph_view.setMinimumHeight(340)
        diag_panel.box.addWidget(self.graph_view, 1)
        left_col.addWidget(diag_panel, 2)

        val_panel = Panel()
        val_panel.box.addWidget(QLabel("<b>فحص التنقل</b>" if c.rtl else "<b>Navigation Validator</b>"))
        self.val_box = QVBoxLayout()
        val_panel.box.addLayout(self.val_box)
        left_col.addWidget(val_panel, 1)
        body.addLayout(left_col, 3)

        # Right: Screens List + Quick Templates
        right_col = QVBoxLayout()
        list_panel = Panel()
        self.list_hdr = QLabel("<b>الشاشات</b>")
        list_panel.box.addWidget(self.list_hdr)
        self.screens_list = QListWidget()
        list_panel.box.addWidget(self.screens_list, 1)

        btn_row = QHBoxLayout()
        for lbl, fn, obj in (
            ("★ " + ("رئيسية" if c.rtl else "Set Home"), self.set_home, ""),
            ("⧉ " + ("نسخ" if c.rtl else "Duplicate"), self.duplicate, ""),
            ("✎ " + ("تحرير" if c.rtl else "Open"), self.open_in_builder, "primary"),
            ("✕", self.delete_scr, "danger"),
        ):
            b = QPushButton(lbl)
            if obj:
                b.setObjectName(obj)
            b.clicked.connect(fn)
            btn_row.addWidget(b)
        list_panel.box.addLayout(btn_row)
        right_col.addWidget(list_panel, 2)

        tpl_panel = Panel()
        tpl_panel.box.addWidget(QLabel("<b>شاشة جديدة من قالب</b>" if c.rtl else "<b>New Screen from Template</b>"))
        self.custom_name = QLineEdit()
        self.custom_name.setPlaceholderText("اسم مخصص (اختياري)..." if c.rtl else "Custom name (optional)...")
        tpl_panel.box.addWidget(self.custom_name)
        grid = QGridLayout()
        for idx, tname in enumerate(screen_manager.QUICK_SCREEN_TEMPLATES):
            b = QPushButton(tname)
            b.clicked.connect(lambda _=False, tn=tname: self.create_from_tpl(tn))
            grid.addWidget(b, idx // 3, idx % 3)
        tpl_panel.box.addLayout(grid)
        right_col.addWidget(tpl_panel, 1)
        body.addLayout(right_col, 2)

        self.refresh()

    def refresh(self):
        st = self.ctx.studio
        c = self.ctx
        self.list_hdr.setText(f"<b>{'الشاشات' if c.rtl else 'Screens'} · {len(st.screens)}</b>")
        self.screens_list.clear()
        for s in st.screens:
            star = "★ " if s.get("is_home") else "☆ "
            it = QListWidgetItem(f"{star}{s['name']}   ({s.get('route', '/')})")
            it.setData(Qt.UserRole, s["id"])
            self.screens_list.addItem(it)
            if s["id"] == st.active_screen_id:
                self.screens_list.setCurrentItem(it)

        # Redraw connection graph
        self.scene.clear()
        coords: dict[str, QPointF] = {}
        cols = 3
        for idx, s in enumerate(st.screens):
            r, col = divmod(idx, cols)
            x, y = col * 190 + 20, r * 95 + 20
            coords[s["name"]] = QPointF(x + 70, y + 22)
            rect = QGraphicsRectItem(x, y, 140, 44)
            is_home = s.get("is_home")
            rect.setBrush(QBrush(QColor("#2563EB" if is_home else "#EFF6FF")))
            rect.setPen(QPen(QColor("#1D4ED8"), 2))
            self.scene.addItem(rect)
            txt = QGraphicsSimpleTextItem(s["name"])
            txt.setBrush(QBrush(QColor("#FFFFFF" if is_home else "#0F172A")))
            txt.setPos(x + 12, y + 13)
            self.scene.addItem(txt)

        for src, tgt, _lbl, ok in screen_manager.extract_navigation_edges(st):
            p1 = coords.get(src)
            p2 = coords.get(tgt)
            if p1 and p2:
                pen = QPen(QColor("#2563EB"), 2)
                self.scene.addLine(p1.x(), p1.y() + 20, p2.x(), p2.y() - 20, pen)
            elif p1:
                pen = QPen(QColor("#DC2626"), 2, Qt.DashLine)
                self.scene.addLine(p1.x(), p1.y() + 20, p1.x() + 50, p1.y() + 65, pen)
                miss = QGraphicsSimpleTextItem(f"? {tgt}")
                miss.setBrush(QBrush(QColor("#DC2626")))
                miss.setPos(p1.x() + 20, p1.y() + 65)
                self.scene.addItem(miss)

        # Navigation validation
        _clear(self.val_box)
        for iss in screen_manager.validate_navigation(st):
            row = QHBoxLayout()
            badge = QLabel("خطأ" if iss.severity == "error" else "تنبيه" if iss.severity == "warning" else "تم")
            badge.setObjectName("badge_err" if iss.severity == "error" else "badge_warn" if iss.severity == "warning" else "badge_ok")
            msg = QLabel(iss.message_ar if c.rtl else iss.message_en)
            msg.setWordWrap(True)
            row.addWidget(badge)
            row.addWidget(msg, 1)
            self.val_box.addLayout(row)

    def _selected_id(self) -> str:
        it = self.screens_list.currentItem()
        return it.data(Qt.UserRole) if it else ""

    def set_home(self):
        sid = self._selected_id()
        if sid:
            screen_manager.set_home_screen(self.ctx.studio, sid)
            self.ctx.refresh_studio()

    def duplicate(self):
        sid = self._selected_id()
        if sid:
            screen_manager.duplicate_screen(self.ctx.studio, sid)
            self.ctx.refresh_studio()

    def delete_scr(self):
        sid = self._selected_id()
        if sid and screen_manager.delete_screen(self.ctx.studio, sid):
            self.ctx.refresh_studio()

    def open_in_builder(self):
        sid = self._selected_id()
        if sid:
            self.ctx.studio.active_screen_id = sid
            self.ctx.studio.selected_widget_id = ""
        if self.ctx.window:
            self.ctx.window.go_to_key("nav_visual_builder")

    def create_from_tpl(self, tpl_name: str):
        screen_manager.create_screen_from_template(self.ctx.studio, tpl_name, self.custom_name.text())
        self.custom_name.clear()
        self.ctx.refresh_studio()
