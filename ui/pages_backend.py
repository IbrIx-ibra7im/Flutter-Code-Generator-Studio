"""Backend & Integration Pages: Database Manager, API Manager, Firebase, Supabase, GitHub."""
from __future__ import annotations

import json
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView,
    QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QPlainTextEdit, QPushButton, QRadioButton, QScrollArea, QTabWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from core import api_manager, database_manager, firebase_supabase, github_manager
from .common import Panel, Worker, page_header
from .pages import Page


# ------------------------------------------------------------------ Database Manager
class DatabaseManagerPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("database_title"), c.t("database_sub"))

        # Providers Panel
        prov_panel = Panel()
        prov_panel.box.addWidget(QLabel("<b>مزود قاعدة البيانات</b>" if c.rtl else "<b>Database Provider</b>"))
        self.prov_btns = {}
        for title_ar, title_en, grp in (
            ("قواعد البيانات المحلية", "Local Databases", database_manager.LOCAL_PROVIDERS),
            ("قواعد البيانات السحابية", "Cloud Databases", database_manager.CLOUD_PROVIDERS),
            ("قواعد البيانات الخادمية — عبر Backend API آمن فقط", "Server Databases (via Secure Backend API)", database_manager.SERVER_PROVIDERS),
        ):
            r = QHBoxLayout()
            r.addWidget(QLabel(f"<b>{title_ar if c.rtl else title_en}:</b>"))
            for p in grp:
                b = QPushButton(p)
                b.setCheckable(True)
                b.clicked.connect(lambda _=False, pv=p: self.select_provider(pv))
                self.prov_btns[p] = b
                r.addWidget(b)
            r.addStretch()
            prov_panel.box.addLayout(r)
        self.root.addWidget(prov_panel)

        # Middle: Table Designer | Connection & DataTable CRUD
        mid = QHBoxLayout()
        self.root.addLayout(mid, 2)

        # Table Designer
        td_panel = Panel()
        top_td = QHBoxLayout()
        top_td.addWidget(QLabel("<b>مصمم الجداول</b>" if c.rtl else "<b>Table Designer</b>"))
        self.table_combo = QComboBox()
        self.table_combo.currentIndexChanged.connect(self.on_table_changed)
        top_td.addWidget(self.table_combo, 1)
        td_panel.box.addLayout(top_td)

        self.fields_table = QTableWidget(0, 5)
        self.fields_table.setHorizontalHeaderLabels(["الحقل", "النوع", "PK", "FK", "Null"] if c.rtl else ["Field", "Type", "PK", "FK", "Null"])
        self.fields_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        td_panel.box.addWidget(self.fields_table, 1)

        td_btns = QHBoxLayout()
        for lbl, fn in (
            ("＋ حقل" if c.rtl else "＋ Field", self.add_field),
            ("＋ جدول" if c.rtl else "＋ Table", self.add_table),
            ("علاقة 1:N" if c.rtl else "1:N Relation", self.add_relation),
        ):
            b = QPushButton(lbl)
            b.clicked.connect(fn)
            td_btns.addWidget(b)
        td_panel.box.addLayout(td_btns)
        mid.addWidget(td_panel, 3)

        # Connection + DataTable
        conn_panel = Panel()
        self.conn_hdr = QLabel("<b>الاتصال</b>")
        conn_panel.box.addWidget(self.conn_hdr)
        self.url_ed = QLineEdit()
        self.url_ed.setLayoutDirection(Qt.LeftToRight)
        self.key_ed = QLineEdit()
        self.key_ed.setLayoutDirection(Qt.LeftToRight)
        self.key_ed.setEchoMode(QLineEdit.Password)
        conn_panel.box.addWidget(QLabel("Project / API URL"))
        conn_panel.box.addWidget(self.url_ed)
        conn_panel.box.addWidget(QLabel("Publishable Key / Anon"))
        conn_panel.box.addWidget(self.key_ed)

        cr = QHBoxLayout()
        self.test_btn = QPushButton("اختبار الاتصال" if c.rtl else "Test Connection")
        self.test_btn.setObjectName("primary")
        self.test_btn.clicked.connect(self.test_conn)
        save_btn = QPushButton(c.t("save"))
        save_btn.clicked.connect(self.save_conn)
        self.conn_status = QLabel("")
        cr.addWidget(self.test_btn)
        cr.addWidget(save_btn)
        cr.addWidget(self.conn_status, 1)
        conn_panel.box.addLayout(cr)

        conn_panel.box.addWidget(QLabel("<b>عرض البيانات DataTable</b>" if c.rtl else "<b>DataTable Preview</b>"))
        self.data_table = QTableWidget(0, 3)
        self.data_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        conn_panel.box.addWidget(self.data_table, 1)

        dr = QHBoxLayout()
        for lbl, fn, obj in (
            ("＋ " + c.t("add"), self.add_row, ""),
            ("✎ " + c.t("edit"), self.edit_row, ""),
            ("✕ " + c.t("delete"), self.delete_row, "danger"),
        ):
            b = QPushButton(lbl)
            if obj:
                b.setObjectName(obj)
            b.clicked.connect(fn)
            dr.addWidget(b)
        conn_panel.box.addLayout(dr)
        mid.addWidget(conn_panel, 2)

        # Auto Code Generation
        gen_panel = Panel()
        gen_row = QHBoxLayout()
        gen_row.addWidget(QLabel("<b>التوليد التلقائي:</b>" if c.rtl else "<b>Auto Codegen:</b>"))
        for target in ("Models", "CRUD", "Repository", "Services", "Database Provider", "SQL Schema"):
            b = QPushButton(target)
            b.clicked.connect(lambda _=False, t=target: self.preview_codegen(t))
            gen_row.addWidget(b)
        gen_row.addStretch()
        gen_panel.box.addLayout(gen_row)
        self.code_out = QPlainTextEdit()
        self.code_out.setObjectName("code")
        self.code_out.setReadOnly(True)
        self.code_out.setMaximumHeight(130)
        gen_panel.box.addWidget(self.code_out)
        self.root.addWidget(gen_panel)

        self.refresh()

    def _db(self) -> dict:
        return self.ctx.studio.data.setdefault("database", {})

    def _active_table(self) -> dict | None:
        tables = self._db().get("tables", [])
        cur = self.table_combo.currentText() or self._db().get("active_table", "")
        for t in tables:
            if t["name"] == cur:
                return t
        return tables[0] if tables else None

    def refresh(self):
        db = self._db()
        prov = db.get("provider", "Supabase")
        for k, b in self.prov_btns.items():
            b.setChecked(k == prov)
        self.conn_hdr.setText(f"<b>{'الاتصال' if self.ctx.rtl else 'Connection'} — {prov}</b>")
        self.url_ed.setText(db.get("url", ""))
        self.key_ed.setText(db.get("anon_key", ""))

        self.table_combo.blockSignals(True)
        self.table_combo.clear()
        for t in db.get("tables", []):
            self.table_combo.addItem(t["name"])
        idx = self.table_combo.findText(db.get("active_table", ""))
        if idx >= 0:
            self.table_combo.setCurrentIndex(idx)
        self.table_combo.blockSignals(False)

        self._render_table_details()
        self.preview_codegen("Models")

    def _render_table_details(self):
        t = self._active_table()
        if not t:
            return
        fields = t.get("fields", [])
        self.fields_table.setRowCount(len(fields))
        for r, f in enumerate(fields):
            self.fields_table.setItem(r, 0, QTableWidgetItem(f.get("name", "")))
            self.fields_table.setItem(r, 1, QTableWidgetItem(f.get("type", "String")))
            self.fields_table.setItem(r, 2, QTableWidgetItem("PK" if f.get("pk") else ""))
            self.fields_table.setItem(r, 3, QTableWidgetItem(f.get("fk", "")))
            self.fields_table.setItem(r, 4, QTableWidgetItem("نعم" if f.get("nullable") else "لا"))

        rows = t.get("rows", [])
        cols = [f["name"] for f in fields[:4]] or ["id"]
        self.data_table.setColumnCount(len(cols))
        self.data_table.setHorizontalHeaderLabels(cols)
        self.data_table.setRowCount(len(rows))
        for r_idx, row in enumerate(rows):
            for c_idx, cname in enumerate(cols):
                self.data_table.setItem(r_idx, c_idx, QTableWidgetItem(str(row.get(cname, ""))))

    def select_provider(self, prov: str):
        self.ctx.studio.snapshot()
        self._db()["provider"] = prov
        self.ctx.refresh_studio()

    def on_table_changed(self):
        self._db()["active_table"] = self.table_combo.currentText()
        self._render_table_details()

    def save_conn(self):
        if firebase_supabase.is_service_role_key(self.key_ed.text()):
            QMessageBox.critical(self, "Security", "Service Role Key cannot be embedded in Flutter!")
            return
        self._db()["url"] = self.url_ed.text().strip()
        self._db()["anon_key"] = self.key_ed.text().strip()
        self.ctx.studio.save()
        QMessageBox.information(self, self.ctx.t("save"), self.ctx.t("saved"))

    def test_conn(self):
        db = self._db()
        prov = db.get("provider", "Supabase")
        url, key, tbl = self.url_ed.text().strip(), self.key_ed.text().strip(), self.table_combo.currentText()
        self.test_btn.setEnabled(False)
        w = Worker(lambda emit: database_manager.test_connection(prov, url, key, tbl))
        self.ctx.start(w, on_done=self._on_tested, on_fail=lambda e: self.test_btn.setEnabled(True))

    def _on_tested(self, res):
        self.test_btn.setEnabled(True)
        ok, ms, msg = res
        self.conn_status.setText(f"{'✔ متصل' if ok else '✘'} {ms}ms ({msg})")
        self.conn_status.setObjectName("badge_ok" if ok else "badge_err")
        self.conn_status.style().unpolish(self.conn_status)
        self.conn_status.style().polish(self.conn_status)

    def add_field(self):
        t = self._active_table()
        if not t:
            return
        name, ok = QInputDialog.getText(self, "Field", "Field name (snake_case):")
        if not ok or not name.strip():
            return
        ftype, ok2 = QInputDialog.getItem(self, "Type", "Field type:", database_manager.FIELD_TYPES, 1, False)
        if not ok2:
            return
        self.ctx.studio.snapshot()
        t["fields"].append({"name": name.strip(), "type": ftype, "pk": False, "fk": "", "nullable": True})
        self.ctx.refresh_studio()

    def add_table(self):
        name, ok = QInputDialog.getText(self, "Table", "Table name:")
        if not ok or not name.strip():
            return
        self.ctx.studio.snapshot()
        self._db().setdefault("tables", []).append({
            "name": name.strip(),
            "fields": [{"name": "id", "type": "Integer", "pk": True, "fk": "", "nullable": False}],
            "rows": [],
        })
        self._db()["active_table"] = name.strip()
        self.ctx.refresh_studio()

    def add_relation(self):
        tables = [t["name"] for t in self._db().get("tables", [])]
        if len(tables) < 2:
            return
        t_cur = self._active_table()
        if not t_cur:
            return
        target, ok = QInputDialog.getItem(self, "1:N Relation", "Target table:", [x for x in tables if x != t_cur["name"]], 0, False)
        if not ok:
            return
        fk = f"{database_manager.singularize(target)}_id"
        self.ctx.studio.snapshot()
        t_cur["fields"].append({"name": fk, "type": "Integer", "pk": False, "fk": f"{target}.id", "nullable": False})
        self._db().setdefault("relations", []).append({"from_table": t_cur["name"], "to_table": target, "type": "N:1", "fk": fk})
        self.ctx.refresh_studio()

    def add_row(self):
        t = self._active_table()
        if not t:
            return
        val, ok = QInputDialog.getText(self, "Add Row", "Value for second column:")
        if not ok:
            return
        cols = [f["name"] for f in t.get("fields", [])]
        row = {c: "" for c in cols}
        row["id"] = len(t.get("rows", [])) + 1
        if len(cols) > 1:
            row[cols[1]] = val
        t.setdefault("rows", []).append(row)
        self.ctx.refresh_studio()

    def edit_row(self):
        t = self._active_table()
        r = self.data_table.currentRow()
        if not t or r < 0 or r >= len(t.get("rows", [])):
            return
        cols = [f["name"] for f in t.get("fields", [])]
        target_col = cols[1] if len(cols) > 1 else cols[0]
        val, ok = QInputDialog.getText(self, "Edit", f"{target_col}:", text=str(t["rows"][r].get(target_col, "")))
        if ok:
            t["rows"][r][target_col] = val
            self.ctx.refresh_studio()

    def delete_row(self):
        t = self._active_table()
        r = self.data_table.currentRow()
        if t and 0 <= r < len(t.get("rows", [])):
            t["rows"].pop(r)
            self.ctx.refresh_studio()

    def preview_codegen(self, target: str):
        self.code_out.setPlainText(database_manager.generate_db_bundle(self._db(), target))


