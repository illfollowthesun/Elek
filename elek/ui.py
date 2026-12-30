"""English keyboard-first desktop interface."""

from __future__ import annotations

import re
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QPoint, QRunnable, QRect, QSize, Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import QActionGroup, QColor, QDesktopServices, QIcon, QImage, QKeyEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLayout, QMainWindow, QMessageBox,
    QMenu, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from . import __version__
from .core import EDIT, KEPT, REJECTED, ElekError, Photo, ShootSession
from .images import ImageCache
from .color_browser import ColorBrowser
from .metadata import burst_groups, burst_hints, read_metadata
from .compare import BurstCompare
from .preferences import Preferences
from .progress import DecisionPace
from .import_dialog import ImportDialog
from .widgets import ElidedLabel, FadingOverlay, Filmstrip, PhotoCanvas, PhotoGrid, SieveStrip, mark_icon

STYLE = """
QWidget { background: #1a1a1a; color: #dddddd; font-family: 'Segoe UI'; font-size: 13px; }
QLabel { background: transparent; }
QLabel#brand { font-size: 15px; font-weight: 700; letter-spacing: 3px; color: #eeeeee; }
QLabel#muted { color: #999999; }
QLabel#hero { font-size: 28px; font-weight: 600; color: #eeeeee; }
QLabel#startHero { font-family: 'Bahnschrift SemiCondensed', 'Bahnschrift', 'Segoe UI'; font-size: 52px; font-weight: 600; color: #eeeeee; }
QLabel#frameNumber { font-family: 'Bahnschrift SemiCondensed', 'Bahnschrift', 'Segoe UI'; font-size: 40px; color: #d9ab52; }
QLabel#eyebrow { color: #999999; font-size: 12px; letter-spacing: 2px; }
QLabel#counter { font-size: 12px; color: #aaaaaa; }
QFrame#lcd { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0f0f0e, stop:1 #1d1d1b);
             border: 1px solid #0a0a0a; border-bottom-color: #4a4a4a; border-radius: 10px; }
QFrame#lcd QLabel#counter { color: #b8a27a; }
QLabel#filename { font-size: 13px; font-weight: 600; color: #dddddd; }
QLabel#badge { border-radius: 4px; padding: 3px 6px; background: #292929; color: #aaaaaa; font-size: 12px; }
QLabel#stepNumber { font-size: 20px; font-weight: 500; color: #999999; }
QLabel#stepTitle { font-size: 15px; font-weight: 600; color: #e0e0e0; }
QLabel#summaryTitle { font-size: 20px; font-weight: 600; color: #eeeeee; }
QLabel#summaryCounts { font-size: 15px; color: #cccccc; }
QFrame#stepCard, QFrame#summaryCard { background: #202020; border: 1px solid #333333; border-radius: 12px; }
QFrame#summaryCard QCheckBox { background: transparent; }
QFrame#rail { background: #1a1a1a; border: none; }
QPushButton { background: #262626; border: 1px solid #3a3a3a; border-radius: 6px;
              padding: 6px 8px; color: #cccccc; font-weight: 500; }
QPushButton:hover { background: #323232; border-color: #666666; color: #eeeeee; }
QPushButton:pressed { background: #3c3c3c; }
QPushButton:checked { background: #383838; border-color: #777777; color: #eeeeee; }
QPushButton#ghost { background: transparent; border-color: transparent; color: #aaaaaa; }
QPushButton#ghost:hover { background: #282828; border-color: #3a3a3a; color: #dddddd; }
QPushButton#recent { text-align: left; background: #202020; border-color: #303030; padding: 9px 12px; }
QPushButton#recent:hover { background: #292929; border-color: #555555; }
QPushButton:disabled { color: #969696; background: #222222; border-color: #303030; }
QPushButton#ghost:disabled { color: #919191; background: transparent; border-color: transparent; }
QComboBox:disabled { color: #969696; background: #222222; border: 1px solid #303030; }
QPushButton#ghost:checked { background: #303030; border-color: #666666; color: #eeeeee; }
QFrame#headerGroup QPushButton { padding: 6px 0; }
QPushButton::menu-indicator { image: none; width: 0px; }
QFrame#statusRow QPushButton, QFrame#statusRow QLabel { font-size: 12px; }
QFrame#compareCell { border: 2px solid transparent; border-radius: 6px; }
QFrame#compareCell[selected="true"] { border-color: #dedede; }
QFrame#compareCell QLabel { border: none; font-size: 13px; }
QPushButton#primary { background: #dedede; color: #1a1a1a; border: 0; padding: 12px 24px; font-weight: 600; }
QPushButton#primary:hover { background: #eeeeee; }
/* Silver keys, as on a camera of 2001: a bright upper half, an edge at the middle. Grey only, next to the photo. */
QPushButton#keep { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #f2f2f2, stop:.48 #d6d6d6, stop:.52 #c0c0c0, stop:1 #dcdcdc);
                   color: #1a1a1a; border: 2px solid #8f8f8f; border-top-color: #ffffff; border-radius: 14px; padding: 6px 4px; font-weight: 600; }
QPushButton#keep:hover { background: #eeeeee; border-color: #779b82; }
QPushButton#keep:pressed { background: #dedede; border-color: #779b82; }
QPushButton#reject { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4c4c4c, stop:.48 #3a3a3a, stop:.52 #2b2b2b, stop:1 #343434);
                     color: #eeeeee; border: 2px solid #1f1f1f; border-top-color: #777777; border-radius: 14px; padding: 6px 4px; font-weight: 600; }
QPushButton#reject:hover { background: #302929; border-color: #b58282; }
QPushButton#reject:pressed { background: #382c2c; border-color: #b58282; }
QPushButton#keep:disabled, QPushButton#reject:disabled, QPushButton#primary:disabled {
    background: #292929; color: #969696; border: 2px solid #333333; }
QPushButton#nav { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #363636, stop:1 #262626); color: #d2d2d2;
                  border: 1px solid #202020; border-top-color: #585858; border-radius: 10px; padding: 7px 5px; }
QPushButton#nav:hover { background: #303030; border-color: #666666; color: #eeeeee; }
QPushButton#nav:pressed { background: #3a3a3a; }
QPushButton#nav:disabled { background: #222222; color: #969696; border: 1px solid #2e2e2e; }
QFrame#choiceCard { background: #202020; border: 1px solid #333333; border-radius: 12px; }
QLabel#keys { font-size: 15px; color: #dddddd; }
QScrollBar:horizontal { background: #252525; height: 8px; margin: 0; }
QScrollBar::handle:horizontal { background: #555555; min-width: 28px; border-radius: 3px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: none; }
QScrollBar:vertical { background: #202020; width: 7px; margin: 0; }
QScrollBar::handle:vertical { background: #555555; min-height: 24px; border-radius: 3px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
QProgressBar { border: none; background: #2a2a2a; border-radius: 3px; max-height: 6px; min-height: 6px; }
QProgressBar::chunk { background: #a8a8a8; border-radius: 3px; }
QPlainTextEdit { background: #1c1c1c; border: 1px solid #393939; border-radius: 6px; padding: 8px; color: #cccccc; }
QMenu { background: #242424; border: 1px solid #444444; padding: 5px; }
QMenu::item { padding: 9px 20px; border-radius: 4px; }
QMenu::item:selected { background: #383838; }
QMenu::separator { background: #3a3a3a; height: 1px; margin: 4px 8px; }
QToolTip { color: #dddddd; background: #383838; border: 1px solid #777777; padding: 6px; }
QMessageBox { background: #202020; }
"""


# The two arrow-key maps (Preferences.arrow_keys; chosen on first launch, Settings → Arrow keys).
ARROW_MODES = {
    "fast": {"name": "Fast culling", "keep": "→ / Enter", "reject": "← / X / Delete", "previous": "↑", "next": "↓",
             "cards": ("→   Keep", "←   Reject", "↑ ↓   Previous / next")},
    "browse": {"name": "Browse first", "keep": "Enter", "reject": "X / Delete", "previous": "←", "next": "→",
               "cards": ("← →   Previous / next", "Enter   Keep", "X / Delete   Reject")},
}


