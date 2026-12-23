"""Windows AI 비서 · 실습 01. 실행은 python app.py."""
import os
import sys
from pathlib import Path

from dotenv import set_key
from PySide6.QtCore import Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import (QColor, QDesktopServices, QIcon, QKeySequence, QLinearGradient,
                           QPainter, QPainterPath, QPixmap, QShortcut)
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMenu, QPushButton, QScrollArea, QStackedWidget, QSystemTrayIcon,
    QVBoxLayout, QWidget,
)

from gemini_client import Reply, UserError, ask, key_available

ROOT = Path(__file__).resolve().parent
CENTER = Qt.AlignmentFlag.AlignCenter
PLAIN = Qt.TextFormat.PlainText


def label(text, name=""):
    widget = QLabel()
    widget.setTextFormat(PLAIN)
    widget.setText(text)
    widget.setObjectName(name)
    return widget


def button(text, name, action=None):
    widget = QPushButton(text)
    widget.setObjectName(name)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if action:
        widget.clicked.connect(action)
    return widget


def star_icon():
    """두 개의 별을 같은 창과 트레이 아이콘에 사용한다."""
    canvas = QPixmap(192, 192)
    canvas.fill(Qt.GlobalColor.transparent)
    p = QPainter(canvas)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(3, 3)
    p.setPen(Qt.PenStyle.NoPen)
    gradient = QLinearGradient(6, 4, 53, 63)
    gradient.setColorAt(0, QColor("#83ebdc"))
    gradient.setColorAt(.53, QColor("#b6a7ff"))
    gradient.setColorAt(1, QColor("#8e7cf6"))
    p.setBrush(gradient)
    p.drawRoundedRect(1, 1, 62, 62, 19, 19)
    for x, y, r in [(28, 35, 20), (46, 17, 7)]:
        path = QPainterPath()
        path.moveTo(x, y - r)
        for dx, dy in [(r, 0), (0, r), (-r, 0), (0, -r)]:
            path.quadTo(x, y, x + dx, y + dy)
        p.fillPath(path, QColor("#191833"))
    p.end()
    return QIcon(canvas)


class Request(QThread):
    """작업 스레드는 네트워크 요청만 처리한다. 화면은 메인 스레드에서 갱신한다."""
    def __init__(self, question, test, parent):
        super().__init__(parent)
        self.question = question
        self.test = test
        self.reply: Reply | None = None
        self.error = ""

    def run(self):
        try:
            self.reply = ask(self.question, test=self.test)
        except UserError as exc:
            self.error = str(exc)
        except Exception:
            self.error = "요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요."


class KeyDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Gemini API 키 설정")
        self.setFixedWidth(450)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 22)
        layout.setSpacing(14)
        layout.addWidget(label("Gemini API 키", "brand"))
        info = label("키는 이 PC의 프로젝트 폴더 안에 있는 .env 파일에만 저장돼요. "
                     "질문을 전송하면 입력한 내용이 Google에 전달돼요.", "muted")
        info.setWordWrap(True)
        layout.addWidget(info)
        self.field = QLineEdit()
        self.field.setObjectName("secret")
        self.field.setEchoMode(QLineEdit.EchoMode.Password)
        self.field.setPlaceholderText("발급받은 API 키를 붙여넣으세요")
        layout.addWidget(self.field)
        self.hint = label("", "note")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        bottom = QHBoxLayout()
        issue = button("Google AI Studio ↗", "link", lambda: QDesktopServices.openUrl(
            QUrl("https://aistudio.google.com/apikey")))
        issue.setAutoDefault(False)
        bottom.addWidget(issue)
        bottom.addStretch()
        bottom.addWidget(button("취소", "", self.reject))
        save = button("저장", "primary", self.save)
        save.setDefault(True)
        bottom.addWidget(save)
        layout.addLayout(bottom)
        self.field.setFocus()

    def save(self):
        value = self.field.text().strip()
        if not value or not value.isascii() or not value.isprintable() or " " in value:
            self.hint.setText("공백 없이 API 키만 입력해 주세요.")
            return
        if os.environ.get("GEMINI_API_KEY", "").strip():
            self.hint.setText("현재 Windows 환경 변수의 키를 사용하고 있어요. 해당 설정을 확인해 주세요.")
            return
        try:
            saved, _, _ = set_key(str(ROOT / ".env"), "GEMINI_API_KEY", value)
            if not saved:
                raise OSError
        except (OSError, ValueError):
            self.hint.setText(".env 파일에 쓸 수 없어요. 폴더의 쓰기 권한을 확인해 주세요.")
            return
        self.field.clear()
        self.accept()


