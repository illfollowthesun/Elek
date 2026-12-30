"""Neutral photo canvas, quiet overlays and a virtualized filmstrip."""

from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, QSize, Qt, QPropertyAnimation, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QAbstractScrollArea, QGraphicsOpacityEffect, QLabel, QSizePolicy, QToolTip, QWidget

from .images import ImageCache


class ElidedLabel(QLabel):
    """Keep long file/folder names from displacing the photo controls."""

    def __init__(self, text="", parent=None, mode=Qt.TextElideMode.ElideMiddle):
        super().__init__(parent)
        self._full_text = text
        self._mode = mode
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setText(text)

    def setText(self, text):
        self._full_text = text
        self.setToolTip(text)
        self._elide()

    def text(self):
        return self._full_text

    def _elide(self):
        super().setText(self.fontMetrics().elidedText(
            self._full_text, self._mode, max(0, self.contentsRect().width())))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()


class FadingOverlay(QLabel):
    def __init__(self, parent, fade_to=0.0):
        super().__init__(parent)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setStyleSheet("background: rgba(26,26,26,240); color: #dddddd; border: 1px solid #404040;"
                           "border-radius: 5px; padding: 6px 10px; font-size: 12px;")
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.fade_to = fade_to
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(1500)
        self.timer.timeout.connect(self.fade)
        self.animation = QPropertyAnimation(self.effect, b"opacity", self)
        self.animation.setDuration(180)
        self.hide()

    def reveal(self, text=None, auto_fade=True, duration=1500):
        if text is not None:
            self.setText(text)
        self.adjustSize()
        self.animation.stop()
        self.effect.setOpacity(1.0)
        self.show()
        self.raise_()
        if auto_fade:
            self.timer.start(duration)

    def fade(self):
        self.animation.setStartValue(self.effect.opacity())
        self.animation.setEndValue(self.fade_to)
        self.animation.start()

    def dismiss(self):
        self.timer.stop()
        self.animation.stop()
        self.hide()


