"""Geometry and contrast assertions used at native Windows DPI and in pytest."""

from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QLabel, QPushButton


def contrast(first, second):
    def luminance(color):
        channels = [color.redF(), color.greenF(), color.blueF()]
        linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
        return sum(v * weight for v, weight in zip(linear, (.2126, .7152, .0722)))
    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + .05) / (dark + .05)


def check_header(window):
    buttons = (window.folders_button, window.open_button, window.settings_button, window.full_button, window.help_button)
    gaps = [second.x() - first.geometry().right() - 1 for first, second in zip(buttons, buttons[1:])]
    assert gaps == [24] * 4, gaps
    assert len({button.y() for button in buttons}) == 1
    for button in buttons:
        assert button.fontMetrics().horizontalAdvance(button.text()) <= button.width(), button.text()
    return {"menu_gaps": gaps, "menu_baselines_aligned": True}


def check_start(window):
    page = window.pages.widget(0)
    assert page.horizontalScrollBar().maximum() == 0 and window.sieve.isVisible() and not window.rounds.isVisible()
    assert window.start_button.height() < 60 and abs(window.start_import_button.height() - window.start_button.height()) <= 4
    return {**check_header(window), "content_width": window.welcome_content.width()}


def rail_rect(window, widget):
    """A control's rectangle in the coordinates of the column beside the photo."""
    return QRect(widget.mapTo(window.controls, QPoint(0, 0)), widget.size())


def check_gallery(window):
    assert window.controls.isAncestorOf(window.photo_info) and window.controls.width() == 228
    # The photo owns the rest of the window; every control stands whole in the column beside it, none over another.
    assert window.viewer.geometry().right() < window.controls.geometry().left()
    keeping = window.keep_button.isVisible()
    shown = [window.frame_number, window.filename, window.raw_badge, window.counter,
             *((window.reject_button, window.keep_button) if keeping else (window.mark_button, window.summary_button)),
             window.undo_button, window.previous_button, window.next_button, window.grid_button, window.more_tools]
    if window.edit_badge.isVisible():
        shown.append(window.edit_badge)
    areas = [rail_rect(window, item) for item in shown]
    for index, (item, area) in enumerate(zip(shown, areas)):
        assert item.isVisible() and window.controls.rect().contains(area), (item.text(), area)
        assert all(not area.intersects(other) for other in areas[index + 1:]), item.text()
        if isinstance(item, QPushButton):
            icon = item.iconSize().width() + 4 if not item.icon().isNull() else 0
            assert item.fontMetrics().horizontalAdvance(item.text()) + icon <= item.width() - 8, item.text()
    assert not any(tool.isVisible() for tool in window.photo_tools)
    assert window.filmstrip.isVisible() == window.strip_on
    progress_labels = [item for item in window.findChildren(QLabel)
                       if item.isVisible() and item.text().startswith(("Round 1 ·", "Round 2 ·"))]
    assert progress_labels == [window.counter], [item.text() for item in progress_labels]
    image = window.canvas.image_rect()
    assert image.left() >= 15.5 and image.top() >= 15.5
    assert image.right() <= window.canvas.width() - 15.5
    assert image.bottom() <= window.canvas.height() - 15.5
    assert abs(image.center().x() - window.canvas.width() / 2) <= 1
    assert abs(image.center().y() - window.canvas.height() / 2) <= 1
    if window.canvas.hud.isVisible():
        assert image.contains(window.canvas.hud.geometry().topLeft())
    ratios = []
    for button in (window.undo_button, window.previous_button, window.keep_button):
        enabled = button.isEnabled()
        button.setEnabled(False)
        palette = button.palette()
        fg = palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText)
        bg = palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button)
        if bg.alpha() == 0:
            bg = window.palette().color(QPalette.ColorRole.Window)
        value = contrast(fg, bg)
        button.setEnabled(enabled)
        assert value >= 4.5, (button.text(), fg.name(), bg.name(), value)
        ratios.append(round(value, 2))
    return {**check_header(window), "column_width": window.controls.width(),
            "single_counter": True, "disabled_contrast": ratios, "photo_height": window.canvas.height()}


def check_compare(dialog):
    assert len({button.height() for button in dialog.buttons}) == 1
    for first, second in zip(dialog.buttons, dialog.buttons[1:]):
        assert second.x() - first.geometry().right() - 1 == 12
    for button in dialog.buttons:
        assert button.fontMetrics().horizontalAdvance(button.text()) <= button.width() - 12, button.text()
    fill = []
    for index, (cell, pane) in enumerate(zip(dialog.cells, dialog.panes)):
        if not cell.isVisible():
            continue
        assert pane.image_rect().contains(pane.corner_label.geometry().topLeft())
        assert pane.corner_label.text().startswith(f"{index + 1}  ·  ")  # number · file name
        assert cell.frameWidth() == 2
        # 1.6: the image fits its pane with 16 px margins on the limiting side
        image = pane.image_rect()
        assert min(image.left(), image.top()) >= 15.5
        assert min(pane.width() - image.right(), pane.height() - image.bottom()) <= 16.5
        fill.append(round(image.width() * image.height() / (cell.width() * cell.height()), 2))
    assert sum(bool(cell.property("selected")) for cell in dialog.cells) == 1
    return {"selection_border": 2, "number_badges_on_images": True, "image_area_of_cell": fill,
            "button_height": dialog.buttons[0].height(), "button_gaps": 12}


def check_summary(window):
    assert window.controls.isHidden() and window.photo_info.isHidden()
    assert window.end_card.width() <= 620
    for label in window.end_card.findChildren(QLabel):
        if label.isVisible():
            assert label.fontMetrics().horizontalAdvance(label.text().split("\n")[0]) <= label.width()
    return {**check_header(window), "photo_controls_hidden": True, "summary_width": window.end_card.width()}


def check_keys(window):
    """First-launch arrow-key chooser: both cards whole, nothing clipped."""
    assert window.pages.currentWidget() is window.arrow_page
    cards = []
    for mode, card in window.arrow_cards.items():
        for item in card.findChildren(QLabel) + card.findChildren(QPushButton):
            text = item.text().split("\n")
            assert all(item.fontMetrics().horizontalAdvance(line) <= item.contentsRect().width() for line in text), item.text()
            assert card.rect().contains(item.geometry()), item.text()
        cards.append({"mode": mode, "height": card.height()})
    assert len({card["height"] for card in cards}) == 1, cards
    return {**check_header(window), "cards": cards}


def check_import(dialog):
    """Import dialog: resizable, ≥ 720 px, short card paths that fit, the folder name preview."""
    assert dialog.minimumWidth() >= 720 and dialog.isSizeGripEnabled()
    if dialog.running:
        assert not dialog.start_button.isEnabled() and not dialog.start_button.isDefault()
        assert dialog.cancel_button.isEnabled() and dialog.cancel_button.isDefault()
        assert dialog.cancel_button.objectName() == "primary"
    paths = {}
    for field in (dialog.source, dialog.destination):
        shown = field.shown_text()
        assert "…" not in shown[:3], shown  # never cut from the left
        assert field.fontMetrics().horizontalAdvance(shown) <= field.contentsRect().width(), shown
        assert field.toolTip() == field.text()
        paths[shown] = field.text()
    assert dialog.folder_preview.text().startswith("Creates  ")
    return {"paths": list(paths), "preview": dialog.folder_preview.text(), "status": dialog.status.text(),
            "width": dialog.width(), "copying": dialog.running,
            "import_enabled": dialog.start_button.isEnabled(),
            "cancel_primary": dialog.cancel_button.objectName() == "primary"}
