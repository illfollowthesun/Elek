"""Folder access and usable layouts at the supported minimum window size."""

import os
import time
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QFontDatabase, QHelpEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from elek.core import EDIT, KEPT, LOG, REJECTED
from elek import __version__
from elek.ui import MainWindow


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    # The offscreen plugin does not discover Windows fonts. Use the same actual
    # Segoe UI fonts as the packaged screenshot probe for meaningful geometry.
    for name in ("segoeui.ttf", "segoeuib.ttf", "seguisym.ttf"):
        QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / name))
    return application


def wait(app, predicate):
    deadline = time.monotonic() + 10
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        QTest.qWait(5)
    assert predicate(), "UI operation did not finish"
    app.processEvents()


@pytest.fixture
def window(app, monkeypatch):
    def capture_error(window, error):
        window.last_error = error
        window._update_enabled()
    monkeypatch.setattr(MainWindow, "_show_error", capture_error)
    window = MainWindow()
    window.resize(1024, 680)
    window.show()
    app.processEvents()
    yield window
    wait(app, lambda: not window.busy)
    window.close()
    app.processEvents()


def open_photos(app, window, shoot, names=("IMG_0001", "IMG_0002")):
    for name in names:
        Image.new("RGB", (160, 100), "gray").save(shoot / f"{name}.JPG")
        (shoot / f"{name}.CR3").write_bytes(b"GENERATED RAW")
    window.open_folder(shoot)
    wait(app, lambda: not window.busy and not window.canvas.image.isNull())


def test_beta_version_visible_before_and_after_opening_and_in_fullscreen_help(app, window, shoot):
    assert __version__ in window.windowTitle() and "Beta" in window.windowTitle()
    open_photos(app, window, shoot)
    assert __version__ in window.windowTitle()
    window.showFullScreen()
    window.toggle_help()
    assert __version__ in window.canvas.help.text()
    assert "BETA" in window.canvas.help.text()


def test_folder_menu_opens_only_managed_shoot_directories(app, window, shoot, monkeypatch):
    assert not window.folders_button.isEnabled()
    open_photos(app, window, shoot)
    window.decide(True)
    wait(app, lambda: not window.busy)
    window.decide(False)
    wait(app, lambda: not window.busy)
    window.set_mode("edit")
    window.toggle_edit()
    wait(app, lambda: not window.busy)
    assert all("(1)" in window.folder_actions[name].text() for name in (KEPT, EDIT, REJECTED))
    opened = []
    monkeypatch.setattr("elek.ui.QDesktopServices.openUrl",
                        lambda url: opened.append(Path(url.toLocalFile())) or True)
    before = (shoot / LOG).read_bytes()
    for name in ("", KEPT, EDIT, REJECTED):
        window.folder_actions[name].trigger()
    assert opened == [shoot, shoot / KEPT, shoot / EDIT, shoot / REJECTED]
    assert (shoot / LOG).read_bytes() == before
    window.open_shoot_folder("../outside")
    assert len(opened) == 4 and hasattr(window, "last_error")


def test_current_photo_folder_and_summary_links_follow_moved_files(app, window, shoot, monkeypatch):
    open_photos(app, window, shoot)
    opened = []
    monkeypatch.setattr("elek.ui.QDesktopServices.openUrl",
                        lambda url: opened.append(Path(url.toLocalFile())) or True)
    window.current_folder_button.click()
    assert opened[-1] == shoot
    window.decide(True)
    wait(app, lambda: not window.busy)
    window.decide(False)
    wait(app, lambda: not window.busy)
    window.kept_folder_button.click()
    window.rejected_folder_button.click()
    window.explorer_button.click()
    assert opened[-3:] == [shoot / KEPT, shoot / REJECTED, shoot / EDIT]
    window.jump_to("img_0001")
    window.current_folder_button.click()
    assert opened[-1] == shoot / KEPT
    window.jump_to("img_0002")
    window.current_folder_button.click()
    assert opened[-1] == shoot / REJECTED


def test_folder_open_failure_has_actionable_error(app, window, shoot, monkeypatch):
    open_photos(app, window, shoot)
    monkeypatch.setattr("elek.ui.QDesktopServices.openUrl", lambda url: False)
    window.folder_actions[KEPT].trigger()
    assert "Could not open Explorer" in str(window.last_error)
    assert str(shoot / KEPT) in str(window.last_error)


