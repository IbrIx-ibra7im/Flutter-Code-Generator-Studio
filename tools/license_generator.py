"""Standalone Admin License Generator Tool (CLI + PySide6 window).

Generates RSA-2048 signed activation keys bound to a client's HWID and plan.
Usage (CLI):
  python tools/license_generator.py "Ahmed Ali" "8E42-F931-AB07-4C6D" Yearly
Usage (GUI):
  python tools/license_generator.py
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core import licensing  # noqa: E402


def run_cli(argv: list[str]) -> None:
    client = argv[1]
    hwid = argv[2]
    plan = argv[3] if len(argv) > 3 else "Yearly"
    exp = argv[4] if len(argv) > 4 else ""
    key = licensing.issue_license_key(client, hwid, plan, exp)
    print(key)


def run_gui() -> None:
    from PySide6.QtWidgets import (
        QApplication, QComboBox, QFormLayout, QLabel, QLineEdit,
        QMainWindow, QPushButton, QVBoxLayout, QWidget,
    )

    app = QApplication(sys.argv)
    win = QMainWindow()
    win.setWindowTitle("License Generator Tool — Admin RSA-2048")
    win.resize(480, 320)
    central = QWidget()
    lay = QVBoxLayout(central)
    form = QFormLayout()
    client = QLineEdit("Ahmed Ali")
    hwid = QLineEdit(licensing.get_hardware_details()["hwid"])
    plan = QComboBox()
    plan.addItems(list(licensing.PLANS.keys()))
    plan.setCurrentText("Yearly")
    exp = QLineEdit()
    exp.setPlaceholderText("YYYY-MM-DD (optional)")
    out = QLineEdit()
    out.setReadOnly(True)
    form.addRow("Client Name:", client)
    form.addRow("Client HWID:", hwid)
    form.addRow("Plan:", plan)
    form.addRow("Expiry Date:", exp)
    form.addRow("Generated Key:", out)
    lay.addLayout(form)

    btn = QPushButton("🔑 Generate License Key")

    def on_gen() -> None:
        out.setText(licensing.issue_license_key(client.text(), hwid.text(), plan.currentText(), exp.text().strip()))

    btn.clicked.connect(on_gen)
    lay.addWidget(btn)
    lay.addWidget(QLabel("Private key stays local in %APPDATA%/FlutterCodeGeneratorStudio/keys/"))
    win.setCentralWidget(central)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        run_cli(sys.argv)
    else:
        run_gui()