class MainWindow(QWidget):
    toggle_requested = Signal()

    def __init__(self, desktop=True):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("모빌리티 AI 비서")
        self.setWindowIcon(star_icon())
        self.resize(720, 560)
        self.setStyleSheet((ROOT / "style.qss").read_text(encoding="utf-8"))
        self.busy = self.quitting = False
        self.tray = self.hotkey = self.worker = None
        self.tabs = QButtonGroup(self)
        self.pages = QStackedWidget()
        frame = QFrame()
        frame.setObjectName("surface")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)
        body = QVBoxLayout(frame)
        body.setContentsMargins(24, 14, 24, 16)
        body.setSpacing(0)
        body.addLayout(self.header())
        body.addSpacing(10)
        self.pages.addWidget(self.chat_page())
        for text in ("문서 검색은 2일차에 활성화됩니다.", "대화 기록은 실습 04에서 활성화됩니다."):
            page = label(text, "muted")
            page.setAlignment(CENTER)
            self.pages.addWidget(page)
        body.addWidget(self.pages, 1)
        self.escape = QShortcut(QKeySequence("Esc"), self)
        self.escape.activated.connect(self.hide)
        self.toggle_requested.connect(self.toggle, Qt.ConnectionType.QueuedConnection)
        if desktop:
            self.setup_desktop()
        self.prompt_key()
        self.input.setFocus()

    def header(self):
        header = QHBoxLayout()
        header.setSpacing(8)
        icon = label("")
        icon.setPixmap(self.windowIcon().pixmap(30, 30))
        header.addWidget(icon)
        header.addWidget(label("AI 비서", "brand"))
        header.addSpacing(18)
        for index, name in enumerate(("대화", "문서", "기록")):
            tab = button(name, "tab")
            tab.setCheckable(True)
            tab.setChecked(index == 0)
            self.tabs.addButton(tab, index)
            header.addWidget(tab)
        self.tabs.idClicked.connect(self.pages.setCurrentIndex)
        header.addStretch()
        self.shortcut = label("Alt + Space", "keycap")
        self.shortcut.setToolTip("창 표시 및 숨기기")
        header.addWidget(self.shortcut)
        close = button("×", "close", self.close)
        close.setFixedSize(32, 32)
        close.setAccessibleName("창 닫기")
        close.setToolTip("창 숨기기 · 완전히 종료하려면 트레이 메뉴를 사용하세요")
        header.addWidget(close)
        return header

    def chat_page(self):
        page = QWidget()
        stack = QVBoxLayout(page)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(0)
        line = QFrame()
        line.setObjectName("line")
        line.setFixedHeight(1)
        stack.addWidget(line)
        row = QHBoxLayout()
        row.setContentsMargins(0, 14, 0, 6)
        a = button("A   Gemini", "agent")
        a.setCheckable(True)
        a.setChecked(True)
        a.clicked.connect(lambda: a.setChecked(True))
        b = button("B   Groq", "agent")
        b.setEnabled(False)
        b.setToolTip("실습 02에서 연결합니다.")
        row.addWidget(a)
        row.addSpacing(5)
        row.addWidget(b)
        row.addStretch()
        self.key_btn = button("키 설정", "link", self.configure)
        self.test_btn = button("연결 테스트", "", lambda: self.submit(True))
        row.addWidget(self.key_btn)
        row.addWidget(self.test_btn)
        stack.addLayout(row)
        self.content = QStackedWidget()
        self.content.addWidget(self.welcome())
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.messages = QWidget()
        self.feed = QVBoxLayout(self.messages)
        self.feed.setContentsMargins(0, 16, 12, 16)
        self.feed.setSpacing(8)
        self.feed.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.messages)
        self.content.addWidget(self.scroll)
        stack.addWidget(self.content, 1)
        composer = QFrame()
        composer.setObjectName("composer")
        bar = QHBoxLayout(composer)
        bar.setContentsMargins(10, 9, 9, 9)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Gemini에게 질문하기")
        self.input.setClearButtonEnabled(True)
        self.input.returnPressed.connect(self.submit)
        self.send_btn = button("전송   ↑", "primary", lambda: self.submit())
        self.send_btn.setEnabled(False)
        self.input.textChanged.connect(self.update_send)
        bar.addWidget(self.input, 1)
        bar.addWidget(self.send_btn)
        stack.addWidget(composer)
        stack.addSpacing(9)
        bottom = QHBoxLayout()
        self.status = label("", "status")
        self.status.setWordWrap(True)
        bottom.addWidget(self.status, 1)
        bottom.addWidget(label("Esc  숨기기", "note"))
        stack.addLayout(bottom)
        return page

    def welcome(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(12)
        layout.addStretch()
        logo = label("")
        logo.setPixmap(self.windowIcon().pixmap(56, 56))
        layout.addWidget(logo, 0, CENTER)
        layout.addWidget(label("무엇이 궁금한가요?", "title"), 0, CENTER)
        self.intro = label("", "muted")
        layout.addWidget(self.intro, 0, CENTER)
        layout.addSpacing(6)
        examples = QHBoxLayout()
        examples.addStretch()
        for caption, question in (
            ("API 쉽게 이해하기", "API가 무엇인지 일상적인 예를 들어 쉽게 설명해 줘."),
            ("자율주행 원리 알아보기", "자율주행차는 주변 물체를 어떻게 인식하는지 세 줄로 설명해 줘."),
        ):
            examples.addWidget(button(caption, "", lambda _, q=question: self.fill(q)))
        examples.addStretch()
        layout.addLayout(examples)
        layout.addStretch()
        return widget

    def fill(self, question):
        self.input.setText(question)
        self.input.setFocus()

    def notify(self, text, mode=""):
        self.status.setText(text)
        self.status.setProperty("mode", mode)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def prompt_key(self):
        if key_available():
            self.intro.setText("예시를 선택하거나 직접 질문을 입력하세요.")
            self.notify("Gemini  ·  키 설정됨")
        else:
            self.intro.setText("오른쪽 위 ‘키 설정’에서 Gemini API 키를 등록하세요.")
            self.notify("Gemini  ·  API 키가 필요해요.", "warn")

    def configure(self):
        dialog = KeyDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.prompt_key()
            self.notify("키를 저장했어요. 연결 테스트로 확인해 보세요.", "good")
        dialog.field.clear()
        dialog.deleteLater()

    def bubble(self, text, mine):
        self.content.setCurrentIndex(1)
        item = label(text, "question" if mine else "answer")
        item.setWordWrap(True)
        item.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        # 줄바꿈 전 너비를 정해야 Windows의 배율이 바뀌어도 마지막 줄이 잘리지 않는다.
        item.setParent(self.messages)
        item.ensurePolished()
        metrics = item.fontMetrics()
        width = min(520, max((metrics.horizontalAdvance(s) for s in text.splitlines()), default=0) + 40)
        item.setFixedWidth(width)
        item.setFixedHeight(max(item.heightForWidth(width) + 3, metrics.height() + 28))
        side = Qt.AlignmentFlag.AlignRight if mine else Qt.AlignmentFlag.AlignLeft
        self.feed.addWidget(item, 0, side)
        QTimer.singleShot(0, self, self.scroll_bottom)

    def scroll_bottom(self):
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def update_send(self):
        self.send_btn.setEnabled(bool(self.input.text().strip()) and not self.busy)

    def submit(self, test=False):
        question = self.input.text().strip()
        if self.busy or (not test and not question):
            return
        if not key_available():
            self.prompt_key()
            return
        if not test:
            self.bubble(question, True)
            self.input.clear()
        self.busy = True
        self.test_btn.setEnabled(False)
        self.key_btn.setEnabled(False)
        self.update_send()
        self.notify("연결 확인 중…" if test else "Gemini가 답변을 작성하고 있어요…")
        self.worker = Request(question, test, self)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    @Slot()
    def on_finished(self):
        job = self.worker
        self.worker = None
        self.busy = False
        job.deleteLater()
        if self.quitting:
            self.quit_app()
            return
        self.test_btn.setEnabled(True)
        self.key_btn.setEnabled(True)
        self.update_send()
        if job.error:
            self.notify(job.error, "warn")
            if not job.test and not self.input.text():
                self.input.setText(job.question)
        else:
            result = job.reply
            info = f"{result.model}  ·  {result.elapsed_ms:,} ms"
            if result.tokens is not None:
                info += f"  ·  {result.tokens:,} 토큰"
            if job.test:
                self.notify(f"연결 성공  ·  {info}", "good")
            else:
                self.bubble(result.text, False)
                self.feed.addWidget(label(info, "note"))
                self.notify("답변 완료", "good")
        self.input.setFocus()

    def setup_desktop(self):
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(self.windowIcon(), self)
            self.tray.setToolTip("모빌리티 AI 비서")
            menu = QMenu(self)
            menu.addAction("표시 / 숨기기", self.toggle)
            menu.addAction("종료", self.quit_app)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(self.tray_action)
            self.tray.show()
        try:
            import keyboard
            # Consuming Alt can interfere with Hangul IME switching and other
            # applications that use Alt-based input. Observe the chord only.
            self.hotkey = keyboard.add_hotkey("alt+space", self.toggle_requested.emit,
                                              suppress=False, trigger_on_release=True)
        except Exception:
            self.shortcut.setText("트레이로 열기" if self.tray else "단축키 없음")

    def tray_action(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle()

    def toggle(self):
        if self.quitting:
            return
        if self.isVisible():
            self.hide()
        else:
            self.showNormal()
            self.raise_()
            self.activateWindow()
            self.input.setFocus()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 70:
            self.windowHandle().startSystemMove()
        super().mousePressEvent(event)

    def closeEvent(self, event):
        if self.tray and not self.quitting:
            event.ignore()
            self.hide()
        elif self.busy:
            event.ignore()
            self.quit_app()
        else:
            event.accept()

    def quit_app(self):
        self.quitting = True
        self.hide()
        if self.busy:
            return  # 진행 중인 작업이 끝나면 on_finished에서 종료한다.
        if self.hotkey is not None:
            import keyboard
            keyboard.remove_hotkey(self.hotkey)
            self.hotkey = None
        if self.tray:
            self.tray.hide()
        QApplication.quit()


def main():
    qt = QApplication(sys.argv)
    qt.setApplicationName("모빌리티 AI 비서")
    window = MainWindow()
    qt.setQuitOnLastWindowClosed(window.tray is None)
    area = window.screen().availableGeometry()
    window.move(area.center() - window.rect().center())
    window.show()
    return qt.exec()


if __name__ == "__main__":
    sys.exit(main())