@pytest.mark.parametrize("dimensions", [(1024, 680), (1440, 960)])
def test_gallery_controls_and_help_fit_supported_window_sizes(app, window, shoot, dimensions):
    window.resize(*dimensions)
    open_photos(app, window, shoot)
    controls = (window.frame_number, window.filename, window.raw_badge, window.counter, window.reject_button, window.keep_button,
                window.undo_button, window.previous_button, window.next_button, window.grid_button, window.more_tools)
    areas = [control.rect().translated(control.mapTo(window.controls, QPoint())) for control in controls]
    for area in areas:
        assert window.controls.rect().contains(area)
    for index, area in enumerate(areas):
        assert all(not area.intersects(other) for other in areas[index + 1:])
    assert window.canvas.height() >= 300
    QTest.keyClick(window, Qt.Key.Key_H)
    help_panel = window.canvas.help
    assert help_panel.isVisible() and help_panel.parentWidget() is window.centralWidget()
    assert window.centralWidget().rect().contains(help_panel.geometry())
    QTest.keyClick(window, Qt.Key.Key_H)
    window.notify("Kept")
    window.toggle_filmstrip()
    app.processEvents()
    viewer_bounds = window.viewer.rect().translated(window.viewer.mapTo(window.centralWidget(), QPoint(0, 0)))
    assert viewer_bounds.contains(window.toast.geometry())


@pytest.mark.parametrize("dimensions", [(1024, 680), (1440, 900), (1920, 1040)])
def test_the_decision_is_level_with_the_photo_apart_from_its_opposite_and_never_moves(app, window, shoot, dimensions):
    window.resize(*dimensions)
    open_photos(app, window, shoot)

    def place(control):
        return control.rect().translated(control.mapTo(window.centralWidget(), QPoint()))
    keep, reject, undo = place(window.keep_button), place(window.reject_button), place(window.undo_button)
    assert keep.left() - reject.right() - 1 >= 16 and undo.top() - keep.bottom() - 1 >= 16
    assert min(keep.width(), keep.height()) >= 64
    assert abs(keep.center().y() - place(window.canvas).center().y()) <= 24
    window.decide(True)
    wait(app, lambda: not window.busy)
    window.set_mode("edit")
    app.processEvents()
    pick = place(window.mark_button)
    assert (pick.top(), pick.height(), pick.right()) == (keep.top(), keep.height(), keep.right())
    assert place(window.undo_button) == undo


def test_long_filename_keeps_extension_visible_and_controls_accessible(app, window, shoot):
    name = "IMG_0001_" + "uzun_dosya_adi_" * 8
    open_photos(app, window, shoot, (name,))
    assert window.filename.text() == f"{name}.JPG"
    assert window.filename.toolTip() == f"{name}.JPG"
    assert QLabel.text(window.filename).endswith(".JPG")
    assert len(QLabel.text(window.filename)) < len(window.filename.text())
    assert window.filename.width() <= window.controls.width() == 228
    assert window.keep_button.isEnabled() and window.current_folder_button.isEnabled()


@pytest.mark.parametrize("dimensions", [(1024, 680), (1440, 900)])
def test_edit_pick_controls_keep_their_full_width(app, window, shoot, dimensions):
    window.resize(*dimensions)
    open_photos(app, window, shoot)
    window.decide(True)
    wait(app, lambda: not window.busy)
    window.set_mode("edit")
    window.toggle_edit()
    wait(app, lambda: not window.busy)
    assert window.edit_badge.isVisible()
    assert window.mark_button.text() == "Remove pick  ·  E"
    for control in (window.more_tools, window.mark_button, window.summary_button):
        assert control.isVisible() and control.width() >= control.sizeHint().width()
        assert window.controls.rect().contains(control.rect().translated(control.mapTo(window.controls, QPoint())))
    assert window.tool_actions[window.current_folder_button].isEnabled()
    assert window.mark_button.mapTo(window.controls, QPoint()).x() == 0 and window.mark_button.width() == window.controls.width()


def test_filmstrip_reports_corrupt_thumbnail_and_preserves_full_name(app, window, shoot, monkeypatch):
    name = "ZZZ_CORRUPT_" + "long_filename_" * 5 + ".JPG"
    broken = shoot / name
    broken.write_bytes(b"generated broken JPEG")
    open_photos(app, window, shoot)
    window.toggle_filmstrip()
    strip = window.filmstrip
    wait(app, lambda: bool(strip.cache.preview(broken, strip.thumbnail_size)[1]))
    assert not strip.horizontalScrollBar().isVisible()
    tips = []
    monkeypatch.setattr("elek.widgets.QToolTip.showText", lambda _point, text, _widget: tips.append(text))
    point = QPoint(2 * strip.item_width + 10, 10)
    app.sendEvent(strip.viewport(), QHelpEvent(QEvent.Type.ToolTip, point, strip.viewport().mapToGlobal(point)))
    assert tips and tips[0].startswith(f"{name}\nUnreadable:")


def test_help_on_welcome_keeps_start_screen_and_recent_folders_accessible(app, window, tmp_path):
    for index in range(5):
        folder = tmp_path / f"Recent {index}"
        folder.mkdir()
        window.preferences.add_recent(folder)
    window._update_recent()
    app.processEvents()
    assert window.recent_layout.count() == 6
    QTest.keyClick(window, Qt.Key.Key_H)
    assert window.pages.currentIndex() == 0 and window.canvas.help.isVisible()
    assert window.centralWidget().rect().contains(window.canvas.help.geometry())
    QTest.keyClick(window, Qt.Key.Key_H)
    last_button = window.recent_layout.itemAt(5).widget()
    window.pages.widget(0).ensureWidgetVisible(last_button)
    app.processEvents()
    viewport = window.pages.widget(0).viewport()
    assert viewport.rect().contains(last_button.mapTo(viewport, QPoint(0, 0)))