# ------------------------------------------------------------------ API Manager
class ApiManagerPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("api_title"), c.t("api_sub"))

        # Top URL Bar
        top = Panel()
        th = QHBoxLayout()
        top.box.addLayout(th)
        self.method_cb = QComboBox()
        self.method_cb.addItems(["GET", "POST", "PUT", "DELETE", "PATCH"])
        self.url_ed = QLineEdit()
        self.url_ed.setLayoutDirection(Qt.LeftToRight)
        self.send_btn = QPushButton("▶ " + c.t("send"))
        self.send_btn.setObjectName("success")
        self.send_btn.clicked.connect(self.send_request)
        th.addWidget(self.method_cb)
        th.addWidget(self.url_ed, 1)
        th.addWidget(self.send_btn)
        self.root.addWidget(top)

        body = QHBoxLayout()
        self.root.addLayout(body, 1)

        # Left: Request config + Response viewer
        left = QVBoxLayout()
        req_tabs = QTabWidget()

        self.headers_tbl = QTableWidget(3, 3)
        self.headers_tbl.setHorizontalHeaderLabels(["تفعيل", "المفتاح", "القيمة"] if c.rtl else ["On", "Key", "Value"])
        self.headers_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        req_tabs.addTab(self.headers_tbl, "Headers")

        self.body_ed = QPlainTextEdit()
        self.body_ed.setObjectName("code")
        req_tabs.addTab(self.body_ed, "Body (JSON)")

        auth_w = QWidget()
        al = QVBoxLayout(auth_w)
        self.auth_type = QComboBox()
        self.auth_type.addItems(["Bearer", "API Key", "None"])
        self.auth_token = QLineEdit()
        self.auth_token.setLayoutDirection(Qt.LeftToRight)
        al.addWidget(QLabel("Auth Type:"))
        al.addWidget(self.auth_type)
        al.addWidget(QLabel("Token / Key:"))
        al.addWidget(self.auth_token)
        al.addStretch()
        req_tabs.addTab(auth_w, "Authorization")
        left.addWidget(req_tabs, 1)

        resp_panel = Panel()
        rh = QHBoxLayout()
        rh.addWidget(QLabel("<b>JSON Response</b>"))
        rh.addStretch()
        self.resp_meta = QLabel("OK 200 · 184 ms")
        self.resp_meta.setObjectName("badge_ok")
        rh.addWidget(self.resp_meta)
        resp_panel.box.addLayout(rh)
        self.resp_ed = QPlainTextEdit()
        self.resp_ed.setObjectName("code")
        self.resp_ed.setReadOnly(True)
        resp_panel.box.addWidget(self.resp_ed, 1)

        rbtns = QHBoxLayout()
        b_models = QPushButton("توليد Dart Models" if c.rtl else "Generate Dart Models")
        b_models.setObjectName("primary")
        b_models.clicked.connect(self.gen_models)
        b_srv = QPushButton("توليد API Service" if c.rtl else "Generate API Service")
        b_srv.clicked.connect(self.gen_service)
        rbtns.addStretch()
        rbtns.addWidget(b_srv)
        rbtns.addWidget(b_models)
        resp_panel.box.addLayout(rbtns)
        left.addWidget(resp_panel, 2)
        body.addLayout(left, 3)

        # Right: Saved Requests + Generation & Binding
        right = QVBoxLayout()
        saved_p = Panel()
        saved_p.box.addWidget(QLabel("<b>الطلبات المحفوظة</b>" if c.rtl else "<b>Saved Requests</b>"))
        self.saved_list = QListWidget()
        self.saved_list.currentRowChanged.connect(self.select_saved)
        saved_p.box.addWidget(self.saved_list, 1)
        sb = QHBoxLayout()
        add_r = QPushButton("＋ " + c.t("add"))
        save_r = QPushButton(c.t("save"))
        add_r.clicked.connect(self.add_request)
        save_r.clicked.connect(self.save_current_request)
        sb.addWidget(add_r)
        sb.addWidget(save_r)
        saved_p.box.addLayout(sb)
        right.addWidget(saved_p, 1)

        bind_p = Panel()
        bind_p.box.addWidget(QLabel("<b>التوليد والربط</b>" if c.rtl else "<b>Generation & Binding</b>"))
        cli_row = QHBoxLayout()
        self.dio_rad = QRadioButton("Dio")
        self.http_rad = QRadioButton("http")
        self.dio_rad.setChecked(True)
        cli_row.addWidget(self.dio_rad)
        cli_row.addWidget(self.http_rad)
        bind_p.box.addLayout(cli_row)
        self.bind_ed = QLineEdit()
        bind_p.box.addWidget(QLabel("ربط الطلب بـ:" if c.rtl else "Bind to widget:"))
        bind_p.box.addWidget(self.bind_ed)
        self.gen_code = QPlainTextEdit()
        self.gen_code.setObjectName("code")
        self.gen_code.setReadOnly(True)
        bind_p.box.addWidget(self.gen_code, 1)
        right.addWidget(bind_p, 1)
        body.addLayout(right, 2)

        self.refresh()

    def _apis(self) -> dict:
        return self.ctx.studio.data.setdefault("apis", {})

    def refresh(self):
        apis = self._apis()
        reqs = apis.get("requests", [])
        self.dio_rad.setChecked(apis.get("client", "Dio") == "Dio")
        self.http_rad.setChecked(apis.get("client", "Dio") == "http")
        self.saved_list.blockSignals(True)
        self.saved_list.clear()
        for r in reqs:
            self.saved_list.addItem(f"[{r.get('method', 'GET')}]  {r.get('name', r.get('url', ''))}")
        idx = int(apis.get("active_index", 0))
        if 0 <= idx < len(reqs):
            self.saved_list.setCurrentRow(idx)
        self.saved_list.blockSignals(False)
        self.select_saved(idx)

    def select_saved(self, idx: int):
        reqs = self._apis().get("requests", [])
        if not (0 <= idx < len(reqs)):
            return
        self._apis()["active_index"] = idx
        r = reqs[idx]
        self.method_cb.setCurrentText(r.get("method", "GET"))
        self.url_ed.setText(r.get("url", ""))
        self.body_ed.setPlainText(r.get("body", ""))
        self.auth_type.setCurrentText(r.get("auth_type", "Bearer"))
        self.auth_token.setText(r.get("auth_token", ""))
        self.bind_ed.setText(r.get("bound_widget", ""))
        self.resp_ed.setPlainText(r.get("last_response", "{}"))

        hdrs = r.get("headers", [])
        self.headers_tbl.setRowCount(max(3, len(hdrs)))
        for row_i in range(self.headers_tbl.rowCount()):
            h = hdrs[row_i] if row_i < len(hdrs) else {"enabled": False, "key": "", "value": ""}
            self.headers_tbl.setItem(row_i, 0, QTableWidgetItem("✔" if h.get("enabled") else ""))
            self.headers_tbl.setItem(row_i, 1, QTableWidgetItem(h.get("key", "")))
            self.headers_tbl.setItem(row_i, 2, QTableWidgetItem(h.get("value", "")))

    def _collect_current(self) -> dict:
        hdrs = []
        for r in range(self.headers_tbl.rowCount()):
            k = (self.headers_tbl.item(r, 1).text() if self.headers_tbl.item(r, 1) else "").strip()
            v = self.headers_tbl.item(r, 2).text() if self.headers_tbl.item(r, 2) else ""
            on = bool((self.headers_tbl.item(r, 0).text() if self.headers_tbl.item(r, 0) else "").strip())
            if k:
                hdrs.append({"enabled": on, "key": k, "value": v})
        return {
            "name": self.url_ed.text().split("/")[-1].split("?")[0] or "endpoint",
            "method": self.method_cb.currentText(),
            "url": self.url_ed.text().strip(),
            "headers": hdrs,
            "body": self.body_ed.toPlainText(),
            "auth_type": self.auth_type.currentText(),
            "auth_token": self.auth_token.text(),
            "bound_widget": self.bind_ed.text(),
            "last_response": self.resp_ed.toPlainText(),
        }

    def save_current_request(self):
        idx = self.saved_list.currentRow()
        reqs = self._apis().setdefault("requests", [])
        cur = self._collect_current()
        if 0 <= idx < len(reqs):
            cur["name"] = reqs[idx].get("name", cur["name"])
            reqs[idx] = cur
        else:
            reqs.append(cur)
        self._apis()["client"] = "Dio" if self.dio_rad.isChecked() else "http"
        self.ctx.refresh_studio()

    def add_request(self):
        name, ok = QInputDialog.getText(self, "New Request", "Endpoint name:")
        if not ok or not name.strip():
            return
        reqs = self._apis().setdefault("requests", [])
        reqs.append({
            "name": name.strip(), "method": "GET", "url": "https://jsonplaceholder.typicode.com/posts/1",
            "headers": [{"enabled": True, "key": "Accept", "value": "application/json"}],
            "body": "", "auth_type": "None", "auth_token": "", "bound_widget": "", "last_response": "{}",
        })
        self._apis()["active_index"] = len(reqs) - 1
        self.ctx.refresh_studio()

    def send_request(self):
        cfg = self._collect_current()
        self.send_btn.setEnabled(False)
        w = Worker(lambda emit: api_manager.execute_request(cfg))
        self.ctx.start(w, on_done=self._on_resp, on_fail=lambda e: self.send_btn.setEnabled(True))

    def _on_resp(self, resp):
        self.send_btn.setEnabled(True)
        self.resp_meta.setText(f"{'OK' if resp.ok else 'ERR'} {resp.status_code} · {resp.latency_ms} ms · {resp.size_bytes / 1024:.1f} KB")
        self.resp_meta.setObjectName("badge_ok" if resp.ok else "badge_err")
        self.resp_meta.style().unpolish(self.resp_meta)
        self.resp_meta.style().polish(self.resp_meta)
        self.resp_ed.setPlainText(resp.body)
        idx = self.saved_list.currentRow()
        reqs = self._apis().get("requests", [])
        if 0 <= idx < len(reqs):
            reqs[idx]["last_response"] = resp.body
            self.ctx.studio.save()

    def gen_models(self):
        code = api_manager.generate_dart_model_from_json("ApiItem", self.resp_ed.toPlainText())
        self.gen_code.setPlainText(code)

    def gen_service(self):
        client = "Dio" if self.dio_rad.isChecked() else "http"
        code = api_manager.generate_api_service_dart(self._apis().get("requests", []), client)
        self.gen_code.setPlainText(code)


