"""Licensing & Activation (Pages 18-20) and Copy Protection & Security (Pages 21-23)."""
from __future__ import annotations

import subprocess
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QTabWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from core import licensing, paths, security
from tools import build_protected
from .common import Panel, page_header
from .pages import Page


# ------------------------------------------------------------------ Licensing & Activation
class LicensingPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("licensing_title"), c.t("licensing_sub"))

        tabs = QTabWidget()
        self.root.addWidget(tabs, 1)

        # ---- Tab 1: Time-Based Licensing (Page 18) ----
        t1 = QWidget()
        t1_l = QHBoxLayout(t1)

        left1 = Panel()
        self.status_banner = QLabel()
        self.status_banner.setWordWrap(True)
        left1.box.addWidget(self.status_banner)
        self.key_input = QLineEdit()
        self.key_input.setLayoutDirection(Qt.LeftToRight)
        self.key_input.setPlaceholderText("FCGS2-...")
        left1.box.addWidget(QLabel("مفتاح التفعيل" if c.rtl else "Activation Key"))
        left1.box.addWidget(self.key_input)
        act_btn = QPushButton("تجديد / تفعيل" if c.rtl else "Activate / Renew")
        act_btn.setObjectName("success")
        act_btn.clicked.connect(self.activate_key)
        left1.box.addWidget(act_btn)
        left1.box.addWidget(QLabel(
            "منطق الفحص عند كل تشغيل:\n"
            "1. قراءة بيانات الترخيص المشفرة محلياً\n"
            "2. التحقق من التوقيع الرقمي RSA + تاريخ الانتهاء\n"
            "3. حماية من تغيير ساعة النظام (Clock Guard)\n"
            "4. عند الانتهاء: قفل الوحدات ما عدا شاشة التفعيل"
            if c.rtl else
            "Startup Verification Flow:\n"
            "1. Read DPAPI-encrypted local license\n"
            "2. Verify RSA signature + expiry date\n"
            "3. Guard against system clock rollback\n"
            "4. Lock modules if expired until renewed"
        ))
        left1.box.addStretch()
        t1_l.addWidget(left1, 2)

        right1 = QVBoxLayout()
        plans_p = Panel()
        plans_p.box.addWidget(QLabel("<b>خطط الترخيص</b>" if c.rtl else "<b>License Plans</b>"))
        self.plans_tbl = QTableWidget(4, 3)
        self.plans_tbl.setHorizontalHeaderLabels(["الخطة", "المدة", "الحالة"] if c.rtl else ["Plan", "Duration", "Status"])
        self.plans_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        plans_p.box.addWidget(self.plans_tbl)
        right1.addWidget(plans_p, 1)

        info_p = Panel()
        info_p.box.addWidget(QLabel("<b>حالة الترخيص الحالية</b>" if c.rtl else "<b>Current License Status</b>"))
        self.lic_details = QLabel()
        self.lic_details.setWordWrap(True)
        info_p.box.addWidget(self.lic_details)
        right1.addWidget(info_p, 1)
        t1_l.addLayout(right1, 3)
        tabs.addTab(t1, "التفعيل حسب الفترة" if c.rtl else "Time-Based Licensing")

        # ---- Tab 2: Hardware-Locked HWID (Page 19) ----
        t2 = QWidget()
        t2_l = QHBoxLayout(t2)
        hw_p = Panel()
        hw_p.box.addWidget(QLabel("<b>بصمة الجهاز Hardware Fingerprint</b>" if c.rtl else "<b>Hardware Fingerprint</b>"))
        self.disk_ed = QLineEdit(); self.disk_ed.setReadOnly(True)
        self.mb_ed = QLineEdit(); self.mb_ed.setReadOnly(True)
        self.mac_ed = QLineEdit(); self.mac_ed.setReadOnly(True)
        self.hwid_ed = QLineEdit(); self.hwid_ed.setReadOnly(True)
        self.multi_cb = QCheckBox("الاعتماد على أكثر من معرّف معاً (أكثر أماناً)" if c.rtl else "Use multi-identifier fingerprint (recommended)")
        self.multi_cb.setChecked(c.settings.hwid_multi_id)
        self.multi_cb.toggled.connect(self.on_multi_toggled)

        for lbl, w in (
            ("Disk Serial", self.disk_ed),
            ("Motherboard UUID", self.mb_ed),
            ("MAC Address", self.mac_ed),
            ("HWID (SHA-256)", self.hwid_ed),
        ):
            hw_p.box.addWidget(QLabel(lbl))
            hw_p.box.addWidget(w)
        hw_p.box.addWidget(self.multi_cb)
        copy_hw = QPushButton("نسخ معرف الجهاز (HWID)" if c.rtl else "Copy HWID")
        copy_hw.setObjectName("primary")
        copy_hw.clicked.connect(lambda: QApplication.clipboard().setText(self.hwid_ed.text()))
        hw_p.box.addWidget(copy_hw)
        hw_p.box.addStretch()
        t2_l.addWidget(hw_p, 3)

        flow_p = Panel()
        flow_p.box.addWidget(QLabel("<b>منطق التحقق من الربط</b>" if c.rtl else "<b>Hardware Binding Flow</b>"))
        flow_p.box.addWidget(QLabel(
            "1) حساب HWID الحالي محلياً (SHA-256)\n"
            "2) فك تشفير والتحقق من توقيع RSA للمفتاح\n"
            "3) هل HWID المخزن داخل المفتاح == الجهاز الحالي؟\n"
            "   ✔ نعم ← تفعيل البرنامج\n"
            "   ✘ لا ← رفض + رسالة «المفتاح مرتبط بجهاز آخر»"
            if c.rtl else
            "1) Compute local HWID (SHA-256)\n"
            "2) Verify RSA signature of license key\n"
            "3) Compare embedded HWID == current device\n"
            "   ✔ Match -> Activate\n"
            "   ✘ Mismatch -> Reject ('Key bound to another device')"
        ))
        flow_p.box.addStretch()
        t2_l.addWidget(flow_p, 2)
        tabs.addTab(t2, "الربط بالهاردسك (HWID)" if c.rtl else "Hardware-Locked (HWID)")

        # ---- Tab 3: Admin License Generator Tool (Page 20) ----
        t3 = QWidget()
        t3_l = QHBoxLayout(t3)
        gen_p = Panel()
        gen_p.box.addWidget(QLabel("<b>أداة توليد التراخيص (RSA-2048)</b>" if c.rtl else "<b>License Generator Tool (RSA-2048)</b>"))
        self.adm_client = QLineEdit("Ahmed Ali — مدرسة النور")
        self.adm_hwid = QLineEdit()
        self.adm_plan = QComboBox()
        self.adm_plan.addItems(list(licensing.PLANS.keys()))
        self.adm_plan.setCurrentText("Yearly")
        self.adm_exp = QLineEdit()
        self.adm_exp.setPlaceholderText("YYYY-MM-DD (optional)")
        self.adm_out = QPlainTextEdit()
        self.adm_out.setObjectName("code")
        self.adm_out.setMaximumHeight(90)
        self.adm_out.setReadOnly(True)

        for lbl, w in (
            ("اسم العميل" if c.rtl else "Client Name", self.adm_client),
            ("معرف جهاز العميل (HWID)" if c.rtl else "Client HWID", self.adm_hwid),
            ("نوع الخطة" if c.rtl else "Plan", self.adm_plan),
            ("تاريخ الانتهاء (اختياري)" if c.rtl else "Expiry Date (optional)", self.adm_exp),
        ):
            gen_p.box.addWidget(QLabel(lbl))
            gen_p.box.addWidget(w)

        gbtns = QHBoxLayout()
        b_gen = QPushButton("🔑 توليد مفتاح التفعيل" if c.rtl else "🔑 Generate License Key")
        b_gen.setObjectName("primary")
        b_gen.clicked.connect(self.generate_admin_key)
        b_copy = QPushButton(c.t("copy"))
        b_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.adm_out.toPlainText()))
        b_ext = QPushButton("فتح الأداة المستقلة" if c.rtl else "Launch Standalone Tool")
        b_ext.clicked.connect(self.launch_standalone_tool)
        gbtns.addWidget(b_gen)
        gbtns.addWidget(b_copy)
        gbtns.addWidget(b_ext)
        gen_p.box.addLayout(gbtns)
        gen_p.box.addWidget(QLabel("المفتاح الناتج:" if c.rtl else "Generated Key:"))
        gen_p.box.addWidget(self.adm_out)
        t3_l.addWidget(gen_p, 3)

        info3 = Panel()
        info3.box.addWidget(QLabel("<b>آلية الربط الرقمي</b>" if c.rtl else "<b>Digital Signing Architecture</b>"))
        info3.box.addWidget(QLabel(
            "• الربط يتم عبر مفتاح تشفير غير متماثل RSA-2048\n"
            "• المفتاح الخاص Private Key يبقى محمياً لديك فقط\n"
            "• المفتاح العام Public Key يُضمّن داخل تطبيق العميل\n"
            "• التحقق يتم محلياً دون الحاجة لاتصال إنترنت"
            if c.rtl else
            "• Uses asymmetric RSA-2048 signatures\n"
            "• Private Key stays strictly in your Admin Tool\n"
            "• Public Key verifies licenses offline inside client app\n"
            "• Bound to client HWID + Plan + Expiration date"
        ))
        info3.box.addStretch()
        t3_l.addWidget(info3, 2)
        tabs.addTab(t3, "مولّد السيريال والربط" if c.rtl else "License Generator Tool")

        self.refresh()

    def refresh(self):
        st = self.ctx.license
        hw = licensing.get_hardware_details(multi=self.multi_cb.isChecked())
        self.disk_ed.setText(hw["disk_serial"])
        self.mb_ed.setText(hw["motherboard_uuid"])
        self.mac_ed.setText(hw["mac"])
        self.hwid_ed.setText(hw["hwid"])
        if not self.adm_hwid.text():
            self.adm_hwid.setText(hw["hwid"])

        if st.valid:
            rem = "∞" if st.days_remaining is None else f"{st.days_remaining}"
            self.status_banner.setText(f"✔ الترخيص ساري ({st.plan}) · المتبقي: {rem} يوم" if self.ctx.rtl else f"✔ Active ({st.plan}) · Remaining: {rem} days")
            self.status_banner.setObjectName("badge_ok")
        else:
            self.status_banner.setText(f"✘ غير صالح / منتهي ({st.reason})" if self.ctx.rtl else f"✘ Invalid / Expired ({st.reason})")
            self.status_banner.setObjectName("badge_err")
        self.status_banner.style().unpolish(self.status_banner)
        self.status_banner.style().polish(self.status_banner)

        for r, (pname, days) in enumerate(licensing.PLANS.items()):
            dur = "بلا انتهاء" if days == 0 else f"{days} يوم"
            active = "نشط حالياً" if st.plan == pname and st.valid else "—"
            self.plans_tbl.setItem(r, 0, QTableWidgetItem(pname))
            self.plans_tbl.setItem(r, 1, QTableWidgetItem(dur))
            self.plans_tbl.setItem(r, 2, QTableWidgetItem(active))

        self.lic_details.setText(
            f"<b>Client:</b> {st.client}<br>"
            f"<b>Plan:</b> {st.plan}<br>"
            f"<b>Issued:</b> {st.issued_at}<br>"
            f"<b>Expires:</b> {st.expires_at}<br>"
            f"<b>HWID:</b> {st.hwid}"
        )

    def on_multi_toggled(self, on: bool):
        self.ctx.settings.hwid_multi_id = on
        self.ctx.settings.save()
        self.refresh()

    def activate_key(self):
        key = self.key_input.text().strip()
        if not key:
            return
        st = licensing.activate_and_save(key, multi_hwid=self.multi_cb.isChecked())
        self.ctx.license = st
        self.refresh()
        if st.valid:
            if self.ctx.window:
                self.ctx.window.apply_license_enforcement()
            QMessageBox.information(self, "Activation", "✔ License activated successfully!")
        else:
            msg = "المفتاح مرتبط بجهاز آخر" if st.reason == "hwid_mismatch" else f"Activation failed: {st.reason}"
            QMessageBox.critical(self, "Activation", msg)

    def generate_admin_key(self):
        key = licensing.issue_license_key(
            self.adm_client.text(),
            self.adm_hwid.text(),
            self.adm_plan.currentText(),
            self.adm_exp.text().strip(),
        )
        self.adm_out.setPlainText(key)

    def launch_standalone_tool(self):
        script = paths.resource("tools", "license_generator.py")
        subprocess.Popen([sys.executable, script])


