"""Studio's shared palette, type and logical pixels. Qt owns display scaling."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QFont, QColor, QPainter, QPixmap
from vehicle_runtime import platform_support
from PySide6.QtWidgets import QApplication, QStyle, QToolButton, QVBoxLayout, QWidget

XS, S, M, L, XL, CONTROL, LARGE, HERO = 4, 8, 12, 16, 24, 32, 48, 64
ICON, RADIUS, LINE = 20, XS, 1
COLORS = dict(canvas="#10161d", surface="#18212b", raised="#24323f", hover="#314453",
              accent="#62e2c6", selected="#1b403e", ink="#e5edf5", muted="#abc0d0",
              dim="#859bad", border="#344653", warning="#ffaca7", dark="#082923")
TYPE = dict(note=9, body=10, section=13, title=17)


# Segoe MDL2 glyphs are private-use characters. Prefer desktop theme icons
# elsewhere, with Qt's built-in icons for minimal and headless installs.
DESKTOP_ICONS = {
    0xe80f: ("go-home", QStyle.SP_DirHomeIcon),
    0xf158: ("applications-graphics", QStyle.SP_FileDialogContentsView),
    0xe790: ("applications-paint", QStyle.SP_FileDialogDetailedView),
    0xe74c: ("applications-engineering", QStyle.SP_FileDialogListView),
    0xe77b: ("avatar-default", QStyle.SP_ComputerIcon),
    0xe8a9: ("view-list-tree", QStyle.SP_FileDialogToParent),
    0xe81e: ("view-grid", QStyle.SP_FileDialogInfoView),
    0xe706: ("display-brightness", QStyle.SP_DesktopIcon),
    0xe710: ("document-new", QStyle.SP_FileIcon),
    0xe8e5: ("document-open", QStyle.SP_DialogOpenButton),
    0xe74e: ("document-save", QStyle.SP_DialogSaveButton),
    0xe8b5: ("document-import", QStyle.SP_DirOpenIcon),
    0xe804: ("applications-games", QStyle.SP_DriveHDIcon),
    0xe9d9: ("dialog-information", QStyle.SP_MessageBoxInformation),
    0xe7a7: ("edit-undo", QStyle.SP_ArrowBack),
    0xe7a6: ("edit-redo", QStyle.SP_ArrowForward),
    0xe945: ("preferences-system", QStyle.SP_BrowserReload),
    0xe73e: ("emblem-default", QStyle.SP_DialogOkButton),
    0xe90f: ("system-run", QStyle.SP_CommandLink),
    0xe896: ("system-software-install", QStyle.SP_ArrowDown),
    0xe768: ("media-playback-start", QStyle.SP_MediaPlay),
    0xe70d: ("pan-down", QStyle.SP_ArrowDown),
    0xe82d: ("help-browser", QStyle.SP_DialogHelpButton),
    0xe713: ("preferences-system", QStyle.SP_ComputerIcon),
    0xe72a: ("go-next", QStyle.SP_ArrowForward),
    0xe7b8: ("folder", QStyle.SP_DirIcon),
    0xe777: ("document-revert", QStyle.SP_DialogResetButton),
}

def icon(code, col=COLORS["ink"]):
    """Render the Windows system vector glyph at native and high DPI sizes."""
    if not platform_support.IS_WINDOWS:
        name, fallback = DESKTOP_ICONS.get(code, ("text-x-generic", QStyle.SP_FileIcon))
        return QIcon.fromTheme(name, QApplication.style().standardIcon(fallback))
    result = QIcon()
    for size in (16, ICON, 24, 32, 40, 48, 64):
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        font = QFont("Segoe MDL2 Assets")
        font.setPixelSize(round(size * .82))
        with QPainter(pix) as painter:
            painter.setRenderHint(QPainter.TextAntialiasing)
            painter.setPen(QColor(col))
            painter.setFont(font)
            painter.drawText(pix.rect(), Qt.AlignCenter, chr(code))
        result.addPixmap(pix)
    return result


def disclosure(parent, title, expanded=False):
    """Return a content layout with a keyboard accessible disclosure header."""
    toggle = QToolButton()
    toggle.setText(title)
    toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
    toggle.setCheckable(True)
    toggle.setObjectName("disclosure")
    parent.addWidget(toggle)
    content = QWidget()
    layout = QVBoxLayout(content)
    layout.setContentsMargins(0, 0, 0, S)
    layout.setSpacing(S)
    parent.addWidget(content)

    def update(opened):
        toggle.setArrowType(Qt.DownArrow if opened else Qt.RightArrow)
        content.setVisible(opened)
    toggle.toggled.connect(update)
    toggle.setChecked(expanded)
    update(expanded)
    return layout


THEME = """
QWidget {background:%(surface)s;color:%(ink)s;font:%(body)dpt "Segoe UI";selection-background-color:#24665c}
QLabel,QCheckBox,QRadioButton {background:transparent}
QMenuBar,QMenuBar::item,QToolBar,QStatusBar,QWidget#rail,QListWidget#nav {background:%(canvas)s}
QMenuBar::item {padding:4px 12px}
QMenu {padding:4px;border:1px solid %(border)s}
QMenu::item {padding:8px 24px}
QMenu::item:selected,QMenuBar::item:selected,QComboBox QAbstractItemView::item:selected {background:%(hover)s}
QToolBar {spacing:4px;padding:4px 8px 8px;border:0}
QToolBar::separator {background:%(border)s;width:1px;margin:8px 4px}
QPushButton,QToolButton {background:%(raised)s;border:%(line)dpx solid transparent;
    border-radius:%(radius)dpx;min-height:%(content)dpx;padding:4px 12px}
QToolButton,QPushButton#ghost {background:transparent;padding:4px 8px}
QToolButton#disclosure {color:%(accent)s;text-align:left;font-weight:600}
QWidget#rail QPushButton {text-align:left;padding:8px 12px}
QPushButton#remove,QLabel#error {color:%(warning)s}
QToolButton:hover,QPushButton:hover,QPushButton#ghost:hover {background:%(hover)s}
QToolButton:pressed,QPushButton:pressed,QToolButton:checked {background:%(selected)s}
QToolButton#install,QPushButton#primary {background:%(accent)s;color:%(dark)s;font-weight:600}
QToolButton#install:hover,QPushButton#primary:hover {background:#9df2dd}
QToolButton#install:pressed,QPushButton#primary:pressed {background:#3bb59f}
QWidget:disabled {color:%(dim)s}
QToolButton#install:disabled,QPushButton#primary:disabled {background:%(raised)s;color:%(dim)s}
QLabel#success,QLabel#brand,QLabel#eyebrow {color:%(accent)s;font-weight:600}
QLabel#muted {color:%(muted)s;font-size:%(note)dpt}
QLabel#head {font:600 %(section)dpt "Segoe UI"}
QLabel#hero {font:600 %(title)dpt "Segoe UI"}
QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QPlainTextEdit {background:%(canvas)s;
    border:1px solid %(border)s;border-radius:%(radius)dpx;min-height:%(content)dpx;padding:4px 8px}
QComboBox QLineEdit,QSpinBox QLineEdit,QDoubleSpinBox QLineEdit {border:0;padding:0;min-height:0}
QPlainTextEdit#log {font:%(note)dpt "Consolas"}
QTreeWidget,QListWidget {border:1px solid transparent;alternate-background-color:%(canvas)s}
QTreeWidget::item,QListWidget::item {padding:4px;border-radius:4px}
QTreeWidget#library::item {padding:12px 8px}
QListWidget#nav::item {min-height:20px;padding:4px 8px}
QListWidget::item:hover,QTreeWidget::item:hover {background:%(raised)s}
QTreeWidget::item:selected,QListWidget::item:selected {background:%(selected)s;color:#a6f7e7}
QHeaderView::section {background:%(raised)s;color:%(muted)s;padding:8px;border:0}
QScrollArea,QTabWidget::pane,QStatusBar::item {border:0}
QSplitter::handle {background:%(canvas)s;width:4px;height:4px}
QSplitter::handle:hover {background:%(accent)s}
QTabBar::tab {padding:8px 12px;color:%(muted)s;border-bottom:2px solid transparent}
QTabBar::tab:selected {border-color:%(accent)s;color:%(ink)s}
QTabBar::tab:hover {background:%(raised)s}
QProgressBar {border:0;background:%(raised)s;text-align:center;min-height:4px}
QProgressBar::chunk {background:#21736a}
QScrollBar:vertical {width:12px;background:%(surface)s}
QScrollBar::handle:vertical {background:#506576;min-height:24px;border-radius:4px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QGroupBox {border:0;margin-top:16px;padding-top:12px;font-weight:600}
QGroupBox::title {color:%(accent)s;subcontrol-origin:margin;left:0}
QCheckBox,QRadioButton {spacing:8px;padding:4px 0}
QToolTip {background:%(raised)s;color:%(ink)s;border:1px solid %(border)s;padding:4px}
QLineEdit:focus,QComboBox:focus,QPushButton:focus,QToolButton:focus,QDoubleSpinBox:focus,
QSpinBox:focus,QListWidget:focus,QTreeWidget:focus,QPlainTextEdit:focus {border:1px solid %(accent)s}
QPushButton#primary:focus,QToolButton#install:focus {border:1px solid white}
""" % dict(COLORS, **TYPE, line=LINE, radius=RADIUS, content=CONTROL-2*(XS+LINE))
