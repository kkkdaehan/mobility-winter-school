"""카드와 별개로 표시되는 단일 원형 실행 버튼."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QMenu, QPushButton


class FloatingButton(QPushButton):
    def __init__(self, owner):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAccessibleName("AI 비서 열기 또는 숨기기")
        self.setToolTip("AI 비서 · 클릭으로 열기 · 우클릭으로 종료")
        self.setFixedSize(56, 56)
        self.symbol = owner.windowIcon()
        self.clicked.connect(owner.toggle)
        self.menu_popup = QMenu(self)
        self.menu_popup.addAction("표시 / 숨기기", owner.toggle)
        self.menu_popup.addAction("종료", owner.quit_app)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(
            lambda p: self.menu_popup.exec(self.mapToGlobal(p)))
        QApplication.instance().primaryScreenChanged.connect(self.place)
        self.place()

    def place(self):
        screen = QApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry()
            self.move(area.left() + 18, area.bottom() - self.height() - 18)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#efeaff" if self.underMouse() else "#242338"))
        painter.drawEllipse(1, 1, 54, 54)
        self.symbol.paint(painter, 9, 9, 38, 38)
        painter.end()
