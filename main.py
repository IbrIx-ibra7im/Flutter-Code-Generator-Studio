import ctypes
import sys

from PySide6.QtWidgets import QApplication

from ui.common import load_app_icon
from ui.context import Ctx
from ui.main_window import MainWindow


def main():
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SmartCodeSQL.FlutterCodeGeneratorStudio.2.0")
        except Exception:
            pass
    app = QApplication(sys.argv)
    icon = load_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)
    ctx = Ctx()
    win = MainWindow(ctx)
    win.show()
    win.startup()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