# ------------------------------------------------------------------ Copy Protection & Security
class ProtectionPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        c = ctx
        page_header(self.root, c.t("protection_title"), c.t("protection_sub"))

        tabs = QTabWidget()
        self.root.addWidget(tabs, 1)

        # ---- Tab 1: Anti Screen Capture (Page 21) ----
        t1 = QWidget()
        t1_l = QHBoxLayout(t1)

        cap_p = Panel()
        cap_p.box.addWidget(QLabel("<b>إعدادات الحماية من التصوير</b>" if c.rtl else "<b>Anti Screen Capture Settings</b>"))
        self.cb_hide_win = QCheckBox("إخفاء النافذة من لقطات الشاشة (Windows SetWindowDisplayAffinity)" if c.rtl else "Hide window from screenshots (WDA_EXCLUDEFROMCAPTURE)")
        self.cb_hide_stream = QCheckBox("إخفاء النافذة من برامج البث" if c.rtl else "Hide window from screen sharing")
        self.cb_detect_cap = QCheckBox("كشف برامج تسجيل الشاشة أثناء التشغيل" if c.rtl else "Detect screen recording tools at runtime")
        self.cb_close_cap = QCheckBox("إغلاق البرنامج تلقائياً عند اكتشاف أداة تسجيل" if c.rtl else "Auto-close when capture tool detected")
        self.cb_blur_cap = QCheckBox("تعتيم المحتوى الحساس بدلاً من الإغلاق" if c.rtl else "Blur sensitive content instead of closing")
        for cb in (self.cb_hide_win, self.cb_hide_stream, self.cb_detect_cap, self.cb_close_cap, self.cb_blur_cap):
            cap_p.box.addWidget(cb)

        save_cap = QPushButton("حفظ وتطبيق الحماية الآن" if c.rtl else "Save & Apply Protection Now")
        save_cap.setObjectName("primary")
        save_cap.clicked.connect(self.save_and_apply)
        cap_p.box.addWidget(save_cap)

        cap_p.box.addWidget(QLabel("<b>قائمة البرامج التي يتم كشفها</b>" if c.rtl else "<b>Monitored Capture Blacklist</b>"))
        cap_tbl = QTableWidget(len(security.CAPTURE_BLACKLIST), 3)
        cap_tbl.setHorizontalHeaderLabels(["البرنامج", "النوع", "الإجراء"] if c.rtl else ["Program", "Type", "Action"])
        cap_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for r, (name, ar_t, en_t, _) in enumerate(security.CAPTURE_BLACKLIST):
            cap_tbl.setItem(r, 0, QTableWidgetItem(name))
            cap_tbl.setItem(r, 1, QTableWidgetItem(ar_t if c.rtl else en_t))
            cap_tbl.setItem(r, 2, QTableWidgetItem("تعتيم / استثناء" if c.rtl else "Blur / Exclude"))
        cap_p.box.addWidget(cap_tbl)
        t1_l.addWidget(cap_p, 3)

        lim_p = Panel()
        lim_p.box.addWidget(QLabel("<b>الآلية التقنية وحدود الحماية</b>" if c.rtl else "<b>Technical Notes & Limits</b>"))
        lim_p.box.addWidget(QLabel(
            "• تعمل رسمياً على Windows 10 (إصدار 2004) فأحدث\n"
            "• لا تمنع التصوير بكاميرا هاتف خارجية (غير ممكن تقنياً)\n"
            "• يتم استخدام Win32 SetWindowDisplayAffinity + فحص العمليات"
            if c.rtl else
            "• Officially supported on Windows 10 (2004+) and Windows 11\n"
            "• Cannot block external phone camera photography\n"
            "• Uses Win32 SetWindowDisplayAffinity + process scan"
        ))
        lim_p.box.addStretch()
        t1_l.addWidget(lim_p, 2)
        tabs.addTab(t1, "منع تصوير الشاشة" if c.rtl else "Anti Screen Capture")

        # ---- Tab 2: Anti Reverse Engineering (Page 22) ----
        t2 = QWidget()
        t2_l = QHBoxLayout(t2)
        re_p = Panel()
        re_p.box.addWidget(QLabel("<b>مقارنة طرق البناء النهائي</b>" if c.rtl else "<b>Protected Build Methods</b>"))
        bm_tbl = QTableWidget(len(build_protected.BUILD_METHODS), 3)
        bm_tbl.setHorizontalHeaderLabels(["الطريقة", "القوة", "الأمر / الوصف"] if c.rtl else ["Method", "Strength", "Command / Description"])
        bm_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for r, (m, s_lbl, desc, cmd) in enumerate(build_protected.BUILD_METHODS):
            bm_tbl.setItem(r, 0, QTableWidgetItem(m))
            bm_tbl.setItem(r, 1, QTableWidgetItem(s_lbl))
            bm_tbl.setItem(r, 2, QTableWidgetItem(f"{desc} | {cmd}"))
        re_p.box.addWidget(bm_tbl)

        re_p.box.addWidget(QLabel("<b>الوحدات ذات الأولوية القصوى للتصريف</b>" if c.rtl else "<b>Priority Modules to Compile</b>"))
        for num, mod, desc in build_protected.PRIORITY_MODULES:
            re_p.box.addWidget(QLabel(f"<b>{num}. {mod}</b> — {desc}"))
        tools = build_protected.available_build_tools()
        re_p.box.addWidget(QLabel("Installed tools: " + ", ".join(k for k, v in tools.items() if v)))
        t2_l.addWidget(re_p)
        tabs.addTab(t2, "منع الهندسة العكسية" if c.rtl else "Anti Reverse Engineering")

        # ---- Tab 3: Anti-Debug & Anti-Tamper (Page 23) ----
        t3 = QWidget()
        t3_l = QHBoxLayout(t3)
        dbg_p = Panel()
        dbg_p.box.addWidget(QLabel("<b>فحوصات الحماية أثناء التشغيل</b>" if c.rtl else "<b>Runtime Anti-Debug & Anti-Tamper</b>"))
        self.cb_dbg_attach = QCheckBox("كشف اتصال مصحح أخطاء (IsDebuggerPresent)" if c.rtl else "Detect Debugger Attach (IsDebuggerPresent)")
        self.cb_dbg_tools = QCheckBox("كشف أدوات التحليل (x64dbg, IDA, Ghidra, Cheat Engine)" if c.rtl else "Detect Analysis Tools (x64dbg, IDA, Ghidra, Cheat Engine)")
        self.cb_tamper = QCheckBox("فحص سلامة الملف التنفيذي (SHA-256 Hash Check)" if c.rtl else "Executable Integrity Hash Check")
        self.cb_periodic = QCheckBox("فحص دوري أثناء التشغيل (كل 30 ثانية)" if c.rtl else "Periodic Runtime Scan (every 30s)")
        self.cb_silent = QCheckBox("عدم إظهار رسالة خطأ واضحة عند الاكتشاف" if c.rtl else "Suppress detailed error on detection")
        for cb in (self.cb_dbg_attach, self.cb_dbg_tools, self.cb_tamper, self.cb_periodic, self.cb_silent):
            dbg_p.box.addWidget(cb)

        dbg_p.box.addWidget(QLabel("<b>رد الفعل عند الاكتشاف:</b>" if c.rtl else "<b>Reaction Policy:</b>"))
        self.react_cb = QComboBox()
        self.react_cb.addItem("تعطيل وحدة توليد الأكواد فقط" if c.rtl else "Disable Code Generator only", "disable_codegen")
        self.react_cb.addItem("إغلاق فوري بصمت" if c.rtl else "Silent immediate exit", "close")
        self.react_cb.addItem("طلب إعادة تفعيل الترخيص" if c.rtl else "Require re-activation", "relicense")
        dbg_p.box.addWidget(self.react_cb)

        br = QHBoxLayout()
        b_save = QPushButton(c.t("save"))
        b_save.setObjectName("primary")
        b_save.clicked.connect(self.save_and_apply)
        b_scan = QPushButton("تشغيل فحص الأمان الآن" if c.rtl else "Run Security Scan Now")
        b_scan.clicked.connect(self.run_scan_now)
        br.addWidget(b_save)
        br.addWidget(b_scan)
        dbg_p.box.addLayout(br)
        t3_l.addWidget(dbg_p, 3)

        note_p = Panel()
        note_p.box.addWidget(QLabel("<b>تنبيه ضروري</b>" if c.rtl else "<b>Important Notice</b>"))
        note_p.box.addWidget(QLabel(
            "لا توجد حماية غير قابلة للكسر بنسبة 100%. هذه الطبقات ترفع الجهد والتكلفة.\n"
            "الإفراط في فحوصات مكافحة التصحيح قد يسبب إنذاراً كاذباً (False Positive) في مضاد الفيروسات.\n"
            "يُنصح بالحصول على شهادة توقيع رقمي (Code Signing Certificate)."
            if c.rtl else
            "No client-side protection is 100% unbreakable; these layers raise reverse-engineering cost.\n"
            "Overly aggressive anti-debug checks can trigger Antivirus false positives.\n"
            "Code Signing Certificates are strongly recommended for distribution."
        ))
        self.scan_result = QLabel()
        self.scan_result.setWordWrap(True)
        note_p.box.addWidget(self.scan_result)
        note_p.box.addStretch()
        t3_l.addWidget(note_p, 2)
        tabs.addTab(t3, "كشف التحليل والتلاعب" if c.rtl else "Anti-Debug & Anti-Tamper")

        self.refresh()

    def refresh(self):
        s = self.ctx.settings
        self.cb_hide_win.setChecked(s.anti_capture_hide_window)
        self.cb_hide_stream.setChecked(s.anti_capture_hide_stream)
        self.cb_detect_cap.setChecked(s.anti_capture_detect_apps)
        self.cb_close_cap.setChecked(s.anti_capture_close_on_detect)
        self.cb_blur_cap.setChecked(s.anti_capture_blur_sensitive)
        self.cb_dbg_attach.setChecked(s.anti_debug_attach)
        self.cb_dbg_tools.setChecked(s.anti_debug_tools)
        self.cb_tamper.setChecked(s.anti_tamper_hash)
        self.cb_periodic.setChecked(s.anti_debug_periodic)
        self.cb_silent.setChecked(s.anti_debug_silent_msg)
        idx = self.react_cb.findData(s.anti_debug_reaction)
        if idx >= 0:
            self.react_cb.setCurrentIndex(idx)

    def save_and_apply(self):
        s = self.ctx.settings
        s.anti_capture_hide_window = self.cb_hide_win.isChecked()
        s.anti_capture_hide_stream = self.cb_hide_stream.isChecked()
        s.anti_capture_detect_apps = self.cb_detect_cap.isChecked()
        s.anti_capture_close_on_detect = self.cb_close_cap.isChecked()
        s.anti_capture_blur_sensitive = self.cb_blur_cap.isChecked()
        s.anti_debug_attach = self.cb_dbg_attach.isChecked()
        s.anti_debug_tools = self.cb_dbg_tools.isChecked()
        s.anti_tamper_hash = self.cb_tamper.isChecked()
        s.anti_debug_periodic = self.cb_periodic.isChecked()
        s.anti_debug_silent_msg = self.cb_silent.isChecked()
        s.anti_debug_reaction = self.react_cb.currentData()
        s.save()
        if self.ctx.window:
            self.ctx.window.apply_security_policies()
        QMessageBox.information(self, self.ctx.t("save"), self.ctx.t("saved"))

    def run_scan_now(self):
        rep = security.run_security_checks(self.ctx.settings)
        msg = (
            f"Capture Tools: {', '.join(rep.capture_tools_detected) or 'None'}\n"
            f"Debugger Attached: {rep.debugger_attached}\n"
            f"Analysis Tools: {', '.join(rep.analysis_tools_detected) or 'None'}\n"
            f"Integrity Tampered: {rep.tampered}"
        )
        self.scan_result.setText(msg)