# ------------------------------------------------------------------ Firebase Manager
class FirebasePage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("firebase_title"), c.t("firebase_sub"))

        cols = QHBoxLayout()
        self.root.addLayout(cols, 1)

        left = Panel()
        left.box.addWidget(QLabel("<b>Firebase Services</b>"))
        self.svc_cbs = {}
        for key, label, _pkg in firebase_supabase.FIREBASE_SERVICES:
            cb = QCheckBox(label)
            self.svc_cbs[key] = cb
            left.box.addWidget(cb)
        self.pkg_ed = QLineEdit()
        left.box.addWidget(QLabel("Android Package Name:"))
        left.box.addWidget(self.pkg_ed)

        br = QHBoxLayout()
        b_gen = QPushButton("إنشاء ملفات الربط" if c.rtl else "Generate Integration Files")
        b_gen.setObjectName("primary")
        b_gen.clicked.connect(self.generate_code)
        b_chk = QPushButton("فحص الإعدادات" if c.rtl else "Run Preflight Check")
        b_chk.clicked.connect(self.run_preflight)
        br.addWidget(b_gen)
        br.addWidget(b_chk)
        left.box.addLayout(br)
        left.box.addStretch()
        cols.addWidget(left, 2)

        right = QVBoxLayout()
        chk_panel = Panel()
        chk_panel.box.addWidget(QLabel("<b>فحص الإعدادات قبل التوليد</b>" if c.rtl else "<b>Pre-Generation Check</b>"))
        self.preflight_tbl = QTableWidget(0, 3)
        self.preflight_tbl.setHorizontalHeaderLabels(["File / Check", "Status", "Details"])
        self.preflight_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        chk_panel.box.addWidget(self.preflight_tbl)
        right.addWidget(chk_panel, 1)

        code_p = Panel()
        self.code_out = QPlainTextEdit()
        self.code_out.setObjectName("code")
        self.code_out.setReadOnly(True)
        code_p.box.addWidget(self.code_out)
        right.addWidget(code_p, 1)
        cols.addLayout(right, 3)

        self.refresh()

    def refresh(self):
        fb = self.ctx.studio.data.setdefault("firebase", {})
        svcs = fb.get("services", {})
        for k, cb in self.svc_cbs.items():
            cb.setChecked(bool(svcs.get(k, False)))
        self.pkg_ed.setText(fb.get("package_name", "com.smartcodesql.student_app"))
        self.run_preflight()
        self.generate_code(save_state=False)

    def _save_to_state(self):
        fb = self.ctx.studio.data.setdefault("firebase", {})
        fb["package_name"] = self.pkg_ed.text().strip()
        fb["services"] = {k: cb.isChecked() for k, cb in self.svc_cbs.items()}
        self.ctx.studio.save()

    def run_preflight(self):
        self._save_to_state()
        proj_path = self.ctx.studio.data.get("project_path", "")
        if not proj_path and self.ctx.projects:
            proj_path = self.ctx.projects[0].path
        items = firebase_supabase.check_firebase_config(proj_path, self.pkg_ed.text().strip())
        self.preflight_tbl.setRowCount(len(items))
        for r, it in enumerate(items):
            self.preflight_tbl.setItem(r, 0, QTableWidgetItem(it.name))
            self.preflight_tbl.setItem(r, 1, QTableWidgetItem("✔" if it.status == "ok" else "⚠" if it.status == "warning" else "✘"))
            self.preflight_tbl.setItem(r, 2, QTableWidgetItem(it.detail))

    def generate_code(self, save_state: bool = True):
        if save_state:
            self._save_to_state()
        self.code_out.setPlainText(firebase_supabase.generate_firebase_service_dart(self.ctx.studio.data["firebase"]))


