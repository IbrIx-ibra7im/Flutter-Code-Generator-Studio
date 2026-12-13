import traceback

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QFrame, QLabel, QMessageBox, QVBoxLayout, QWidget

from core.errors import StudioError


class Worker(QThread):
    """Runs fn(emit) off the UI thread. emit(obj) -> `progress` signal (thread-safe)."""
    progress = Signal(object)
    done = Signal(object)
    failed = Signal(object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self._fn = fn

    def run(self):
        try:
            self.done.emit(self._fn(self.progress.emit))
        except StudioError as e:
            self.failed.emit(e)
        except Exception as e:  # unexpected bug: show it instead of dying silently
            self.failed.emit(StudioError(str(e), traceback.format_exc(), "E_UNEXPECTED"))


def show_error(parent, exc, title="Error"):
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Critical)
    box.setWindowTitle(title)
    box.setText(getattr(exc, "message", None) or str(exc))
    detail = getattr(exc, "detail", None)
    if detail:
        box.setDetailedText(detail[-4000:])
    box.exec()


class Panel(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("panel")
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(18, 16, 18, 16)


def page_header(layout, title, subtitle):
    t = QLabel(title)
    t.setObjectName("h1")
    s = QLabel(subtitle)
    s.setObjectName("sub")
    layout.addWidget(t)
    layout.addWidget(s)


def fmt_bytes(n):
    return f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{n / 1024:.0f} KB"


def fmt_seconds(s):
    return f"{s // 60:02d}:{s % 60:02d}"


def stylesheet(dark):
    bg, panel, text, sub, border, input_bg = (
        ("#0b1220", "#111a2e", "#e5e7eb", "#94a3b8", "#243049", "#0f172a") if dark else
        ("#eef2f9", "#ffffff", "#0f172a", "#64748b", "#d6deeb", "#ffffff"))
    return f"""
    QWidget {{ font-size: 13px; color: {text}; }}
    #content, QDialog {{ background: {bg}; }}
    #sidebar {{ background: #0f172a; }}
    #sidebar QLabel {{ color: white; }}
    #nav {{ background: transparent; color: #cbd5e1; border: none; padding: 10px 12px;
            border-radius: 10px; font-size: 13px; }}
    #nav:hover {{ background: #1e293b; }}
    #nav:checked {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #2563eb, stop:1 #10b981);
                    color: white; font-weight: bold; }}
    #panel {{ background: {panel}; border: 1px solid {border}; border-radius: 14px; }}
    #h1 {{ font-size: 22px; font-weight: bold; }}
    #sub {{ color: {sub}; margin-bottom: 10px; }}
    #big {{ font-size: 20px; font-weight: bold; }}
    #muted {{ color: {sub}; }}
    QLineEdit, QComboBox, QPlainTextEdit, QTableWidget {{ background: {input_bg}; border: 1px solid {border};
            border-radius: 8px; padding: 6px; selection-background-color: #2563eb; }}
    QPlainTextEdit#code, QPlainTextEdit#console {{ background: #0f172a; color: #a7f3d0; border-radius: 10px;
            font-family: Consolas, 'Courier New', monospace; font-size: 12px; }}
    QPushButton {{ background: {panel}; border: 1px solid {border}; border-radius: 8px; padding: 7px 14px; }}
    QPushButton:hover {{ border-color: #2563eb; }}
    QPushButton#primary {{ color: white; border: none; font-weight: bold; padding: 10px 18px;
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #2563eb, stop:1 #10b981); }}
    QPushButton#primary:disabled {{ background: {border}; color: {sub}; }}
    QPushButton#success {{ color: white; border: none; font-weight: bold; padding: 10px 18px;
            background: #10b981; }}
    QPushButton#danger {{ color: #dc2626; }}
    QProgressBar {{ border: 1px solid {border}; border-radius: 8px; text-align: center; height: 18px; }}
    QProgressBar::chunk {{ border-radius: 7px; background: #2563eb; }}
    QHeaderView::section {{ background: {input_bg}; border: none; padding: 6px; color: {sub}; }}
    """
