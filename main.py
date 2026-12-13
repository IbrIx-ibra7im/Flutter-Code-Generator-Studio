import sys

from PySide6.QtWidgets import QApplication

from ui.context import Ctx
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    ctx = Ctx()
    win = MainWindow(ctx)
    win.show()
    win.startup()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