# ------------------------------------------------------------------ Supabase Manager
class SupabasePage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("supabase_title"), c.t("supabase_sub"))

        cols = QHBoxLayout()
        self.root.addLayout(cols, 1)

        left = Panel()
        self.url_ed = QLineEdit()
        self.url_ed.setLayoutDirection(Qt.LeftToRight)
        self.key_ed = QLineEdit()
        self.key_ed.setLayoutDirection(Qt.LeftToRight)
        self.key_ed.setEchoMode(QLineEdit.Password)
        self.table_ed = QLineEdit()
        left.box.addWidget(QLabel("Project URL"))
        left.box.addWidget(self.url_ed)
        left.box.addWidget(QLabel("Publishable Key / Anon"))
        left.box.addWidget(self.key_ed)
        warn = QLabel("⛔ Service Role Key لا يُضمّن في تطبيق Flutter (محظور)" if c.rtl else "⛔ Service Role Key is strictly blocked from Flutter code")
        warn.setObjectName("badge_err")
        left.box.addWidget(warn)
        left.box.addWidget(QLabel("اسم الجدول" if c.rtl else "Table Name"))
        left.box.addWidget(self.table_ed)

        self.feat_cbs = {}
        for key, ar, en in firebase_supabase.SUPABASE_FEATURES:
            cb = QCheckBox(ar if c.rtl else en)
            self.feat_cbs[key] = cb
            left.box.addWidget(cb)

        br = QHBoxLayout()
        b_gen = QPushButton("اختبار وتوليد الكود" if c.rtl else "Test & Generate Code")
        b_gen.setObjectName("success")
        b_gen.clicked.connect(self.test_and_generate)
        b_save = QPushButton(c.t("save"))
        b_save.clicked.connect(self.save_cfg)
        br.addWidget(b_gen)
        br.addWidget(b_save)
        left.box.addLayout(br)
        cols.addWidget(left, 2)

        right = Panel()
        right.box.addWidget(QLabel("<b>lib/services/supabase_service.dart</b>"))
        self.code_out = QPlainTextEdit()
        self.code_out.setObjectName("code")
        self.code_out.setReadOnly(True)
        right.box.addWidget(self.code_out, 1)
        cols.addWidget(right, 3)

        self.refresh()

    def refresh(self):
        sp = self.ctx.studio.data.setdefault("supabase", {})
        self.url_ed.setText(sp.get("url", ""))
        self.key_ed.setText(sp.get("anon_key", ""))
        self.table_ed.setText(sp.get("table", "students"))
        feats = sp.get("features", {})
        for k, cb in self.feat_cbs.items():
            cb.setChecked(bool(feats.get(k, True)))
        try:
            self.code_out.setPlainText(firebase_supabase.generate_supabase_service_dart(sp))
        except ValueError:
            pass

    def _collect(self) -> dict | None:
        key = self.key_ed.text().strip()
        if firebase_supabase.is_service_role_key(key):
            QMessageBox.critical(
                self, "Security Violation",
                "Service Role / Secret Key detected! Only Publishable/Anon keys may be used in Flutter apps.",
            )
            return None
        sp = self.ctx.studio.data.setdefault("supabase", {})
        sp["url"] = self.url_ed.text().strip()
        sp["anon_key"] = key
        sp["table"] = self.table_ed.text().strip() or "students"
        sp["features"] = {k: cb.isChecked() for k, cb in self.feat_cbs.items()}
        return sp

    def save_cfg(self):
        sp = self._collect()
        if sp is not None:
            self.ctx.studio.save()
            QMessageBox.information(self, self.ctx.t("save"), self.ctx.t("saved"))

    def test_and_generate(self):
        sp = self._collect()
        if sp is None:
            return
        self.ctx.studio.save()
        self.code_out.setPlainText(firebase_supabase.generate_supabase_service_dart(sp))
        if sp["url"] and sp["anon_key"]:
            w = Worker(lambda emit: database_manager.test_connection("Supabase", sp["url"], sp["anon_key"], sp["table"]))
            self.ctx.start(w, on_done=lambda res: QMessageBox.information(
                self, "Supabase", f"{'✔ Connected' if res[0] else '✘ Failed'} ({res[1]}ms): {res[2]}"
            ))


