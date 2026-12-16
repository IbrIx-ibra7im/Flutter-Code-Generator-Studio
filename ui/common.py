import os
import traceback

from PySide6.QtCore import QByteArray, Qt, QThread, Signal
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QFrame, QLabel, QMessageBox, QVBoxLayout, QWidget

from core import paths
from core.errors import StudioError


def load_app_icon() -> QIcon:
    """Builds a crisp multi-resolution QIcon from assets/app_icon.png and assets/app_icon.ico."""
    icon = QIcon()
    png_path = paths.resource("assets", "app_icon.png")
    ico_path = paths.resource("assets", "app_icon.ico")
    if os.path.isfile(png_path):
        pm = QPixmap(png_path)
        if not pm.isNull():
            for sz in (16, 24, 32, 48, 64, 128, 256):
                icon.addPixmap(pm.scaled(sz, sz, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    if os.path.isfile(ico_path) and icon.isNull():
        icon.addFile(ico_path)
    return icon


_SVG_ICONS = {
    "android": '<svg viewBox="0 0 24 24" fill="none"><path d="M7.5 8.5h9a2 2 0 0 1 2 2v6.5a1.5 1.5 0 0 1-1.5 1.5H16v2.5a1 1 0 1 1-2 0V18.5h-4V21a1 1 0 1 1-2 0v-2.5H7a1.5 1.5 0 0 1-1.5-1.5V10.5a2 2 0 0 1 2-2Z" fill="{color}"/><path d="M8.4 4.2 9.8 6.5M15.6 4.2 14.2 6.5M8 7.5a4.5 4.5 0 0 1 8 0" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/><circle cx="10.2" cy="6.2" r="0.7" fill="#fff"/><circle cx="13.8" cy="6.2" r="0.7" fill="#fff"/></svg>',
    "apk": '<svg viewBox="0 0 24 24" fill="none"><rect x="4" y="3" width="16" height="18" rx="3" stroke="{color}" stroke-width="2"/><path d="M12 7v7m0 0-3-3m3 3 3-3M8 17h8" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "about": '<svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9.5" stroke="{color}" stroke-width="2"/><path d="M12 10.5v6" stroke="{color}" stroke-width="2.2" stroke-linecap="round"/><circle cx="12" cy="7.3" r="1.2" fill="{color}"/></svg>',
    "whatsapp": '<svg viewBox="0 0 32 32"><path fill="#25D366" d="M16 2C8.3 2 2 8.1 2 15.7c0 2.7.8 5.2 2.2 7.4L2.7 30l7.1-1.8c1.9 1 4 1.6 6.2 1.6 7.7 0 14-6.1 14-13.7C30 8.1 23.7 2 16 2z"/><path fill="#FFFFFF" d="M23.2 19.6c-.4-.2-2.2-1.1-2.5-1.2-.3-.1-.6-.2-.8.2-.2.4-.9 1.2-1.1 1.4-.2.2-.4.3-.8.1-.4-.2-1.5-.6-2.9-1.8-1.1-.9-1.8-2.1-2-2.5-.2-.4 0-.6.2-.8.2-.2.4-.4.5-.6.2-.2.2-.4.3-.6.1-.2 0-.5-.1-.7-.1-.2-.8-2-1.1-2.7-.3-.7-.6-.6-.8-.6h-.7c-.2 0-.6.1-.9.4-.3.3-1.2 1.2-1.2 2.9s1.2 3.4 1.4 3.6c.2.2 2.4 3.8 5.9 5.3.8.4 1.5.6 2 .8.8.3 1.6.2 2.2.1.7-.1 2.2-.9 2.5-1.8.3-.9.3-1.6.2-1.8-.1-.1-.3-.2-.7-.4z"/></svg>',
    "play": '<svg viewBox="0 0 24 24" fill="none"><path d="M7 5.5v13l11-6.5-11-6.5Z" fill="{color}"/></svg>',
    "folder": '<svg viewBox="0 0 24 24" fill="none"><path d="M3 6.5A2.5 2.5 0 0 1 5.5 4H10l2 2h6.5A2.5 2.5 0 0 1 21 8.5v9A2.5 2.5 0 0 1 18.5 20h-13A2.5 2.5 0 0 1 3 17.5v-11Z" stroke="{color}" stroke-width="2"/></svg>',
    "copy": '<svg viewBox="0 0 24 24" fill="none"><rect x="9" y="9" width="11" height="11" rx="2" stroke="{color}" stroke-width="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" stroke="{color}" stroke-width="2"/></svg>',
}


def svg_icon(name: str, color: str = "#ffffff", size: int = 24) -> QIcon:
    raw = _SVG_ICONS.get(name, _SVG_ICONS["about"]).replace("{color}", color)
    renderer = QSvgRenderer(QByteArray(raw.encode("utf-8")))
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    renderer.render(painter)
    painter.end()
    return QIcon(pm)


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
    QLineEdit, QComboBox, QPlainTextEdit, QTableWidget, QListWidget, QTreeWidget, QSpinBox {{
            background: {input_bg}; border: 1px solid {border};
            border-radius: 8px; padding: 6px; selection-background-color: #2563eb; }}
    QPlainTextEdit#code, QPlainTextEdit#console {{ background: #0f172a; color: #a7f3d0; border-radius: 10px;
            font-family: Consolas, 'Courier New', monospace; font-size: 12px; }}
    QTabWidget::pane {{ border: 1px solid {border}; border-radius: 10px; background: {panel}; padding: 8px; }}
    QTabBar::tab {{ background: {input_bg}; border: 1px solid {border}; padding: 7px 14px; border-radius: 8px; margin: 2px; }}
    QTabBar::tab:selected {{ background: #2563eb; color: white; border-color: #2563eb; font-weight: bold; }}
    QPushButton {{ background: {panel}; border: 1px solid {border}; border-radius: 8px; padding: 7px 14px; }}
    QPushButton:hover {{ border-color: #2563eb; }}
    QPushButton:pressed {{ padding-top: 8px; padding-bottom: 6px; }}
    QPushButton#home_card {{ text-align: left; padding: 16px 18px; border-radius: 14px; border: 1px solid {border};
            background: {panel}; font-size: 14px; font-weight: bold; }}
    QPushButton#home_card:hover {{ border-color: #2563eb; background: {'#172542' if dark else '#f8fafc'}; }}
    QPushButton#home_card:pressed {{ padding-top: 17px; padding-bottom: 15px; border-color: #10b981; }}
    QPushButton#whatsapp_btn {{ background: #25D366; color: white; border: none; font-weight: bold;
            padding: 10px 20px; border-radius: 10px; }}
    QPushButton#whatsapp_btn:hover {{ background: #1ebe5d; }}
    QPushButton#whatsapp_btn:pressed {{ background: #18a54f; padding-top: 11px; padding-bottom: 9px; }}
    QPushButton#primary {{ color: white; border: none; font-weight: bold; padding: 10px 18px;
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #2563eb, stop:1 #10b981); }}
    QPushButton#primary:disabled {{ background: {border}; color: {sub}; }}
    QPushButton#success {{ color: white; border: none; font-weight: bold; padding: 10px 18px;
            background: #10b981; }}
    QPushButton#danger {{ color: #dc2626; }}
    QLabel#badge_ok {{ background: #dcfce7; color: #15803d; border-radius: 8px; padding: 3px 8px; font-weight: bold; }}
    QLabel#badge_warn {{ background: #fef3c7; color: #b45309; border-radius: 8px; padding: 3px 8px; font-weight: bold; }}
    QLabel#badge_err {{ background: #fee2e2; color: #b91c1c; border-radius: 8px; padding: 3px 8px; font-weight: bold; }}
    QProgressBar {{ border: 1px solid {border}; border-radius: 8px; text-align: center; height: 18px; }}
    QProgressBar::chunk {{ border-radius: 7px; background: #2563eb; }}
    QHeaderView::section {{ background: {input_bg}; border: none; padding: 6px; color: {sub}; }}
    """
