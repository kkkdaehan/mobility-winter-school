"""창 위치와 크기만 저장한다. 화면 구성이 바뀌어도 카드를 작업 영역 안에 둔다."""
from PySide6.QtCore import QPoint, QSettings, QSize, Qt
from PySide6.QtWidgets import QApplication, QWidget


class Overlay(QWidget):
    def __init__(self, desktop):
        super().__init__()
        self.prefs = QSettings("MobilityWinterSchool", "DualAssistant") if desktop else None
        self.expanded = self.prefs.value("expanded", False, type=bool) if self.prefs else False
        self.drag_offset = None
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(670, 500)

    def fit_card(self, position=None):
        screen = QApplication.screenAt(position) if isinstance(position, QPoint) else self.screen()
        area = (screen or QApplication.primaryScreen()).availableGeometry()
        target = QSize(960, 780) if self.expanded else QSize(728, 592)
        self.resize(target.boundedTo(area.size()))
        self.expand_btn.setText("축소" if self.expanded else "확장")
        if not isinstance(position, QPoint):
            position = area.center() - self.rect().center()
        self.move_inside(position, area)

    def restore_position(self):
        position = self.prefs.value("position") if self.prefs else None
        self.fit_card(position)

    def remember_position(self):
        if self.prefs:
            self.prefs.setValue("position", self.pos())
            self.prefs.setValue("expanded", self.expanded)
            self.prefs.sync()

    def resize_card(self):
        self.expanded = not self.expanded
        self.fit_card(self.pos())
        self.remember_position()

    def move_inside(self, point, area):
        x = max(area.left(), min(point.x(), area.right() + 1 - self.width()))
        y = max(area.top(), min(point.y(), area.bottom() + 1 - self.height()))
        self.move(x, y)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 58:
            self.drag_offset = event.globalPosition().toPoint() - self.pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            point = event.globalPosition().toPoint()
            screen = QApplication.screenAt(point) or self.screen()
            self.move_inside(point - self.drag_offset, screen.availableGeometry())
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.drag_offset is not None:
            self.drag_offset = None
            self.remember_position()
        super().mouseReleaseEvent(event)

    def hideEvent(self, event):
        self.remember_position()
        super().hideEvent(event)