# ------------------------------------------------------------------ GitHub Manager
class GitHubManagerPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("github_title"), c.t("github_sub"))

        cols = QHBoxLayout()
        self.root.addLayout(cols, 1)

        # Col 1: Releases + Remote App Content
        col1 = QVBoxLayout()
        rel_p = Panel()
        rel_p.box.addWidget(QLabel("<b>الإصدارات Releases</b>" if c.rtl else "<b>Releases</b>"))
        self.rel_tbl = QTableWidget(0, 3)
        self.rel_tbl.setHorizontalHeaderLabels(["الإصدار", "التاريخ", "الحالة"] if c.rtl else ["Tag", "Date", "Latest"])
        self.rel_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        rel_p.box.addWidget(self.rel_tbl, 1)
        rb = QHBoxLayout()
        b_new_rel = QPushButton("＋ إنشاء Release" if c.rtl else "＋ Create Release")
        b_new_rel.setObjectName("success")
        b_new_rel.clicked.connect(self.create_release)
        b_load_rel = QPushButton("↻ " + c.t("refresh"))
        b_load_rel.clicked.connect(self.load_releases)
        rb.addWidget(b_new_rel)
        rb.addWidget(b_load_rel)
        rel_p.box.addLayout(rb)
        col1.addWidget(rel_p, 2)

        cont_p = Panel()
        cont_p.box.addWidget(QLabel("<b>محتوى التطبيقات من GitHub</b>" if c.rtl else "<b>Remote JSON App Content</b>"))
        self.cb_startup = QCheckBox("قراءة JSON عند التشغيل" if c.rtl else "Read JSON on startup")
        self.cb_cache = QCheckBox("تخزين مؤقت Cache محلي" if c.rtl else "Local Cache")
        self.cb_24h = QCheckBox("تحقق دوري كل 24 ساعة" if c.rtl else "Check every 24h")
        for cb in (self.cb_startup, self.cb_cache, self.cb_24h):
            cont_p.box.addWidget(cb)
        col1.addWidget(cont_p, 1)
        cols.addLayout(col1, 2)

        # Col 2: Repo File Browser & JSON Preview
        col2 = Panel()
        col2.box.addWidget(QLabel("<b>استعراض الملفات</b>" if c.rtl else "<b>File Browser</b>"))
        self.tree_list = QListWidget()
        self.tree_list.itemDoubleClicked.connect(self.read_selected_file)
        col2.box.addWidget(self.tree_list, 1)
        fb = QHBoxLayout()
        b_read = QPushButton("قراءة JSON" if c.rtl else "Read File")
        b_read.clicked.connect(self.read_selected_file)
        fb.addWidget(b_read)
        col2.box.addLayout(fb)
        self.file_preview = QPlainTextEdit()
        self.file_preview.setObjectName("code")
        self.file_preview.setReadOnly(True)
        col2.box.addWidget(self.file_preview, 1)
        cols.addLayout(self._wrap_widget(col2), 2)

        # Col 3: Account (DPAPI) + Repository Controls
        col3 = QVBoxLayout()
        acc_p = Panel()
        acc_p.box.addWidget(QLabel("<b>الحساب (مشفر عبر DPAPI)</b>" if c.rtl else "<b>Account (DPAPI Encrypted)</b>"))
        self.auth_status = QLabel("غير متصل" if c.rtl else "Not connected")
        acc_p.box.addWidget(self.auth_status)
        self.tok_ed = QLineEdit()
        self.tok_ed.setEchoMode(QLineEdit.Password)
        self.tok_ed.setPlaceholderText("GitHub Personal Access Token (ghp_...)")
        acc_p.box.addWidget(self.tok_ed)
        ab = QHBoxLayout()
        b_conn = QPushButton("اتصال" if c.rtl else "Connect")
        b_conn.setObjectName("primary")
        b_conn.clicked.connect(self.connect_github)
        b_disc = QPushButton("قطع الاتصال" if c.rtl else "Disconnect")
        b_disc.clicked.connect(self.disconnect_github)
        ab.addWidget(b_conn)
        ab.addWidget(b_disc)
        acc_p.box.addLayout(ab)
        col3.addWidget(acc_p)

        repo_p = Panel()
        repo_p.box.addWidget(QLabel("<b>المستودع</b>" if c.rtl else "<b>Repository</b>"))
        self.repo_ed = QLineEdit()
        self.branch_ed = QLineEdit()
        repo_p.box.addWidget(QLabel("Repository (owner/repo)"))
        repo_p.box.addWidget(self.repo_ed)
        repo_p.box.addWidget(QLabel("Branch"))
        repo_p.box.addWidget(self.branch_ed)
        b_browse = QPushButton("↻ استعراض الملفات والإصدارات" if c.rtl else "↻ Browse Files & Releases")
        b_browse.setObjectName("primary")
        b_browse.clicked.connect(self.fetch_tree)
        repo_p.box.addWidget(b_browse)
        repo_p.box.addStretch()
        col3.addWidget(repo_p, 1)
        cols.addLayout(col3, 2)

        self.refresh()

    @staticmethod
    def _wrap_widget(w: QWidget) -> QVBoxLayout:
        lay = QVBoxLayout()
        lay.addWidget(w)
        return lay

    def refresh(self):
        s = self.ctx.settings
        tok, user = github_manager.load_auth()
        if tok and user:
            self.auth_status.setText(f"✔ متصل: @{user}" if self.ctx.rtl else f"✔ Connected: @{user}")
            self.auth_status.setObjectName("badge_ok")
        else:
            self.auth_status.setText("غير متصل" if self.ctx.rtl else "Disconnected")
            self.auth_status.setObjectName("badge_warn")
        self.auth_status.style().unpolish(self.auth_status)
        self.auth_status.style().polish(self.auth_status)

        repo_pair = s.github_repository()
        self.repo_ed.setText(f"{repo_pair[0]}/{repo_pair[1]}" if repo_pair else "IbrIx-ibra7im/Flutter-Code-Generator-Studio")
        self.branch_ed.setText(s.github_branch)
        self.cb_startup.setChecked(s.github_read_on_startup)
        self.cb_cache.setChecked(s.github_cache_enabled)
        self.cb_24h.setChecked(s.github_sync_24h)

    def connect_github(self):
        tok = self.tok_ed.text().strip()
        if not tok:
            return
        w = Worker(lambda emit: github_manager.verify_token(tok))
        self.ctx.start(w, on_done=lambda u: (self.tok_ed.clear(), self.refresh(), QMessageBox.information(self, "GitHub", f"Connected as @{u}")),
                       on_fail=lambda e: QMessageBox.warning(self, "GitHub", str(e)))

    def disconnect_github(self):
        github_manager.clear_auth()
        self.refresh()

    def fetch_tree(self):
        tok, _ = github_manager.load_auth()
        repo = self.repo_ed.text().strip()
        br = self.branch_ed.text().strip() or "main"
        w = Worker(lambda emit: github_manager.list_repo_tree(repo, br, tok))
        self.ctx.start(w, on_done=self._on_tree, on_fail=lambda e: QMessageBox.warning(self, "GitHub", str(e)))
        self.load_releases()

    def _on_tree(self, items):
        self.tree_list.clear()
        for it in items:
            if it["type"] == "blob":
                self.tree_list.addItem(it["path"])

    def read_selected_file(self):
        it = self.tree_list.currentItem()
        if not it:
            return
        tok, _ = github_manager.load_auth()
        repo = self.repo_ed.text().strip()
        br = self.branch_ed.text().strip() or "main"
        w = Worker(lambda emit: github_manager.read_repo_file(repo, it.text(), br, tok, self.cb_cache.isChecked()))
        self.ctx.start(w, on_done=lambda txt: self.file_preview.setPlainText(txt),
                       on_fail=lambda e: QMessageBox.warning(self, "GitHub", str(e)))

    def load_releases(self):
        tok, _ = github_manager.load_auth()
        repo = self.repo_ed.text().strip()
        w = Worker(lambda emit: github_manager.list_releases(repo, tok))
        self.ctx.start(w, on_done=self._on_rels)

    def _on_rels(self, rels):
        self.rel_tbl.setRowCount(len(rels))
        for r, rel in enumerate(rels):
            self.rel_tbl.setItem(r, 0, QTableWidgetItem(rel["tag"]))
            self.rel_tbl.setItem(r, 1, QTableWidgetItem(rel["date"]))
            self.rel_tbl.setItem(r, 2, QTableWidgetItem("الأحدث" if rel["latest"] == "yes" else ""))

    def create_release(self):
        tok, _ = github_manager.load_auth()
        if not tok:
            QMessageBox.warning(self, "GitHub", "Connect your GitHub token first.")
            return
        tag, ok = QInputDialog.getText(self, "Release", "Tag (e.g. v2.1.0):")
        if not ok or not tag.strip():
            return
        repo = self.repo_ed.text().strip()
        w = Worker(lambda emit: github_manager.create_release(repo, tag.strip(), tag.strip(), "Release via Studio", tok))
        self.ctx.start(w, on_done=lambda _: (self.load_releases(), QMessageBox.information(self, "GitHub", f"Created {tag}")),
                       on_fail=lambda e: QMessageBox.warning(self, "GitHub", str(e)))