def app_icon() -> QIcon:
    pixmap = QPixmap(128, 128)
    pixmap.fill(QColor("#1a1a1a"))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#dedede"), 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawRoundedRect(27, 23, 74, 82, 12, 12)
    painter.drawLine(43, 66, 59, 82)
    painter.drawLine(59, 82, 87, 48)
    painter.end()
    return QIcon(pixmap)


def label(text: str, name: str = "") -> QLabel:
    result = QLabel(text)
    result.setTextFormat(Qt.TextFormat.PlainText)
    result.setObjectName(name)
    return result


def button(text: str, callback, name: str = "") -> QPushButton:
    result = QPushButton(text)
    result.setObjectName(name)
    result.setCursor(Qt.CursorShape.PointingHandCursor)
    result.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    result.clicked.connect(callback)
    return result


def frame_number(stem: str) -> str:
    """The number the camera gave the photo: IMG_0482 → 0482. Names without one show nothing."""
    digits = re.findall(r"\d+", stem)
    return digits[-1][-5:] if digits else ""


class OperationSignals(QObject):
    finished = Signal(object, object)


class OperationTask(QRunnable):
    def __init__(self, operation):
        super().__init__()
        self.operation = operation
        self.signals = OperationSignals()

    def run(self):
        try:
            self.signals.finished.emit(self.operation(), None)
        except Exception as error:
            self.signals.finished.emit(None, error)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.session: ShootSession | None = None
        self.photos: tuple[Photo, ...] = ()
        self.index = 0
        self.mode = "cull"
        self.busy = False
        self.pace = DecisionPace()
        self._decision_count = 0
        self.preferences = Preferences()
        self.zoomed = False
        self.strip_on = False
        self._attention = False  # an error is on screen: offer Rescan folder beside it
        self.preview_photo = None
        self.summary_requested = False
        self.decode_failures: set[str] = set()
        self.color_profiles = {}
        self.color_browser = None
        self.compare = None
        self.import_dialog = None
        self.metadata = {}
        self.bursts = {}
        self._metadata_task = None
        self._metadata_cancel = Event()
        self._needs_metadata_rescan = False
        self._metadata_pool = QThreadPool(self)
        self._metadata_pool.setMaxThreadCount(1)
        self._task = None
        self._success = ""
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self.cache = ImageCache(self)
        self.cache.loaded.connect(self._image_loaded)
        self.setWindowTitle(f"Elek {__version__} · Beta")
        self.setWindowIcon(app_icon())
        self.resize(1380, 900)
        self.setMinimumSize(1024, 680)
        self.setStyleSheet(STYLE)
        self._build_ui()
        self._apply_arrow_mode()
        if self.preferences.arrow_keys is None:
            self.pages.setCurrentWidget(self.arrow_page)
        if self.preferences.read_error:
            self.feedback.setText("Recent folders and window settings could not be read. Use Open folder to continue; "
                                  "check read permission for the app folder.")
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(180)
        self._resize_timer.timeout.connect(self._request_image)
        self.canvas.resized.connect(lambda: self._resize_timer.start())
        self.canvas.resized.connect(self._position_toast)
        self.canvas.activity.connect(self._reveal_overlays)
        self._restore_geometry()

    def _build_ui(self):
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 12, 20, 10)
        layout.setSpacing(10)
        header = QHBoxLayout()
        header.setSpacing(24)
        identity = QHBoxLayout()
        identity.setSpacing(16)
        identity.addWidget(label("ELEK", "brand"))
        self.folder_label = ElidedLabel("From shoot to shortlist.")
        self.folder_label.setObjectName("muted")
        identity.addWidget(self.folder_label, 1)
        header.addLayout(identity, 1)
        self.rounds = QWidget()
        rounds = QHBoxLayout(self.rounds)
        rounds.setContentsMargins(0, 0, 0, 0)
        rounds.setSpacing(6)
        self.cull_button = button("1  Keep / Reject", lambda: self.set_mode("cull"))
        self.edit_button = button("2  Edit / Lightroom  ·  M", lambda: self.set_mode("edit"))
        for control in (self.cull_button, self.edit_button):
            control.setCheckable(True)
        self.colors_button = button("Color ideas  ·  C", self.open_colors)
        self.colors_button.hide()
        for control in (self.cull_button, self.edit_button, self.colors_button):
            control.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
            rounds.addWidget(control)
        self.rounds.hide()
        header.addWidget(self.rounds)
        self.header_group = QFrame()
        self.header_group.setObjectName("headerGroup")
        menus = QHBoxLayout(self.header_group)
        menus.setContentsMargins(0, 0, 0, 0)
        menus.setSpacing(24)
        self.folders_button = button("Folders ▾", lambda: None, "ghost")
        self.folder_menu = QMenu(self)
        self.folder_actions = {}
        for name, title in (("", "Shoot folder"), (KEPT, "Kept photos · 01_secilen"),
                            (EDIT, "Edit picks · 02_edit"), (REJECTED, "Rejected photos · _red")):
            action = self.folder_menu.addAction(title)
            action.triggered.connect(lambda checked=False, value=name: self.open_shoot_folder(value))
            self.folder_actions[name] = action
            if not name:
                self.folder_menu.addSeparator()
        self.folder_menu.addSeparator()
        self.rescan_action = self.folder_menu.addAction("Rescan folder")
        self.rescan_action.setToolTip("Re-reads the folder and recovers interrupted operations")
        self.rescan_action.triggered.connect(self.retry)
        self.ignored_action = self.folder_menu.addAction("")
        self.ignored_action.setEnabled(False)
        self.ignored_action.setVisible(False)
        self.folders_button.setMenu(self.folder_menu)
        self.folders_button.setEnabled(False)
        menus.addWidget(self.folders_button)
        self.open_button = button("Open", self.choose_folder, "ghost")
        self.open_button.setAccessibleName("Open folder")
        self.open_button.setToolTip("Choose a shoot folder · Ctrl+O")
        menus.addWidget(self.open_button)
        self.settings_button = button("Settings ▾", lambda: None, "ghost")
        settings_menu = QMenu(self)
        self.xmp_action = settings_menu.addAction("Write Lightroom XMP sidecars")
        self.xmp_action.setCheckable(True)
        self.xmp_action.setChecked(self.preferences.write_xmp)
        self.xmp_action.triggered.connect(self._set_xmp)
        arrow_menu = settings_menu.addMenu("Arrow keys")
        arrow_group = QActionGroup(self)
        self.arrow_actions = {}
        for mode, values in ARROW_MODES.items():
            action = arrow_menu.addAction(f"{values['name']}  ·  {' · '.join(values['cards'][:2])}")
            action.setCheckable(True)
            arrow_group.addAction(action)
            action.triggered.connect(lambda checked=False, value=mode: self.set_arrow_mode(value))
            self.arrow_actions[mode] = action
        settings_menu.addSeparator()
        self.import_action = settings_menu.addAction("Import from card… · Ctrl+I")
        self.import_action.triggered.connect(self.choose_import)
        self.settings_button.setMenu(settings_menu)
        menus.addWidget(self.settings_button)
        self.full_button = button("Full screen", self.toggle_fullscreen, "ghost")
        self.full_button.setToolTip("Full screen / window · F11")
        menus.addWidget(self.full_button)
        self.help_button = button("Help", self.toggle_help, "ghost")
        self.help_button.setToolTip("Keyboard help · H / ?")
        menus.addWidget(self.help_button)
        for control in (self.folders_button, self.open_button, self.settings_button, self.full_button, self.help_button):
            control.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        header.addWidget(self.header_group)
        layout.addLayout(header)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        self.pages.currentChanged.connect(lambda index: self.rounds.setVisible(index == 1))

        welcome_page = QScrollArea()
        welcome_page.setFrameShape(QFrame.Shape.NoFrame)
        welcome_page.setWidgetResizable(True)
        welcome_page.setAlignment(Qt.AlignmentFlag.AlignCenter)
        welcome = QWidget()
        welcome_layout = QVBoxLayout(welcome)
        welcome_layout.setSizeConstraint(QLayout.SizeConstraint.SetMinAndMaxSize)
        welcome_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.welcome_content = QWidget()
        self.welcome_content.setMaximumWidth(860)
        intro = QVBoxLayout(self.welcome_content)
        intro.setContentsMargins(0, 12, 0, 12)
        intro.setSpacing(16)
        intro.addWidget(label("Sift the shoot down\nto the frames you will edit", "startHero"))
        description = label("Nothing is deleted. Rejected photos move to their own folder, and Z brings back any decision.", "muted")
        description.setWordWrap(True)
        description.setStyleSheet("font-size: 15px; color: #b4b4b4;")
        intro.addWidget(description)
        self.sieve = SieveStrip()
        intro.addWidget(self.sieve)
        starts = QHBoxLayout()
        starts.setSpacing(10)
        self.start_button = button("Choose a shoot folder", self.choose_folder, "primary")
        starts.addWidget(self.start_button)
        self.start_import_button = button("Import from card", self.choose_import)
        self.start_import_button.setStyleSheet("padding: 12px 20px;")
        starts.addWidget(self.start_import_button)
        starts.addStretch(1)
        intro.addLayout(starts)
        self.recent_layout = QVBoxLayout()
        self.recent_layout.setSpacing(5)
        intro.addSpacing(2)
        intro.addLayout(self.recent_layout)
        self._update_recent()
        welcome_layout.addWidget(self.welcome_content)
        welcome_page.setWidget(welcome)
        self.pages.addWidget(welcome_page)

        gallery = QWidget()
        content = QVBoxLayout(gallery)
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(8)
        stage = QHBoxLayout()
        stage.setSpacing(18)
        self.canvas = PhotoCanvas()
        self.canvas.click_zones = True
        self.canvas.stepped.connect(self.navigate)
        self.canvas.zoom_requested.connect(self.toggle_zoom)
        self.viewer = QStackedWidget()
        self.viewer.addWidget(self.canvas)
        end_page = QScrollArea()
        end_page.setFrameShape(QFrame.Shape.NoFrame)
        end_page.setWidgetResizable(True)
        end_page.setAlignment(Qt.AlignmentFlag.AlignCenter)
        end_body = QWidget()
        end_body_layout = QVBoxLayout(end_body)
        end_body_layout.setSizeConstraint(QLayout.SizeConstraint.SetMinAndMaxSize)
        end_body_layout.setContentsMargins(12, 12, 12, 12)
        end_body_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.end_card = QFrame()
        self.end_card.setObjectName("summaryCard")
        self.end_card.setMinimumWidth(520)
        self.end_card.setMaximumWidth(620)
        end_layout = QVBoxLayout(self.end_card)
        end_layout.setContentsMargins(28, 24, 28, 24)
        end_layout.setSpacing(14)
        eyebrow = label("ROUND COMPLETE", "eyebrow")
        eyebrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        end_layout.addWidget(eyebrow)
        title = label("Your shortlist is ready.", "summaryTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        end_layout.addWidget(title)
        self.end_counts = label("", "summaryCounts")
        self.end_counts.setAlignment(Qt.AlignmentFlag.AlignCenter)
        end_layout.addWidget(self.end_counts)
        self.end_errors = QPlainTextEdit()
        self.end_errors.setReadOnly(True)
        self.end_errors.setMaximumHeight(96)
        self.end_errors.hide()
        end_layout.addWidget(self.end_errors)
        self.round2_button = button("Choose photos for editing  ·  M", lambda: self.set_mode("edit"), "primary")
        end_layout.addWidget(self.round2_button)
        self.explorer_button = button("Open 02_edit in Explorer", self.open_edit_folder)
        end_layout.addWidget(self.explorer_button)
        self.contact_sheet_button = button("Export contact sheet · Ctrl+Shift+E", self.export_contact_sheet)
        end_layout.addWidget(self.contact_sheet_button)
        self.contact_pdf = QCheckBox("Also save PDF")
        end_layout.addWidget(self.contact_pdf, 0, Qt.AlignmentFlag.AlignHCenter)
        folder_links = QHBoxLayout()
        self.kept_folder_button = button("Kept photos  ↗", lambda: self.open_shoot_folder(KEPT), "ghost")
        self.rejected_folder_button = button("Rejected photos  ↗", lambda: self.open_shoot_folder(REJECTED), "ghost")
        folder_links.addWidget(self.kept_folder_button)
        folder_links.addWidget(self.rejected_folder_button)
        end_layout.addLayout(folder_links)
        self.end_undo_button = button("Undo the last decision  ·  Z", self.undo, "ghost")
        end_layout.addWidget(self.end_undo_button)
        end_layout.addWidget(button("Back to photos", self.return_to_photos, "ghost"))
        end_note = label("Decisions saved. Press Z to undo the last one.", "muted")
        end_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        end_layout.addWidget(end_note)
        end_body_layout.addWidget(self.end_card)
        end_page.setWidget(end_body)
        self.viewer.addWidget(end_page)
        self.grid = PhotoGrid()
        self.grid.activated.connect(self._open_from_grid)
        self.viewer.addWidget(self.grid)
        stage.addWidget(self.viewer, 1)
        content.addLayout(stage, 1)
        self.filmstrip = Filmstrip()
        self.filmstrip.activated.connect(self.jump_to)
        content.addWidget(self.filmstrip)

        # Everything that is not the photo stands in one quiet column beside it, so the photo gets the full height.
        self.controls = QFrame()
        self.controls.setObjectName("rail")
        self.controls.setFixedWidth(228)
        rail = QVBoxLayout(self.controls)
        rail.setContentsMargins(0, 0, 0, 0)
        rail.setSpacing(8)
        # Three groups that never move: what this photo is (top), the decision and its undo (middle, level with the
        # photo), moving around (foot).
        lcd = QFrame()
        lcd.setObjectName("lcd")
        display = QVBoxLayout(lcd)
        display.setContentsMargins(12, 6, 12, 9)
        display.setSpacing(2)
        self.frame_number = label("", "frameNumber")
        display.addWidget(self.frame_number)
        self.counter = label("", "counter")
        self.counter.setWordWrap(True)
        self.counter.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.counter.setFixedHeight(34)  # two lines, so a longer count does not push the buttons
        display.addWidget(self.counter)
        rail.addWidget(lcd)
        self.photo_info = QWidget()
        info = QVBoxLayout(self.photo_info)
        info.setContentsMargins(0, 0, 0, 0)
        info.setSpacing(8)
        # Shorten from the left: the frame number and extension tell photos apart.
        self.filename = ElidedLabel(mode=Qt.TextElideMode.ElideLeft)
        self.filename.setObjectName("filename")
        self.filename.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        info.addWidget(self.filename)
        badges = QHBoxLayout()
        badges.setSpacing(6)
        self.raw_badge = label("", "badge")
        badges.addWidget(self.raw_badge)
        self.edit_badge = label("Edit pick", "badge")
        self.edit_badge.setStyleSheet("color: #dedede; background: #363636;")
        badges.addWidget(self.edit_badge)
        badges.addStretch(1)
        info.addLayout(badges)
        rail.addWidget(self.photo_info)
        rail.addStretch(1)
        self.current_folder_button = button("Open folder", self.open_current_folder, "ghost")
        self.current_folder_button.setAccessibleName("Open current photo folder")
        self.current_folder_button.setToolTip("Open this photo's folder")
        self.zoom_button = button("100%", self.toggle_zoom, "ghost")
        self.zoom_button.setToolTip("100% / Fit · F")
        self.info_button = button("Info", self.toggle_info, "ghost")
        self.info_button.setToolTip("Photo information · I")
        self.strip_button = button("Filmstrip", self.toggle_filmstrip, "ghost")
        self.strip_button.setToolTip("Show / hide filmstrip · T")
        self.photo_tools = (self.current_folder_button, self.info_button, self.strip_button, self.zoom_button)
        # Shown on request only: these live in More, each with its key.
        self.more_tools = button("More ▾", lambda: None, "nav")
        menu = QMenu(self.more_tools)
        self.more_tools.setMenu(menu)
        self.tool_actions = {}
        for control in self.photo_tools:
            control.setParent(self.controls)
            control.hide()
            key = control.toolTip().rpartition(" · ")[2] if control is not self.current_folder_button else ""
            action = menu.addAction(f"{control.text()}  ·  {key}" if key else control.text())
            for item in (control, action):
                item.setCheckable(control is not self.current_folder_button)  # these three stay pressed while on
            action.setToolTip(control.toolTip())
            action.triggered.connect(control.click)
            self.tool_actions[control] = action
        decisions = QHBoxLayout()
        decisions.setSpacing(16)  # opposite answers: a slip of the hand should land between them
        self.reject_button = button("Reject", lambda: self.decide(False), "reject")
        self.reject_button.setIcon(mark_icon("rejected", "#dc7a60"))
        self.keep_button = button("Keep  ·  →", lambda: self.decide(True), "keep")
        self.keep_button.setIcon(mark_icon("kept", "#1a1a1a"))
        self.mark_button = button("Edit pick  ·  E", self.toggle_edit, "keep")
        self.mark_button.setToolTip("Copies the photo + matching RAW to 02_edit for Lightroom.")
        for control in (self.reject_button, self.keep_button, self.mark_button):
            control.setFixedHeight(64)
            control.setIconSize(QSize(18, 18))
            control.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            decisions.addWidget(control, 1)
        rail.addLayout(decisions)
        rail.addSpacing(8)
        self.undo_button = button("Undo  ·  Z", self.undo, "nav")
        self.undo_button.setToolTip("Undo the last decision · Z · also after a restart")
        rail.addWidget(self.undo_button)
        rail.addStretch(1)
        self.summary_button = button("Summary", self.show_summary, "nav")
        self.summary_button.setToolTip("Round 2 summary")
        policy = self.summary_button.sizePolicy()
        policy.setRetainSizeWhenHidden(True)  # round 1 has no summary; its place stays, so nothing jumps
        self.summary_button.setSizePolicy(policy)
        rail.addWidget(self.summary_button)
        self.previous_button = button("", lambda: self.navigate(-1), "nav")
        self.previous_button.setAccessibleName("Previous photo")
        self.next_button = button("", lambda: self.navigate(1), "nav")
        self.next_button.setAccessibleName("Next photo")
        self.grid_button = button("All photos  ·  G", self.toggle_grid, "nav")
        self.grid_button.setToolTip("See every photo of the shoot at once · G")
        for pair in ((self.previous_button, self.next_button), (self.grid_button, self.more_tools)):
            row = QHBoxLayout()
            row.setSpacing(8)
            for control in pair:
                control.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                row.addWidget(control, 1)
            rail.addLayout(row)
        stage.addWidget(self.controls)
        self.pages.addWidget(gallery)
        self.pages.addWidget(self._build_arrow_page())

        self.status_row = QFrame()
        self.status_row.setObjectName("statusRow")
        footer = QHBoxLayout(self.status_row)
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(10)
        self.start_first_button = button("Start from first", self.start_from_first, "ghost")
        self.start_first_button.hide()
        footer.addWidget(self.start_first_button)
        self.feedback = label("Choose a shoot folder to start.", "muted")
        self.feedback.setWordWrap(True)
        footer.addWidget(self.feedback, 1)
        self.retry_button = button("Rescan folder", self.retry, "ghost")
        self.retry_button.setToolTip("Re-reads the folder and recovers interrupted operations")
        self.retry_button.hide()
        footer.addWidget(self.retry_button)
        layout.addWidget(self.status_row)
        self.undo_button.setEnabled(False)
        self.setCentralWidget(root)
        self.toast = FadingOverlay(root)
        self.canvas.help.setParent(root)
        self.canvas.help.hide()

    def _build_arrow_page(self):
        """First launch: one screen to choose how the arrow keys work (1 / 2 / Enter, or click)."""
        self.arrow_page = QScrollArea()
        self.arrow_page.setFrameShape(QFrame.Shape.NoFrame)
        self.arrow_page.setWidgetResizable(True)
        body = QWidget()
        outer = QVBoxLayout(body)
        outer.setSizeConstraint(QLayout.SizeConstraint.SetMinAndMaxSize)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content = QWidget()
        content.setMaximumWidth(740)
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 12, 0, 12)
        column.setSpacing(16)
        column.addWidget(label("BEFORE YOU START", "eyebrow"))
        column.addWidget(label("How do you want to use the arrow keys?", "hero"))
        hint = label("Choose one. You can change it any time in Settings → Arrow keys.", "muted")
        hint.setWordWrap(True)
        column.addWidget(hint)
        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.arrow_cards = {}
        for number, (mode, values) in enumerate(ARROW_MODES.items(), 1):
            card = QFrame()
            card.setObjectName("choiceCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(18, 14, 18, 16)
            card_layout.setSpacing(8)
            card_layout.addWidget(label(f"0{number}", "stepNumber"))
            card_layout.addWidget(label(values["name"] + ("  ·  default" if mode == "fast" else ""), "stepTitle"))
            card_layout.addWidget(label("\n".join(values["cards"]), "keys"))
            choose = button(f"Use {values['name'].lower()}  ·  {number}",
                            lambda checked=False, value=mode: self.set_arrow_mode(value),
                            "primary" if mode == "fast" else "")
            choose.setMinimumHeight(44)
            card_layout.addSpacing(6)
            card_layout.addWidget(choose)
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
            self.arrow_cards[mode] = card
            cards.addWidget(card, 1)
        column.addLayout(cards)
        both = label("Both: Backspace / PageUp previous · Space / PageDown next · Z undo · "
                     "a short notice after every Reject", "muted")
        both.setWordWrap(True)
        column.addWidget(both)
        outer.addWidget(content)
        self.arrow_page.setWidget(body)
        return self.arrow_page

    @property
    def arrow_mode(self) -> str:
        return self.preferences.arrow_keys or "fast"

    def set_arrow_mode(self, mode: str):
        try:
            self.preferences.set_arrow_keys(mode)
        except OSError:
            self.preferences.arrow_keys = mode  # this session only
            self.feedback.setText("Arrow-key setting could not be saved. Check write permission for the app folder.")
        self._apply_arrow_mode()
        if self.pages.currentWidget() is self.arrow_page:
            self.pages.setCurrentIndex(1 if self.session else 0)
        self.notify(f"Arrow keys · {ARROW_MODES[mode]['name']}")

    def _apply_arrow_mode(self):
        keys = ARROW_MODES[self.arrow_mode]
        browse = self.arrow_mode == "browse"
        # the labels name the active keys: in Fast culling ← rejects, so Previous shows ↑
        self.previous_button.setText(f"{keys['previous']}  Previous")
        self.next_button.setText(f"Next  {keys['next']}")
        self.previous_button.setToolTip(f"Previous photo · {keys['previous']} / Backspace / PageUp")
        self.next_button.setToolTip(f"Next photo without deciding · {keys['next']} / Space / PageDown")
        self.keep_button.setText("Keep  ·  Enter" if browse else "Keep  ·  →")
        self.reject_button.setText("Reject  ·  X" if browse else "Reject  ·  ←")
        self.keep_button.setToolTip(f"Keep · {keys['keep']} · moves photo + matching RAW to 01_secilen")
        self.reject_button.setToolTip(f"Reject · {keys['reject']} · moves the photo + matching RAW to _red. "
                                      "Z to undo; no files are deleted.")
        for mode, action in self.arrow_actions.items():
            action.setChecked(mode == self.arrow_mode)
        if self.canvas.help.isVisible():
            self.canvas.help.reveal(self._help_text(), auto_fade=False)
            self.canvas.position_overlays()

    def _key_map(self):
        browse = self.arrow_mode == "browse"
        K = Qt.Key
        return {"previous": (K.Key_Up, K.Key_Backspace, K.Key_PageUp) + ((K.Key_Left,) if browse else ()),
                "next": (K.Key_Down, K.Key_Space, K.Key_PageDown) + ((K.Key_Right,) if browse else ()),
                "keep": (K.Key_Return, K.Key_Enter) + (() if browse else (K.Key_Right,)),
                "reject": (K.Key_X, K.Key_Delete) + (() if browse else (K.Key_Left,))}

    def _update_recent(self):
        while self.recent_layout.count():
            item = self.recent_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if self.preferences.recent:
            self.recent_layout.addWidget(label("RECENT FOLDERS", "muted"))
        for path in self.preferences.recent:
            control = button(Path(path).name, lambda checked=False, value=path: self.open_folder(value), "recent")
            control.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            control.setToolTip(path)
            self.recent_layout.addWidget(control)

    def _restore_geometry(self):
        values = self.preferences.window
        if values:
            rectangle = QRect(*values["geometry"])
            screen = self.screen().availableGeometry()
            if not screen.intersects(rectangle):
                rectangle.moveTopLeft(screen.topLeft())
            self.setGeometry(rectangle)

    def show_saved_state(self):
        values = self.preferences.window
        if values.get("fullscreen", True):
            self.showFullScreen()
        elif values.get("maximized"):
            self.showMaximized()
        else:
            self.show()

    def choose_folder(self):
        if self.busy or (self.session and self.session.pending_id):
            return
        path = QFileDialog.getExistingDirectory(self, "Choose a shoot folder",
                                               str(self.session.root) if self.session else "")
        if path:
            self.open_folder(path)

    def open_folder(self, path: str | Path):
        if self.busy or (self.session and self.session.pending_id):
            return
        write_xmp = self.preferences.write_xmp
        active = self.session

        def open_or_rescan():
            root = Path(path).resolve(strict=True)
            if active is not None and root == active.root:
                active.rescan()
                return active
            return ShootSession(root, write_xmp=write_xmp, export_picks=True, palette_cache=self.color_profiles)

        self._run(open_or_rescan, "Opening shoot and journal…", "Shoot ready.", opening=True)

    def _set_xmp(self, enabled):
        if self.busy:
            self.xmp_action.setChecked(self.preferences.write_xmp)
            return
        try:
            self.preferences.set_xmp(enabled)
            if self.session:
                self.session.write_xmp = enabled
        except OSError as error:
            self.xmp_action.setChecked(self.preferences.write_xmp)
            self._show_error(error)

    def choose_import(self):
        if self.busy or (self.session and (self.session.pending_id or self.session.faulted)):
            return
        if self.import_dialog and self.import_dialog.isVisible():
            self.import_dialog.raise_()
            return
        if self.import_dialog is not None:
            self.import_dialog.deleteLater()
        self.import_dialog = ImportDialog(self.preferences.import_destination, self.session, self)
        self.import_dialog.completed.connect(self._import_completed)
        self.import_dialog.finished.connect(self._import_closed)
        self.import_dialog.open()

    def _import_closed(self, _result):
        if self.session and not self.busy:
            self.refresh(self.current.key if self.current else None, rescan=False)

    def _import_completed(self, result):
        try:
            self.preferences.set_import_destination(result.folder.parent)
        except OSError as error:
            self.feedback.setText(f"Import completed, but destination preference could not be saved: {error}")
        def open_result():
            if result.folder.is_dir():
                self.open_folder(result.folder)
            self.feedback.setText(f"{'Import cancelled' if result.cancelled else 'Import complete'} · "
                                  f"{result.copied} verified copies · {result.skipped} skipped")
        QTimer.singleShot(0, open_result)

    def _run(self, operation, message: str, success: str, opening=False, decision_count=0, toast_ms=1500):
        if self.busy:
            return
        self.busy = True
        self._toast_ms = toast_ms
        self._decision_count = decision_count
        self._success = success
        self.feedback.setText(message)
        self._update_enabled()
        self._task = OperationTask(operation)
        self._task.signals.finished.connect(self._folder_opened if opening else self._operation_finished)
        self._pool.start(self._task)

    def _folder_opened(self, result, error):
        self.busy = False
        self._task = None
        if error:
            self._show_error(error)
            return
        if result is self.session:
            self.feedback.setText(self._success)
            self.refresh(self.current.key if self.current else self.session.view["key"], rescan=False)
            self._load_metadata()
            return
        if self.session:
            self.session.close()
        self.session = result
        self.metadata, self.bursts = {}, {}
        self.pace = DecisionPace()
        self.decode_failures.clear()
        self.preview_photo = None
        self.summary_requested = False
        self.zoomed = False
        self.canvas.set_zoom(False)
        self.cache.clear()
        self.folder_label.setText(self.session.root.name)
        self.folder_label.setToolTip(str(self.session.root))
        self.setWindowTitle(f"{self.session.root.name} — Elek {__version__} · Beta")
        self.mode, resume_key, resumed = self.session.resume_position
        self.pages.setCurrentIndex(1)
        recovered = self.session.recovery_count
        self.feedback.setText("Interrupted operation recovered." if recovered else self._success)
        try:
            self.preferences.add_recent(self.session.root)
            self._update_recent()
        except OSError:
            self.feedback.setText("Recent folder could not be saved. Check write permission for the app folder.")
        self.refresh(resume_key, rescan=False)
        self._load_metadata()
        self.start_first_button.setVisible(resumed)
        if resumed and self.current:
            self.notify(f"Resumed at {self.current.jpeg.stem} · round {1 if self.mode == 'cull' else 2}")

    def start_from_first(self):
        if not self.session or self.busy or self.session.pending_id or self.session.faulted:
            return
        self.preview_photo = None
        self.summary_requested = False
        self.zoomed = False
        self.canvas.set_zoom(False)
        self.cache.discard_full_resolution()
        self.refresh(rescan=False)
        self.start_first_button.hide()
        self.notify(f"Started from first · round {1 if self.mode == 'cull' else 2}")

    def _operation_finished(self, _result, error):
        self.busy = False
        self._task = None
        if not error and self._decision_count:
            self.pace.record(self._decision_count)
        self._decision_count = 0
        rescan_metadata = self._needs_metadata_rescan
        self._needs_metadata_rescan = False
        if self.compare:
            self.compare.setEnabled(True)
            if not error:
                self.compare.saved = True
                self.compare.heading.setText("Burst saved · Esc returns to the kept frame · Z in single view undoes the group")
        if error:
            self._show_error(error)
            return
        self.feedback.setText("")
        self._attention = False
        if _result != "picks_unchanged":
            self.notify(self._success, self._toast_ms)
        self.preview_photo = None
        self.summary_requested = (_result in ("picks_refreshed", "picks_unchanged")
                                  or (isinstance(_result, dict) and "contact_sheet" in _result))
        self.zoomed = False
        self.canvas.set_zoom(False)
        self.cache.discard_full_resolution()
        if self.session:
            self.mode = self.session.view["mode"]
            self.refresh(self.session.view["key"], rescan=False)
            if rescan_metadata:
                self._load_metadata()

    def _show_error(self, error):
        from .errors import error_message
        message = error_message(error)
        if self.session and self.session.faulted:
            message += "\nJournal write could not be verified. Resolve the disk problem and reopen the app."
        elif self.session and self.session.pending_id:
            message += "\nThe operation is incomplete. Resolve the destination conflict or disk problem, then press Rescan folder."
        self.feedback.setText(message)
        self._attention = True
        self._update_enabled()
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Operation could not be completed")
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(message)
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        box.button(QMessageBox.StandardButton.Ok).setText("OK")
        box.exec()

    @property
    def current(self) -> Photo | None:
        if self.summary_requested:
            return None
        return self.preview_photo or (self.photos[self.index] if self.photos and self.index < len(self.photos) else None)

    def refresh(self, preferred: str | None = None, *, rescan=True, allow_preview=False):
        if not self.session:
            return
        try:
            snapshot = self.session.rescan() if rescan else self.session.snapshot()
            self.ignored_action.setText(self.session.ignored_notice)
            self.ignored_action.setVisible(bool(self.session.ignored_notice))
            self.photos = snapshot.pending if self.mode == "cull" else snapshot.kept
            self.index = next((i for i, photo in enumerate(self.photos) if photo.key == preferred), 0)
            if allow_preview and preferred and not any(photo.key == preferred for photo in self.photos):
                self.preview_photo = next((photo for photo in self.session.all_photos() if photo.key == preferred), None)
            if self.mode == "cull":
                self.counter.setText(self.pace.line(snapshot, self.mode, len(self.session.edits)))
            else:
                position = self.index + 1 if self.photos else 0
                count = len(self.session.edits)
                self.counter.setText(f"Round 2 · {position} / {len(snapshot.kept)} · {count} edit {'pick' if count == 1 else 'picks'}")
            self.cull_button.setChecked(self.mode == "cull")
            self.edit_button.setChecked(self.mode == "edit")
            photo = self.current
            self.canvas.image = QImage()
            self.canvas.warning = False
            if photo:
                self.filename.setText(photo.jpeg.name)
                self.frame_number.setText(frame_number(photo.jpeg.stem))
                self.raw_badge.setText(f"{photo.jpeg.suffix[1:].upper()} + {photo.raw.suffix[1:].upper()}" if photo.raw
                                       else f"{photo.jpeg.suffix[1:].upper()} · No RAW")
                self.raw_badge.setToolTip("Paired preview and RAW" if photo.raw else "Film / scan · No matching RAW")
                self.raw_badge.setStyleSheet("" if photo.raw else "color: #cccccc; background: #303030;")
                self.raw_badge.show()
                self.edit_badge.setVisible(photo.key in self.session.edits)
                self.mark_button.setText("Remove pick  ·  E" if photo.key in self.session.edits else "Edit pick  ·  E")
                self.canvas.message = "Loading…"
                self.session.save_view(self.mode, photo.key)
                self._request_image()
                self.viewer.setCurrentIndex(0)
                if self.preview_photo:
                    self.filename.setToolTip(f"{photo.jpeg.name} · {photo.state} photo · preview")
            else:
                self.cache.clear()
                self.frame_number.setText("")
                self.filename.setText("Round 1 complete" if self.mode == "cull" and snapshot.total else "No photos")
                if self.summary_requested:
                    self.filename.setText("Round 2 summary")
                self.raw_badge.hide()
                self.edit_badge.hide()
                if self.mode == "cull":
                    self.canvas.message = ("Culling complete.\nPress M to choose photos for editing."
                                           if snapshot.total else "No JPG/JPEG or TIFF photos found in this folder.")
                else:
                    self.canvas.message = "No kept photos yet.\nPress Right or Enter in round 1 to keep photos."
                self.session.save_view(self.mode, None)
                self.viewer.setCurrentIndex(1 if snapshot.total and (self.mode == "cull" or self.summary_requested) else 0)
            self.end_counts.setText(f"{snapshot.total} total  ·  {len(snapshot.kept)} kept  ·  "
                                    f"{len(snapshot.rejected)} rejected\n{len(self.session.edits)} picked for editing")
            for name, title, count in ((KEPT, "Kept photos", len(snapshot.kept)),
                                       (EDIT, "Edit picks", len(self.session.edits)),
                                       (REJECTED, "Rejected photos", len(snapshot.rejected))):
                self.folder_actions[name].setText(f"{title} · {name}  ({count})")
            self._update_decode_summary()
            self.round2_button.setEnabled(bool(snapshot.kept))
            self.filmstrip.set_items(self.session.all_photos(), photo.key if photo else None, self.session.edits)
            self._update_overlays()
            self.canvas.update()
            self._update_enabled()
            QTimer.singleShot(0, self._position_toast)
        except (OSError, ElekError) as error:
            self._show_error(error)

    def _request_image(self):
        if self.current is None:
            return
        neighbors = [self.photos[index].jpeg for offset in (1, 2, -1)
                     if 0 <= (index := self.index + offset) < len(self.photos)]
        bounds = (self.canvas.size() - QSize(32, 32)) * self.devicePixelRatioF()
        if getattr(self, "zoomed", False):
            self.cache.show(self.current.jpeg, [], bounds, full_resolution=True)
        else:
            self.cache.show(self.current.jpeg, neighbors, bounds)

    def _image_loaded(self, path: str, image: QImage, error: str):
        if self.current and path == str(self.current.jpeg):
            self.canvas.image = image
            self.canvas.warning = bool(error)
            if error:
                self.decode_failures.add(self.current.key)
                kind = "TIFF" if self.current.jpeg.suffix.casefold() in {".tif", ".tiff"} else "JPEG"
                hint = ("Press Enter to keep or Delete / X to reject this file."
                        if self.mode == "cull" and not self.preview_photo else "Use Previous or Next to browse.")
                self.canvas.message = f"Could not open {kind}.\n{self.current.jpeg.name}\n{error}\n{hint}"
            else:
                self.decode_failures.discard(self.current.key)
                self.canvas.message = ""
            self._update_decode_summary()
            self.canvas.position_overlays()
            self.canvas.update()

    def _update_decode_summary(self):
        if not self.session:
            return
        if not self.decode_failures:
            if not self.end_errors.document().isEmpty():
                self.end_errors.clear()
                self.end_errors.hide()
            return
        paths = [photo.jpeg.relative_to(self.session.root).as_posix()
                 for photo in self.session.all_photos() if photo.key in self.decode_failures]
        text = "Photos that could not be opened in this session " f"({len(paths)}):\n" + "\n".join(paths) if paths else ""
        if text != self.end_errors.toPlainText():
            self.end_errors.setPlainText(text)
        self.end_errors.setVisible(bool(paths))

    def _update_enabled(self):
        self.settings_button.setEnabled(not self.busy)
        self.start_first_button.setEnabled(not self.busy and bool(self.session) and
                                           not bool(self.session and (self.session.pending_id or self.session.faulted)))
        blocked = self.busy or bool(self.session and (self.session.pending_id or self.session.faulted))
        enabled = self.session is not None and not blocked
        has_photo = enabled and self.current is not None
        for control in (self.cull_button, self.edit_button):
            control.setEnabled(enabled)
        for control in (self.keep_button, self.reject_button, self.mark_button):
            control.setEnabled(has_photo and self.preview_photo is None)
        for control in (self.zoom_button, self.info_button):
            control.setEnabled(has_photo)
        self.colors_button.setVisible(self.mode == "edit")
        self.colors_button.setEnabled(enabled and bool(self.session.snapshot().kept))
        self.strip_button.setEnabled(enabled and (bool(self.session.snapshot().total) or self.strip_on))
        self._sync_tools()
        self.folders_button.setEnabled(self.session is not None and not self.busy)
        self.current_folder_button.setEnabled(has_photo)
        for control, action in self.tool_actions.items():
            action.setEnabled(control.isEnabled())
        self.more_tools.setEnabled(any(action.isEnabled() for action in self.tool_actions.values()))
        for control in (self.kept_folder_button, self.rejected_folder_button, self.explorer_button):
            control.setEnabled(enabled)
        self.previous_button.setEnabled(has_photo and self.index > 0)
        self.next_button.setEnabled(has_photo and self.index + 1 < len(self.photos))
        self.canvas.can_step = (self.previous_button.isEnabled(), self.next_button.isEnabled())
        self.undo_button.setEnabled(enabled and bool(self.session.stack))
        self.end_undo_button.setEnabled(self.undo_button.isEnabled())
        self.open_button.setEnabled(not self.busy and not bool(self.session and self.session.pending_id))
        self.retry_button.setVisible(self.session is not None and
                                     (self._attention or bool(self.session.pending_id or self.session.faulted)))
        self.retry_button.setEnabled(not self.busy and not bool(self.session and self.session.faulted))
        self.rescan_action.setEnabled(self.retry_button.isEnabled() and self.session is not None)
        self.keep_button.setVisible(self.mode == "cull")
        self.reject_button.setVisible(self.mode == "cull")
        self.mark_button.setVisible(self.mode == "edit")
        self.summary_button.setVisible(self.mode == "edit")
        self.summary_button.setEnabled(enabled)
        # Round 2 is where the reader already is: its summary leads to the edit folder instead.
        self.round2_button.setVisible(self.mode == "cull")
        name = "primary" if self.mode == "edit" else ""
        if self.explorer_button.objectName() != name:
            self.explorer_button.setObjectName(name)
            self.explorer_button.style().unpolish(self.explorer_button)
            self.explorer_button.style().polish(self.explorer_button)
        self.contact_sheet_button.setVisible(self.mode == "edit")
        self.contact_pdf.setVisible(self.mode == "edit")
        self.contact_sheet_button.setEnabled(enabled and bool(self.session.edits))
        self.contact_pdf.setEnabled(enabled)
        viewing = self.viewer.currentIndex() == 0
        self.controls.setVisible(viewing)
        self.photo_info.setVisible(viewing)
        self.filmstrip.setVisible(self.strip_on and not self.grid_open)
        self.grid_button.setEnabled(enabled and bool(self.session.snapshot().total))

    def navigate(self, offset: int):
        if self.busy or not self.session or self.session.pending_id or self.session.faulted or not self.photos:
            return
        target = min(max(0, self.index + offset), len(self.photos) - 1)
        if self.preview_photo:
            catalog = self.session.all_photos()
            position = next(i for i, photo in enumerate(catalog) if photo.key == self.preview_photo.key)
            allowed = {photo.key: i for i, photo in enumerate(self.photos)}
            step = 1 if offset > 0 else -1
            target = next((allowed[catalog[i].key] for i in range(position + step,
                           len(catalog) if step > 0 else -1, step) if catalog[i].key in allowed), None)
            if target is None:
                return
        if self.mode == "edit" and offset > 0 and self.index == len(self.photos) - 1:
            self.show_summary()
            return
        self.preview_photo = None
        self.summary_requested = False
        self.zoomed = False
        self.canvas.set_zoom(False)
        self.cache.discard_full_resolution()
        self.refresh(self.photos[target].key, rescan=False)

    def set_mode(self, mode: str):
        if self.busy or not self.session or self.session.pending_id or self.session.faulted:
            return
        self.mode = mode
        self.pace.restart_interval()
        self.preview_photo = None
        self.summary_requested = False
        self.zoomed = False
        self.canvas.set_zoom(False)
        self.cache.discard_full_resolution()
        self.refresh(rescan=False)

    def decide(self, keep: bool):
        if not self.current or self.mode != "cull" or not self.session or self.preview_photo:
            return
        photo = self.current
        remaining = list(self.photos)
        remaining.pop(self.index)
        next_key = remaining[min(self.index, len(remaining) - 1)].key if remaining else None
        self._run(lambda: self.session.decide(photo, keep, next_key), "Moving files…",
                  "Kept" if keep else f"Rejected {photo.jpeg.stem} · Z to undo", decision_count=1,
                  toast_ms=1500 if keep else 3000)

    def toggle_edit(self):
        if not self.current or self.mode != "edit" or not self.session or self.preview_photo:
            return
        photo = self.current
        marked = photo.key in self.session.edits
        self._run(lambda: self.session.toggle_edit(photo), "Saving edit pick…",
                  "Edit pick removed; copies archived" if marked else "Picked for editing")

    def undo(self):
        if self.session and self.session.stack:
            self._run(self.session.undo, "Undoing the last decision…", "Undone")

    def retry(self):
        if self.session and not self.busy and not self.session.faulted:
            self._needs_metadata_rescan = True
            self._run(self.session.recover_pending, "Checking folder and interrupted operation…", "Folder refreshed")

    def notify(self, message, duration=1500):
        self.toast.reveal(message, duration=duration)
        self._position_toast()

    def _position_toast(self):
        origin = self.viewer.mapTo(self.centralWidget(), QPoint(0, 0))
        horizontal = 12 if self.viewer.currentIndex() == 1 else max(8, (self.viewer.width() - self.toast.width()) // 2)
        self.toast.move(origin.x() + horizontal,
                        origin.y() + max(8, self.viewer.height() - self.toast.height() - 18))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "toast"):
            self._position_toast()
            self.canvas.position_overlays()

    def _sync_tools(self):
        """Info, Filmstrip and 100% look pressed exactly while they are on."""
        states = {self.info_button: not self.canvas.info.isHidden(), self.strip_button: self.strip_on,
                  self.zoom_button: self.zoomed}
        for control, on in states.items():
            control.setChecked(on)
            self.tool_actions[control].setChecked(on)

    def toggle_zoom(self):
        if not self.current or self.busy:
            self._sync_tools()
            return
        self.zoomed = not self.zoomed
        self.canvas.set_zoom(self.zoomed)
        self.canvas.image = QImage()
        self.cache.discard_full_resolution()
        self._request_image()
        self._update_overlays()

    def open_compare(self):
        if not self.current or self.busy or not self.session:
            return
        group = next((g for g in burst_groups(self.metadata) if self.current.key in g), None)
        if not group:
            self.notify("This photo is not part of a detected burst.")
            return
        catalog = {p.key: p for p in self.session.all_photos()}
        photos = tuple(catalog[key] for key in group if key in catalog)
        if len(photos) < 2:
            return
        self.compare = BurstCompare(photos, self.current.key, self)
        self.compare.setModal(True)
        self.compare.committed.connect(self._confirm_burst)
        self.compare.finished.connect(self._compare_closed)
        self.compare.open()

    def _confirm_burst(self, photos, selected):
        dialog = self.compare
        if dialog is None or self.busy or not self.session or self.session.pending_id or self.session.faulted:
            return

        def operation():
            self.session.decide_burst(photos, selected)
            return selected
        dialog.setEnabled(False)
        self._run(operation, "Saving burst decision…", "Burst decision saved · Z undoes the whole group",
                  decision_count=sum(photo.state == "pending" for photo in photos))

    def _compare_closed(self, _result):
        dialog = self.compare
        if dialog and dialog.saved:
            self.jump_to(dialog.selected)
        self.compare = None
        if dialog is not None:
            dialog.deleteLater()

    def toggle_info(self):
        if not self.current:
            return
        if self.canvas.info.isVisible() and self.canvas.info.effect.opacity() > .5:
            self.canvas.info.dismiss()
        else:
            self._show_info()
        self._sync_tools()

    def _show_info(self):
        if self.current:
            info = self.metadata.get(self.current.key)
            self.canvas.info.reveal(info.text() if info else f"{self.current.jpeg.name}\nReading EXIF…")
            self.canvas.position_overlays()

    def toggle_help(self):
        if self.canvas.help.isVisible():
            self.canvas.help.dismiss()
        else:
            self.canvas.help.reveal(self._help_text(), auto_fade=False)
            self.canvas.position_overlays()

    def _help_text(self):
        keys = ARROW_MODES[self.arrow_mode]
        return (f"KEYBOARD · ELEK {__version__} · BETA\n"
                f"Arrow keys: {keys['name']}  ·  change in Settings → Arrow keys\n\n"
                "ROUND 1 · KEEP OR REJECT\n"
                f"{keys['keep']}   Keep → 01_secilen\n"
                f"{keys['reject']}   Reject → _red (no files deleted)\n"
                "B   Burst compare · 1–4 pick · Shift+Enter keep this, reject others\n\n"
                "ROUND 2 · EDIT / LIGHTROOM\n"
                "E   copy to 02_edit / remove edit pick\n"
                "C   Color ideas     Ctrl+Shift+E   Contact sheet (in the summary)\n\n"
                "ANYWHERE\n"
                f"{keys['previous']} / Backspace / PageUp   Previous     {keys['next']} / Space / PageDown   Next\n"
                "Click the photo's left / right third   Previous / next     Double-click   100% / Fit\n"
                "Z   Undo, also after a restart     M   Switch round\n"
                "F   100% / Fit     Drag   Pan     I   Photo info     T   Filmstrip     G   All photos\n"
                "H / ?   Help     Esc   Close help / leave zoom     F11   Full screen\n"
                "Ctrl+O   Open folder     Ctrl+I   Import from card\n\n"
                "Decisions are saved automatically.")

    def toggle_filmstrip(self):
        self.strip_on = not self.strip_on
        self.filmstrip.setVisible(self.strip_on)
        self.filmstrip.request_visible()
        self._sync_tools()

    @property
    def grid_open(self) -> bool:
        return self.viewer.currentIndex() == 2

    def toggle_grid(self):
        """All photos of the shoot on one page; the same key, Esc or a photo goes back."""
        if self.grid_open:
            self.viewer.setCurrentIndex(self._behind_grid)
            self.feedback.setText("")
        elif self.session and not self.busy and self.session.snapshot().total:
            self._behind_grid = self.viewer.currentIndex()
            self.canvas.help.dismiss()
            self.toast.dismiss()
            self.grid.set_items(self.session.all_photos(), self.current.key if self.current else None, self.session.edits)
            self.viewer.setCurrentIndex(2)
            self.feedback.setText("All photos  ·  click one to open it  ·  G or Esc goes back")
        self._update_enabled()

    def _open_from_grid(self, key):
        self.viewer.setCurrentIndex(self._behind_grid)
        self.feedback.setText("")
        self.jump_to(key)

    def _reveal_overlays(self):
        self._update_overlays()
        if self.canvas.info.isVisible():
            self._show_info()

    def _update_overlays(self):
        photo = self.current
        if not photo:
            self.canvas.hud.dismiss()
            self.canvas.info.dismiss()
            self._sync_tools()
            return
        hint = self.bursts.get(photo.key)
        parts = ([f"Burst {hint[0]}/{hint[1]}"] if hint else []) + (["100% · drag to pan · F to fit"] if self.zoomed else [])
        if parts:
            self.canvas.hud.reveal("  ·  ".join(parts))
        else:
            self.canvas.hud.dismiss()
        if self.canvas.info.isVisible():
            self._show_info()
        self._sync_tools()
        self.canvas.position_overlays()

    def _load_metadata(self):
        self._metadata_cancel.set()
        cancel = self._metadata_cancel = Event()
        photos = self.session.all_photos()
        self.metadata, self.bursts = {}, {}
        self._update_overlays()

        def read_catalog():
            metadata = {}
            for photo in photos:
                if cancel.is_set():
                    break
                metadata[photo.key] = read_metadata(photo.jpeg)
            return cancel, metadata

        task = OperationTask(read_catalog)
        task.signals.finished.connect(self._metadata_loaded)
        self._metadata_task = task
        self._metadata_pool.start(task)

    def _metadata_loaded(self, result, error):
        if not error and result[0] is self._metadata_cancel and not self._metadata_cancel.is_set():
            self.metadata = result[1]
            self.bursts = burst_hints(self.metadata)
            self._update_overlays()

    def jump_to(self, key):
        if self.busy or not self.session or self.session.pending_id:
            return
        photo = next((photo for photo in self.session.all_photos() if photo.key == key), None)
        if not photo:
            return
        self.mode = "edit" if photo.state == "kept" else "cull"
        self.preview_photo = photo if photo.state == "rejected" else None
        self.summary_requested = False
        self.zoomed = False
        self.canvas.set_zoom(False)
        self.cache.discard_full_resolution()
        self.refresh(key, rescan=False, allow_preview=True)

    def show_summary(self):
        if self.session and not self.busy:
            self.summary_requested = True
            self.preview_photo = None
            self.toast.dismiss()  # "Picked for editing" belongs to the photo just left
            self.refresh(rescan=False)
            self._run(self.session.refresh_picks, "Saving the pick list…", "Pick list saved · Divit: Images → Add from Elek")

    def export_contact_sheet(self):
        if not self.session or self.busy or self.mode != "edit" or not self.summary_requested or not self.session.edits:
            return
        include_pdf = self.contact_pdf.isChecked()
        self._run(lambda: self.session.export_contact_sheet(include_pdf),
                  "Building contact sheet…", "Contact sheet saved in 02_edit · Z to undo")

    def return_to_photos(self):
        self.summary_requested = False
        self.refresh(rescan=False)

    def open_colors(self):
        if not self.session or self.busy or self.mode != "edit" or self.session.pending_id or self.session.faulted:
            return
        photos = self.session.snapshot().kept
        if not photos:
            return
        if self.color_browser is not None:
            self.color_browser.deleteLater()
        reference = self.current.key if self.current else None
        self.color_browser = ColorBrowser(photos, reference, self.color_profiles, self)
        self.color_browser.activated.connect(self.jump_to)
        self.color_browser.analyzed.connect(self._colors_analyzed)
        self.color_browser.open()

    def _colors_analyzed(self, failures):
        self.decode_failures.update(failures)
        self._update_decode_summary()

    def open_edit_folder(self):
        self.open_shoot_folder(EDIT)

    def open_current_folder(self):
        if self.current and self.session:
            relative = self.current.jpeg.parent.relative_to(self.session.root)
            self.open_shoot_folder("" if relative == Path(".") else relative.as_posix())

    def open_shoot_folder(self, name=""):
        if not self.session or self.busy:
            return
        try:
            if name not in {"", KEPT, EDIT, REJECTED}:
                raise ElekError("Only folders inside this shoot can be opened.")
            path = self.session._path(name) if name else self.session.root
            path.mkdir(exist_ok=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                raise OSError(f"Could not open Explorer. Open this folder manually: {path}")
        except (OSError, ElekError) as error:
            self._show_error(error)

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showMaximized()
        else:
            self.showFullScreen()

    def keyPressEvent(self, event: QKeyEvent):
        key = event.key()
        modifiers = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        if self.pages.currentWidget() is self.arrow_page and not modifiers and not event.isAutoRepeat():
            choice = {Qt.Key.Key_1: "fast", Qt.Key.Key_2: "browse",
                      Qt.Key.Key_Return: "fast", Qt.Key.Key_Enter: "fast"}.get(key)
            if choice:
                self.set_arrow_mode(choice)
                return
        keys = self._key_map()
        if key == Qt.Key.Key_F11:
            self.toggle_fullscreen()
        elif key == Qt.Key.Key_Escape:
            if self.canvas.help.isVisible():
                self.canvas.help.dismiss()
            elif self.grid_open:
                self.toggle_grid()
            elif self.zoomed:
                self.toggle_zoom()
            elif self.isFullScreen():
                self.showMaximized()
        elif key in (Qt.Key.Key_H, Qt.Key.Key_Question):
            self.toggle_help()
        elif key == Qt.Key.Key_O and modifiers == Qt.KeyboardModifier.ControlModifier:
            self.choose_folder()
        elif key == Qt.Key.Key_I and modifiers == Qt.KeyboardModifier.ControlModifier:
            self.choose_import()
        elif (key == Qt.Key.Key_E and modifiers == (Qt.KeyboardModifier.ControlModifier
                                                   | Qt.KeyboardModifier.ShiftModifier)):
            self.export_contact_sheet()
        elif self.busy or event.isAutoRepeat() or not self.session or self.session.pending_id or self.session.faulted:
            return
        elif modifiers and not (key == Qt.Key.Key_Z and modifiers == Qt.KeyboardModifier.ControlModifier):
            super().keyPressEvent(event)
            return
        elif key == Qt.Key.Key_G:
            self.toggle_grid()
        elif self.grid_open:
            self.grid.key(key)  # no decision can be made on a photo that is not on screen by itself
        elif key == Qt.Key.Key_M:
            self.set_mode("edit" if self.mode == "cull" else "cull")
        elif key == Qt.Key.Key_Z:
            self.undo()
        elif key == Qt.Key.Key_F:
            self.toggle_zoom()
        elif key == Qt.Key.Key_I:
            self.toggle_info()
        elif key == Qt.Key.Key_C:
            self.open_colors()
        elif key == Qt.Key.Key_B:
            self.open_compare()
        elif key == Qt.Key.Key_T:
            if self.strip_button.isEnabled():
                self.toggle_filmstrip()
        elif key in keys["previous"]:
            self.navigate(-1)
        elif key in keys["next"]:
            self.navigate(1)
        elif self.mode == "cull" and key in keys["keep"]:
            self.decide(True)
        elif self.mode == "cull" and key in keys["reject"]:
            self.decide(False)
        elif self.mode == "edit" and key == Qt.Key.Key_E:
            self.toggle_edit()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if self.import_dialog and self.import_dialog.running:
            self.import_dialog.reject()
            self.feedback.setText("Cancelling import. Close the window once verified files are saved.")
            event.ignore()
            return
        if self.busy:
            self.feedback.setText("A file operation is running. Close the window once it finishes.")
            event.ignore()
            return
        if self.color_browser is not None:
            self.color_browser.reject()
        self._resize_timer.stop()
        self._metadata_cancel.set()
        self.cache.close()
        self.filmstrip.cache.close()
        self.grid.cache.close()
        self._metadata_pool.waitForDone()
        rectangle = self.normalGeometry() if self.isFullScreen() or self.isMaximized() else self.geometry()
        try:
            self.preferences.save_window([rectangle.x(), rectangle.y(), rectangle.width(), rectangle.height()],
                                         self.isFullScreen(), self.isMaximized())
        except OSError:
            self.feedback.setText("Window settings could not be saved. Check write permission for the app folder.")
        if self.session:
            self.session.close()
        event.accept()
