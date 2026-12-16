"""Protected Build Pipeline Helper (PyInstaller / Cython / Nuitka command generator)."""
from __future__ import annotations

import shutil
import sys

BUILD_METHODS = [
    ("PyInstaller (عادي)", "Weak / ضعيف", "يحزم ملفات .pyc، يمكن استخراجها وفك تجميعها بسهولة", "pyinstaller --noconfirm --onedir --windowed main.py"),
    ("PyArmor Obfuscation", "Medium / متوسط", "تشويش أسماء المتغيرات والسلاسل النصية", "pyarmor gen --recursive main.py core ui"),
    ("Cython (.pyd/.so)", "Strong / قوي", "ملفات ثنائية حقيقية للوحدات الحساسة (licensing, security, code_generator)", "python setup_cython.py build_ext --inplace"),
    ("Nuitka (Whole Program)", "Strongest / الأقوى", "تصريف كامل البرنامج إلى C ثم Native Binary", "python -m nuitka --standalone --enable-plugin=pyside6 --windows-disable-console main.py"),
]

PRIORITY_MODULES = [
    ("1", "core/licensing.py -> licensing.pyd", "وحدة التحقق من الترخيص وتوقيع RSA"),
    ("2", "core/security.py -> security.pyd", "وحدة حساب بصمة الجهاز (HWID) وكشف التصحيح"),
    ("3", "core/keys (Public Key)", "مفاتيح التشفير وقيم التحقق الثابتة"),
    ("4", "core/code_generator.py -> code_generator.pyd", "محرك توليد الأكواد ومولد المشاريع (الميزة التجارية الأساسية)"),
]


def available_build_tools() -> dict[str, bool]:
    return {
        "pyinstaller": shutil.which("pyinstaller") is not None,
        "pyarmor": shutil.which("pyarmor") is not None,
        "cython": shutil.which("cython") is not None,
        "nuitka": shutil.which("nuitka") is not None,
        "python": bool(sys.executable),
    }