class PhotoCanvas(QWidget):
    resized = Signal()
    activity = Signal()
    panned = Signal(object)
    stepped = Signal(int)  # click zones: -1 previous, +1 next
    zoom_requested = Signal()  # double-click

    def __init__(self):
        super().__init__()
        self.image = QImage()
        self.message = ""
        self.warning = False
        self.zoomed = False
        self.pan = QPointF()
        self._drag = None
        # The main viewer turns these on: the photo's left / right third steps back / forward.
        self.click_zones = False
        self.can_step = (False, False)
        self._hover = 0
        self.hud = FadingOverlay(self)
        self.info = FadingOverlay(self, fade_to=.25)
        self.help = FadingOverlay(self, fade_to=1.0)
        self.toast = FadingOverlay(self)
        self.setMouseTracking(True)
        self.setMinimumSize(240, 120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_zoom(self, enabled):
        self.zoomed = enabled
        self.pan = QPointF()
        self._drag = None
        self._hover = 0
        self.setCursor(Qt.CursorShape.OpenHandCursor if enabled else Qt.CursorShape.ArrowCursor)

    def zone_at(self, x):
        """-1 / +1 for the left / right third of the photo (and the margin beside it), else 0."""
        if not self.click_zones or self.zoomed or self.image.isNull():
            return 0
        photo = self.image_rect()
        if x < photo.left() + photo.width() / 3:
            return -1 if self.can_step[0] else 0
        if x > photo.right() - photo.width() / 3:
            return 1 if self.can_step[1] else 0
        return 0

    def _set_hover(self, zone):
        if zone != self._hover:
            self._hover = zone
            if not self.zoomed:
                self.setCursor(Qt.CursorShape.PointingHandCursor if zone else Qt.CursorShape.ArrowCursor)
            self.update()

    def _clamp_pan(self):
        ratio = self.devicePixelRatioF()
        x_limit = max(0, (self.image.width() / ratio - self.width()) / 2)
        y_limit = max(0, (self.image.height() / ratio - self.height()) / 2)
        self.pan = QPointF(min(x_limit, max(-x_limit, self.pan.x())),
                           min(y_limit, max(-y_limit, self.pan.y())))

    def image_rect(self):
        """The same display rectangle drives painting and image-corner overlays."""
        if self.image.isNull():
            return QRectF(self.rect().adjusted(16, 16, -16, -16))
        if self.zoomed:
            ratio = self.devicePixelRatioF()
            width, height = self.image.width() / ratio, self.image.height() / ratio
            return QRectF((self.width() - width) / 2 + self.pan.x(),
                          (self.height() - height) / 2 + self.pan.y(), width, height)
        area = self.rect().adjusted(16, 16, -16, -16)
        size = self.image.size().scaled(area.size(), Qt.AspectRatioMode.KeepAspectRatio)
        return QRectF(area.x() + (area.width() - size.width()) / 2,
                      area.y() + (area.height() - size.height()) / 2, size.width(), size.height())

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#1a1a1a"))
        if not self.image.isNull():
            if self.zoomed:
                self._clamp_pan()
                # 100% = one encoded photo pixel per physical display pixel.
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
            else:
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(self.image_rect(), self.image)
            if self._hover:
                self._paint_step_hint(painter)
        else:
            painter.setPen(QColor("#eba4a4" if self.warning else "#aaaaaa"))
            font = QFont("Segoe UI")
            font.setPixelSize(20)
            painter.setFont(font)
            wrap = Qt.TextFlag.TextWrapAnywhere if self.warning else Qt.TextFlag.TextWordWrap
            painter.drawText(self.rect().adjusted(30, 30, -30, -30),
                             Qt.AlignmentFlag.AlignCenter | wrap, self.message)

    def _paint_step_hint(self, painter):
        # a quiet chevron inside the hovered edge of the photo
        photo = self.image_rect()
        center = QPointF(photo.left() + 34 if self._hover < 0 else photo.right() - 34, photo.center().y())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(26, 26, 26, 170))
        painter.drawEllipse(center, 20, 20)
        painter.setPen(QPen(QColor("#dddddd"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        dx = -4 if self._hover < 0 else 4
        painter.drawLine(QPointF(center.x() - dx, center.y() - 8), QPointF(center.x() + dx, center.y()))
        painter.drawLine(QPointF(center.x() + dx, center.y()), QPointF(center.x() - dx, center.y() + 8))

    def position_overlays(self):
        visible = self.image_rect().intersected(QRectF(self.rect().adjusted(16, 16, -16, -16)))
        x, y = round(visible.left()) + 10, round(visible.top()) + 10
        self.hud.move(x, y)
        self.info.move(min(x, max(16, self.width() - self.info.width() - 16)), y + 48)
        if hasattr(self, "corner_label"):
            self.corner_label.move(x, y)
            self.corner_label.raise_()
        parent = self.help.parentWidget()
        self.help.move(max(12, (parent.width() - self.help.width()) // 2),
                       max(12, (parent.height() - self.help.height()) // 2))
        self.toast.move(max(12, (self.width() - self.toast.width()) // 2),
                        max(12, self.height() - self.toast.height() - 28))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.position_overlays()
        self.resized.emit()

    def mousePressEvent(self, event):
        if self.zoomed and event.button() == Qt.MouseButton.LeftButton:
            self._drag = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif event.button() == Qt.MouseButton.LeftButton and (zone := self.zone_at(event.position().x())):
            self.stepped.emit(zone)
        self.activity.emit()

    def mouseDoubleClickEvent(self, event):
        # Double-click = F: in the photo's middle third, or anywhere while zoomed. On the side
        # thirds the second click is just another step, as two single clicks would be.
        if (event.button() == Qt.MouseButton.LeftButton and self.click_zones and not self.image.isNull()
                and not self.zone_at(event.position().x())):
            self._drag = None
            self.zoom_requested.emit()
        else:
            self.mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.pan += event.position() - self._drag
            self._drag = event.position()
            self._clamp_pan()
            self.position_overlays()
            self.panned.emit(self.pan)
            self.update()
        else:
            self._set_hover(self.zone_at(event.position().x()))
        self.activity.emit()

    def leaveEvent(self, event):
        self._set_hover(0)
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag = None
        if self.zoomed:
            self.setCursor(Qt.CursorShape.OpenHandCursor)


def paint_mark(painter, state, rect, color, width=3.0):
    """A grease-pencil mark: a tick for kept, a cross for rejected."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    if state == "kept":
        painter.drawPolyline([QPointF(x + w * .12, y + h * .55), QPointF(x + w * .4, y + h * .85), QPointF(x + w * .9, y + h * .15)])
    elif state == "rejected":
        painter.drawLine(QPointF(x + w * .1, y + h * .12), QPointF(x + w * .9, y + h * .88))
        painter.drawLine(QPointF(x + w * .9, y + h * .12), QPointF(x + w * .1, y + h * .88))
    painter.restore()


def mark_icon(state, color):
    pixmap = QPixmap(36, 36)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    paint_mark(painter, state, QRectF(4, 4, 28, 28), color, 5)
    painter.end()
    return QIcon(pixmap)


def paint_photo(painter, cache, photo, area, edge):
    """One small photo with its decision: rejected ones fade under a cross, kept ones carry a tick."""
    image, error = cache.preview(photo.jpeg, area.size())
    target = QRectF(area)
    if not image.isNull():
        size = image.size().scaled(area.size(), Qt.AspectRatioMode.KeepAspectRatio)
        target = QRectF(area.x() + (area.width() - size.width()) / 2, area.y() + (area.height() - size.height()) / 2,
                        size.width(), size.height())
        painter.setOpacity(.45 if photo.state == "rejected" else 1)
        painter.drawImage(target, image)
        painter.setOpacity(1)
    elif error:
        painter.setPen(QColor("#eba4a4"))
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "Unreadable")
    if photo.state == "rejected":
        paint_mark(painter, "rejected", target.adjusted(6, 6, -6, -6), "#dc7a60")
    elif photo.state == "kept":
        corner = QRectF(target.right() - 27, target.bottom() - 25, 22, 20)
        painter.fillRect(corner.adjusted(-4, -3, 5, 5), QColor(20, 20, 20, 190))
        paint_mark(painter, "kept", corner, edge if edge.name() == "#b1a0d0" else "#ffffff")


class SieveStrip(QWidget):
    """The start screen's one picture: a strip of frames, most crossed out, a few kept."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(66)
        self.setAccessibleName("A film strip with most frames crossed out and a few kept")

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#101010"))
        states = "rkrrkrkrrrk-"
        gap, width = 7, (self.width() - 20 - 7 * 11) / 12
        for index, state in enumerate(states):
            frame = QRectF(10 + index * (width + gap), 9, width, 48)
            painter.fillRect(frame, QColor("#d8d8d8" if state == "k" else "#2b2b2b"))
            if state == "k":
                paint_mark(painter, "kept", QRectF(frame.center().x() - 13, frame.center().y() - 11, 26, 22), "#1a1a1a")
            elif state == "r":
                paint_mark(painter, "rejected", frame.adjusted(5, 4, -5, -4), "#dc7a60")


class Filmstrip(QAbstractScrollArea):
    activated = Signal(str)
    item_width = 132
    thumbnail_size = QSize(116, 74)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(120)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QAbstractScrollArea.Shape.NoFrame)
        self.items = ()
        self.current_key = None
        self.edits = set()
        self.cache = ImageCache(self, byte_limit=12 * 1024 * 1024)
        self.cache.decoded.connect(lambda _: self.viewport().update())
        self.horizontalScrollBar().valueChanged.connect(self.request_visible)
        self.hide()

    def set_items(self, items, current_key, edits):
        self.items, self.current_key, self.edits = items, current_key, set(edits)
        if self.isVisible():
            self._sync_scroll()

    def _sync_scroll(self):
        self.horizontalScrollBar().setRange(0, max(0, len(self.items) * self.item_width - self.viewport().width()))
        index = next((i for i, photo in enumerate(self.items) if photo.key == self.current_key), None)
        if index is not None:
            left, right = index * self.item_width, (index + 1) * self.item_width
            value = self.horizontalScrollBar().value()
            if left < value:
                self.horizontalScrollBar().setValue(left)
            elif right > value + self.viewport().width():
                self.horizontalScrollBar().setValue(right - self.viewport().width())
        self.request_visible()

    def edge_color(self, photo):
        if photo.key in self.edits:
            return QColor("#b1a0d0")
        return QColor({"kept": "#94b39a", "rejected": "#bc9292"}.get(photo.state, "#575757"))

    def visible_range(self):
        start = self.horizontalScrollBar().value() // self.item_width
        return range(start, min(len(self.items), start + self.viewport().width() // self.item_width + 2))

    def request_visible(self):
        if not self.isVisible():
            return
        paths = [self.items[index].jpeg for index in self.visible_range()]
        if paths:
            self.cache.show(paths[0], paths[1:], self.thumbnail_size)
        self.viewport().update()

    def paintEvent(self, event):
        painter = QPainter(self.viewport())
        painter.fillRect(self.viewport().rect(), QColor("#1a1a1a"))
        font = QFont("Segoe UI")
        font.setPixelSize(12)
        painter.setFont(font)
        offset = self.horizontalScrollBar().value()
        for index in self.visible_range():
            photo = self.items[index]
            x = index * self.item_width - offset + 4
            card = QRect(x, 2, self.item_width - 8, 104)
            if photo.key == self.current_key:
                painter.setPen(QPen(QColor("#d9ab52"), 3))
                painter.drawRoundedRect(card.adjusted(1, 1, -1, -1), 3, 3)
            paint_photo(painter, self.cache, photo, QRect(x + 4, 7, *self.thumbnail_size.toTuple()), self.edge_color(photo))
            painter.setPen(QColor("#bbbbbb"))
            name_rect = card.adjusted(5, 82, -5, -4)
            name = painter.fontMetrics().elidedText(photo.jpeg.name, Qt.TextElideMode.ElideMiddle, name_rect.width())
            painter.drawText(name_rect, Qt.AlignmentFlag.AlignCenter, name)

    def viewportEvent(self, event):
        if event.type() == QEvent.Type.ToolTip:
            index = (event.pos().x() + self.horizontalScrollBar().value()) // self.item_width
            if 0 <= index < len(self.items):
                photo = self.items[index]
                _, error = self.cache.preview(photo.jpeg, self.thumbnail_size)
                tooltip = f"{photo.jpeg.name}\nUnreadable: {error}" if error else photo.jpeg.name
                QToolTip.showText(event.globalPos(), tooltip, self.viewport())
                return True
        return super().viewportEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            index = int(event.position().x() + self.horizontalScrollBar().value()) // self.item_width
            if 0 <= index < len(self.items):
                self.activated.emit(self.items[index].key)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.horizontalScrollBar().setPageStep(self.viewport().width())
        self.horizontalScrollBar().setRange(0, max(0, len(self.items) * self.item_width - self.viewport().width()))
        self.request_visible()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_scroll()


class PhotoGrid(QAbstractScrollArea):
    """Every photo of the shoot on one page, only when asked for. A click or Enter opens one."""

    activated = Signal(str)
    cell = QSize(208, 172)
    thumbnail_size = QSize(192, 128)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QAbstractScrollArea.Shape.NoFrame)
        self.items = ()
        self.index = 0
        self.edits = set()
        self.cache = ImageCache(self, byte_limit=32 * 1024 * 1024)
        self.cache.decoded.connect(lambda _: self.viewport().update())
        self.verticalScrollBar().valueChanged.connect(self.request_visible)

    @property
    def columns(self):
        return max(1, self.viewport().width() // self.cell.width())

    def set_items(self, items, current_key, edits):
        self.items, self.edits = items, set(edits)
        self.index = next((i for i, photo in enumerate(items) if photo.key == current_key), 0)
        self._sync()

    def cell_rect(self, index):
        margin = (self.viewport().width() - self.columns * self.cell.width()) // 2
        row, column = divmod(index, self.columns)
        return QRect(margin + column * self.cell.width(), row * self.cell.height() - self.verticalScrollBar().value(),
                     self.cell.width(), self.cell.height())

    def _sync(self):
        rows = -(-len(self.items) // self.columns)
        bar = self.verticalScrollBar()
        bar.setSingleStep(self.cell.height() // 2)
        bar.setPageStep(self.viewport().height())
        bar.setRange(0, max(0, rows * self.cell.height() - self.viewport().height()))
        top = self.index // self.columns * self.cell.height()
        if top < bar.value():
            bar.setValue(top)
        elif top + self.cell.height() > bar.value() + self.viewport().height():
            bar.setValue(top + self.cell.height() - self.viewport().height())
        self.request_visible()

    def visible_range(self):
        first = self.verticalScrollBar().value() // self.cell.height() * self.columns
        shown = (self.viewport().height() // self.cell.height() + 2) * self.columns
        return range(first, min(len(self.items), first + shown))

    def request_visible(self):
        if self.isVisible():
            paths = [self.items[index].jpeg for index in self.visible_range()]
            if paths:
                self.cache.show(paths[0], paths[1:], self.thumbnail_size)
        self.viewport().update()

    def key(self, key):
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Up: -self.columns, Qt.Key.Key_Down: self.columns}.get(key)
        if step is not None and 0 <= self.index + step < len(self.items):
            self.index += step
            self._sync()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.items:
            self.activated.emit(self.items[self.index].key)

    def paintEvent(self, event):
        painter = QPainter(self.viewport())
        painter.fillRect(self.viewport().rect(), QColor("#1a1a1a"))
        font = QFont("Segoe UI")
        font.setPixelSize(12)
        painter.setFont(font)
        for index in self.visible_range():
            photo, cell = self.items[index], self.cell_rect(index)
            area = QRect(cell.x() + 8, cell.y() + 8, *self.thumbnail_size.toTuple())
            if index == self.index:
                painter.setPen(QPen(QColor("#d9ab52"), 3))
                painter.drawRoundedRect(area.adjusted(-4, -4, 4, 4), 3, 3)
            paint_photo(painter, self.cache, photo, area, QColor("#b1a0d0" if photo.key in self.edits else "#ffffff"))
            painter.setPen(QColor("#bbbbbb"))
            name = painter.fontMetrics().elidedText(photo.jpeg.name, Qt.TextElideMode.ElideMiddle, area.width())
            painter.drawText(QRect(area.x(), area.bottom() + 6, area.width(), 18), Qt.AlignmentFlag.AlignCenter, name)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            for index in self.visible_range():
                if self.cell_rect(index).contains(event.position().toPoint()):
                    self.activated.emit(self.items[index].key)
                    return

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync()
