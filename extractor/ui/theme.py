"""The app's look: black header, white pages, fight-corner red for the main thing to press."""

from PySide6.QtGui import QFont, QFontDatabase

from ..paths import resource

INK, RED, BLUE, LINE, SOFT, PAPER = "#101114", "#c4122f", "#0a4bbd", "#c9ccd2", "#5c6068", "#ffffff"
FAMILY = "Inter"


def sheet() -> str:
    tick = str(resource("check.svg")).replace("\\", "/")
    down = str(resource("down.svg")).replace("\\", "/")
    return f"""
* {{ font-family: "{FAMILY}", "Segoe UI"; font-size: 14px; color: {INK}; }}
QMainWindow, #page {{ background: {PAPER}; }}
QLabel {{ background: transparent; }}
#header {{ background: {INK}; }}
#header QLabel {{ color: #ffffff; }}
#appName {{ font-size: 20px; font-weight: 700; }}
#version {{ color: #d5d7db; font-size: 13px; }}
QPushButton#tab {{ background: transparent; color: #ffffff; border: 0; border-radius: 0; padding: 0 20px; min-height: 54px; font-size: 15px; font-weight: 600; }}
QPushButton#tab:hover {{ background: #2c2f36; }}
QPushButton#tab:checked {{ background: {RED}; }}
QPushButton#light {{ background: #ffffff; color: {INK}; border: 0; }}
QPushButton#light:hover {{ background: #e6e8ec; }}
#title {{ font-size: 16px; font-weight: 700; }}
#rowTitle {{ font-weight: 600; }}
#hint {{ color: {SOFT}; font-size: 13px; }}
#side {{ background: #f4f4f2; border-left: 1px solid {LINE}; }}
QPushButton {{ background: #ffffff; border: 2px solid {INK}; border-radius: 4px; padding: 0 14px; min-height: 36px; font-weight: 600; }}
QPushButton:hover {{ background: #eceef1; }}
QPushButton:focus {{ border-color: {BLUE}; }}
QPushButton:disabled {{ color: #8d9199; border-color: {LINE}; background: #f4f4f2; }}
QPushButton#primary {{ background: {RED}; color: #ffffff; border-color: {RED}; }}
QPushButton#primary:hover {{ background: #a30f27; border-color: #a30f27; }}
QPushButton#primary:focus {{ border-color: {INK}; }}
QPushButton#primary:disabled {{ background: #dcaab2; border-color: #dcaab2; color: #ffffff; }}
QMessageBox {{ background: #ffffff; }}
QPushButton#small {{ min-height: 26px; padding: 0 12px; }}
QPushButton#small:hover {{ background: {RED}; border-color: {RED}; color: #ffffff; }}
QPushButton#dark {{ background: {INK}; color: #ffffff; }}
QPushButton#dark:hover {{ background: #2c2f36; }}
QPushButton#dark:disabled {{ background: #8d9199; border-color: #8d9199; }}
QPlainTextEdit, QLineEdit, QComboBox, QDateEdit {{ background: #ffffff; border: 2px solid {INK}; border-radius: 4px; padding: 5px 8px; selection-background-color: {BLUE}; }}
QLineEdit, QComboBox, QDateEdit {{ min-height: 26px; }}
QComboBox {{ selection-background-color: #dfe8f8; }}
QPlainTextEdit:focus, QLineEdit:focus, QComboBox:focus, QDateEdit:focus {{ border-color: {BLUE}; }}
QPlainTextEdit, QLineEdit {{ placeholder-text-color: {SOFT}; }}
QComboBox::drop-down, QDateEdit::drop-down {{ border: 0; width: 28px; }}
QComboBox::down-arrow, QDateEdit::down-arrow {{ image: url("{down}"); width: 16px; height: 16px; }}
QComboBox QLineEdit {{ border: 0; padding: 0; min-height: 0; background: transparent; }}
QComboBox QAbstractItemView {{ background: #ffffff; border: 2px solid {INK}; selection-background-color: #dfe8f8; selection-color: {INK}; }}
#reader {{ background: #ffffff; border: 1px solid {LINE}; selection-background-color: {BLUE}; selection-color: #ffffff; }}
#log {{ border: 1px solid {LINE}; font-family: Consolas, monospace; font-size: 13px; }}
QTableWidget {{ background: #ffffff; border: 1px solid {LINE}; gridline-color: transparent; outline: 0; }}
QTableWidget::item {{ border-bottom: 1px solid #e6e8ec; padding: 0 8px; }}
QTableWidget::item:selected {{ background: #dfe8f8; color: {INK}; }}
QTableWidget::indicator {{ width: 18px; height: 18px; border: 2px solid {INK}; border-radius: 3px; background: #ffffff; }}
QTableWidget::indicator:checked {{ background: {RED}; border-color: {RED}; image: url("{tick}"); }}
QListWidget {{ background: #ffffff; border: 1px solid {LINE}; outline: 0; }}
QListWidget::item {{ border-bottom: 1px solid #e6e8ec; }}
QListWidget::item:selected {{ background: #dfe8f8; }}
QHeaderView::section {{ background: #ffffff; border: 0; border-bottom: 2px solid {INK}; padding: 8px; font-weight: 700; }}
QCheckBox {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 2px solid {INK}; border-radius: 3px; background: #ffffff; }}
QCheckBox::indicator:checked {{ background: {RED}; border-color: {RED}; image: url("{tick}"); }}
QProgressBar {{ border: 0; background: #dfe1e5; max-height: 6px; min-height: 6px; }}
QProgressBar::chunk {{ background: {RED}; }}
#updateBar {{ background: #dfe8f8; border-bottom: 1px solid {LINE}; }}
#updateMsg {{ font-weight: 600; }}
QScrollBar:vertical {{ width: 12px; background: #f4f4f2; }}
QScrollBar::handle:vertical {{ background: #a9adb5; min-height: 40px; border-radius: 4px; margin: 2px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
"""


def apply(app) -> None:
    for name in ("Regular", "Medium", "SemiBold", "Bold"):
        QFontDatabase.addApplicationFont(str(resource(f"fonts/Inter-{name}.otf")))
    app.setStyle("Fusion")
    app.setFont(QFont(FAMILY, 10))
    app.setStyleSheet(sheet())