def test_summary_uses_scrollable_card_and_hides_inactive_photo_controls(app, window, shoot):
    open_photos(app, window, shoot, ("IMG_0001",))
    window.decide(True)
    wait(app, lambda: not window.busy)
    assert window.viewer.currentIndex() == 1
    assert window.end_card.width() <= 620 and window.end_card.isVisible()
    assert window.controls.isHidden() and window.photo_info.isHidden()
    card_bounds = window.end_card.rect().translated(window.end_card.mapTo(window.centralWidget(), QPoint(0, 0)))
    assert not card_bounds.intersects(window.toast.geometry())
    page = window.viewer.widget(1)
    page.ensureWidgetVisible(window.rejected_folder_button)
    app.processEvents()
    assert page.viewport().rect().contains(window.rejected_folder_button.mapTo(page.viewport(), QPoint(0, 0)))
    window.round2_button.click()
    assert window.controls.isVisible() and window.photo_info.isVisible()


@pytest.mark.parametrize("size", [(1024, 680), (1152, 768), (1440, 960)])
def test_camera_filename_is_shown_whole_with_an_edit_pick(app, window, shoot, size):
    Image.new("RGB", (120, 80), "#345").save(shoot / "IMG_0001.JPG")
    (shoot / "IMG_0001.CR3").write_bytes(b"generated raw")
    window.resize(*size)
    window.open_folder(shoot)
    wait(app, lambda: not window.busy and window.current is not None)
    app.processEvents()
    assert QLabel.text(window.filename) == "IMG_0001.JPG"
    window.decide(True)
    wait(app, lambda: not window.busy)
    window.set_mode("edit")
    window.toggle_edit()
    wait(app, lambda: not window.busy and window.edit_badge.isVisible())
    app.processEvents()
    assert QLabel.text(window.filename) == "IMG_0001.JPG" and window.frame_number.text() == "0001"


def test_the_photo_gets_the_room_and_extras_appear_only_when_asked(app, window, shoot):
    window.resize(1440, 900)
    open_photos(app, window, shoot)
    assert not window.filmstrip.isVisible() and not window.grid_open and not window.canvas.info.isVisible()
    assert not any(tool.isVisible() for tool in window.photo_tools)
    assert window.canvas.height() >= 760 and window.canvas.width() >= 1140


def test_all_photos_opens_on_g_marks_decisions_and_opens_a_photo(app, window, shoot):
    open_photos(app, window, shoot)
    window.toggle_filmstrip()
    window.decide(True)
    wait(app, lambda: not window.busy)
    states = {photo.key: photo.state for photo in window.session.all_photos()}
    QTest.keyClick(window, Qt.Key.Key_G)
    assert window.grid_open and window.controls.isHidden() and not window.filmstrip.isVisible()
    assert [photo.key for photo in window.grid.items] == list(states)
    wait(app, lambda: bool(window.grid.cache.cache))
    # Arrows only move the frame here: nothing is decided while the photo is not open.
    window.grid.index = 0
    QTest.keyClick(window, Qt.Key.Key_Right)
    QTest.keyClick(window, Qt.Key.Key_X)
    assert window.grid.index == 1 and {photo.key: photo.state for photo in window.session.all_photos()} == states
    chosen = window.grid.items[1].key
    QTest.keyClick(window, Qt.Key.Key_Return)
    assert not window.grid_open and window.current.key == chosen and window.controls.isVisible() and window.filmstrip.isVisible()
    window.grid_button.click()
    assert window.grid_open
    area = window.grid.cell_rect(0)
    QTest.mouseClick(window.grid.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, area.center())
    assert not window.grid_open and window.current.key == window.grid.items[0].key
    QTest.keyClick(window, Qt.Key.Key_G)
    QTest.keyClick(window, Qt.Key.Key_Escape)
    assert not window.grid_open and window.current.key == window.grid.items[0].key


def test_all_photos_scrolls_and_loads_only_what_is_on_screen(app, window, shoot):
    window.resize(1024, 680)
    open_photos(app, window, shoot, tuple(f"IMG_{index:04d}" for index in range(60)))
    window.toggle_grid()
    app.processEvents()
    grid = window.grid
    assert grid.verticalScrollBar().maximum() > 0 and len(grid.visible_range()) < 60
    grid.verticalScrollBar().setValue(grid.verticalScrollBar().maximum())
    assert grid.visible_range()[-1] == 59 and grid.viewport().rect().contains(grid.cell_rect(59))
