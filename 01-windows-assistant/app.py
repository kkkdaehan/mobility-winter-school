"""Windows AI 비서 · 실습 04. 실행은 python app.py."""
import os
import sys
from pathlib import Path
from zlib import crc32

from dotenv import set_key
from PySide6.QtCore import QEvent, QSize, QLockFile, QStandardPaths, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtGui import (QColor, QDesktopServices, QIcon, QKeySequence, QLinearGradient,
                           QPainter, QPainterPath, QPixmap, QShortcut)
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QSizePolicy, QFileDialog, QMessageBox, QProgressBar, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QLayout, QMenu, QPushButton, QScrollArea, QStackedWidget, QSystemTrayIcon,
    QVBoxLayout, QWidget,
)

from ui.chat_widget import AnswerCard, Bubble, segments, copy_button
from ui.floating_button import FloatingButton
from ui.overlay import Overlay
from services.history import DATABASE, ERRORS, History, completed_pair, title_for, now
from services.export import filename, transcript
from ui.history_panel import HistoryPanel
from agents.agent import profiles
from agents.router import route
from ui.profiles import ProfileDialog
from chat_text import display_answer
from gemini_client import NAMES, Reply, UserError, key_available, key_name, looks_like_key
from services.api_client import call_a as ask, call_b
from ui.icons import icon
from theme import COLORS, load_theme, save_theme, stylesheet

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
    gradient.setColorAt(0, QColor("#82c8ff"))
    gradient.setColorAt(.53, QColor("#4777ec"))
    gradient.setColorAt(1, QColor("#264bbc"))
    p.setBrush(gradient)
    p.drawRoundedRect(1, 1, 62, 62, 19, 19)
    for x, y, r in [(28, 35, 20), (46, 17, 7)]:
        path = QPainterPath()
        path.moveTo(x, y - r)
        for dx, dy in [(r, 0), (0, r), (-r, 0), (0, -r)]:
            path.quadTo(x, y, x + dx, y + dy)
        p.fillPath(path, QColor("#ffffff"))
    p.end()
    return QIcon(canvas)


class Request(QThread):
    """작업 스레드는 네트워크 요청만 처리한다. 화면은 메인 스레드에서 갱신한다."""
    partial = Signal(str)

    def __init__(self, assistant, question, test, parent):
        super().__init__(parent)
        self.route = route(assistant)
        self.assistant = assistant
        self.question = question
        self.test = test
        self.streaming = not test and parent.stream.isChecked()
        self.started_at = now()
        self.context = tuple(parent.turns) if not test else ()
        self.reply: Reply | None = None
        self.error = ""

    def run(self):
        try:
            call = ask if self.assistant == "A" else call_b
            options = {"history": self.context} if self.context else {}
            if self.streaming:
                options["on_delta"] = self.partial.emit
            self.reply = call(self.question, test=self.test, **options)
        except UserError as exc:
            self.error = str(exc)
        except Exception:
            self.error = "요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요."


class KeyDialog(QDialog):
    def __init__(self, parent, assistant="A"):
        super().__init__(parent)
        self.key_variable = key_name(assistant)
        name = NAMES[assistant]
        self.setWindowTitle(f"{name} API 키 설정")
        self.setFixedWidth(450)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 22)
        layout.setSpacing(14)
        layout.addWidget(label(f"비서 {assistant} · {name} API 키", "brand"))
        info = label("키는 이 PC의 프로젝트 폴더 안에 있는 .env 파일에만 저장돼요. "
                     f"질문을 보내면 현재 대화가 {name} 서비스에 전달돼요.", "muted")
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
        site, url = (("Google AI Studio", "https://aistudio.google.com/apikey") if assistant == "A"
                     else ("Groq Console", "https://console.groq.com/keys"))
        issue = button(site + " ↗", "link", lambda: QDesktopServices.openUrl(QUrl(url)))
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
        if os.environ.get(self.key_variable, "").strip():
            self.hint.setText("현재 Windows 환경 변수의 키를 사용하고 있어요. 해당 설정을 확인해 주세요.")
            return
        try:
            saved, _, _ = set_key(str(ROOT / ".env"), self.key_variable, value)
            if not saved:
                raise OSError
        except (OSError, ValueError):
            self.hint.setText(".env 파일에 쓸 수 없어요. 폴더의 쓰기 권한을 확인해 주세요.")
            return
        self.field.clear()
        self.accept()


class MainWindow(Overlay):
    toggle_requested = Signal()

    def __init__(self, desktop=True):
        super().__init__(desktop)
        self.orb = self.draft = None
        self.setWindowTitle("모빌리티 AI 비서")
        self.setWindowIcon(star_icon())
        self.theme = load_theme()
        self.settings_dialog = None
        self.turns, self.cid, self.chat_title = [], None, ""
        self.unsaved = False
        try:
            self.history = History(DATABASE if desktop else ":memory:")
        except ERRORS:
            self.history = None
        self.dark_action = None
        self.busy = self.quitting = False
        self.selected = "A"
        self.available = {}
        self.agents, self.checks, self.states = {}, {}, {}
        self.tray = self.hotkey = self.worker = None
        self.tabs = QButtonGroup(self)
        self.pages = QStackedWidget()
        frame = QFrame()
        frame.setObjectName("surface")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)
        body = QVBoxLayout(frame)
        body.setContentsMargins(16, 13, 16, 9)
        body.setSpacing(0)
        body.addLayout(self.header())
        body.addSpacing(10)
        self.pages.addWidget(self.chat_page())
        page = label("문서 검색은 2일차에 활성화됩니다.", "muted")
        page.setAlignment(CENTER)
        self.pages.addWidget(page)
        self.tabs.button(1).setEnabled(False)
        self.tabs.button(1).setToolTip("2일차 문서 검색")
        self.records = HistoryPanel(self)
        self.pages.addWidget(self.records)
        body.addWidget(self.pages, 1)
        self.escape = QShortcut(QKeySequence("Esc"), self)
        self.escape.activated.connect(self.hide)
        self.toggle_requested.connect(self.toggle, Qt.ConnectionType.QueuedConnection)
        self.apply_theme()
        self.restore_position()
        self.keys_pending = desktop
        if desktop:
            self.setup_desktop()
            # 바로가기로 창을 표시하는 단계에서는 인증 파일을 열지 않는다.
            self.available = {code: True for code in NAMES}
            for code in NAMES:
                self.set_state(code, "연결 미확인")
            self.select_agent(self.selected)
            for control in (self.input, *self.agents.values(), *self.checks.values(),
                            self.settings_btn, *self.quick):
                control.installEventFilter(self)
        else:
            self.prompt_key()
        if self.history is None:
            self.notify("기록 파일을 열지 못했어요. 현재 대화는 메모리에만 유지돼요.", "warn")
        self.input.setFocus()

    def change_page(self, index):
        if index == 2:
            self.records.refresh()
        self.pages.setCurrentIndex(index)
        if index == 0:
            self.input.setFocus()

    def load_chat(self, cid, title, turns):
        if self.busy:
            return
        if self.unsaved and QMessageBox.question(
            self, "미저장 대화", "저장되지 않은 문답을 버리고 전환할까요?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        self.cid, self.chat_title, self.turns = cid, title, turns
        self.unsaved = False
        self.input.clear()
        self.retry_btn.hide()
        self.tabs.button(0).setChecked(True)
        self.change_page(0)
        self.render_chat()
        code = turns[-1]["assistant"].upper() if turns else self.selected
        self.select_agent(code if self.available.get(code) else self.selected)
        if turns and self.selected.lower() == turns[-1]["assistant"]:
            self.notify("기록을 불러왔어요.", "good")

    def new_chat(self):
        self.load_chat(None, "", [])

    def export_chat(self):
        if not self.turns:
            return
        base = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        target, kind = QFileDialog.getSaveFileName(
            self, "현재 대화 저장", str(base / filename(self.chat_title)),
            "Markdown (*.md);;텍스트 (*.txt)")
        if not target:
            return
        path = Path(target)
        if path.suffix.lower() not in (".md", ".txt"):
            path = Path(target + (".txt" if "*.txt" in kind else ".md"))
            if path.exists():
                self.notify("같은 이름의 파일이 있어요. 다른 이름을 선택해 주세요.", "warn")
                return
        try:
            if path.resolve().is_relative_to(ROOT):
                self.notify("대화 보호를 위해 프로젝트 바깥에 저장해 주세요.", "warn")
                return
            path.write_text(transcript(self.chat_title, self.turns, path.suffix.lower() == ".md"),
                            encoding="utf-8")
            self.notify("현재 대화를 저장했어요.", "good")
        except OSError:
            self.notify("파일을 저장할 수 없어요. 위치를 확인해 주세요.", "warn")

    def render_chat(self):
        while self.feed.count():
            widget = self.feed.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self.content.setCurrentIndex(0)
        for turn in self.turns:
            if turn["role"] == "user":
                self.bubble(turn["content"], True)
            else:
                self.show_answer(turn)

    def show_answer(self, turn):
        card = AnswerCard(turn, self.messages)
        for code_block, body in segments(turn["content"]):
            if code_block:
                card.body.addWidget(copy_button(body), 0, Qt.AlignmentFlag.AlignLeft)
            self.bubble(body, False, code_block, card)
        card.fit(self.scroll.viewport().width())
        self.feed.addWidget(card, 0, Qt.AlignmentFlag.AlignLeft)
        QTimer.singleShot(0, self, self.scroll_bottom)

    def save_reply(self, job, result):
        if not self.turns:
            self.chat_title = title_for(job.question)
        self.turns.extend(completed_pair(job.question, job.assistant, job.route, result, job.started_at))
        self.show_answer(self.turns[-1])
        self.unsaved = True
        if self.history is not None:
            try:
                self.cid = self.history.save(self.cid, self.turns)
                self.unsaved = False
            except ERRORS:
                pass
        if self.unsaved:
            self.notify("기록 저장 실패 · 닫기 전에 대화를 내보내세요.", "warn")
        else:
            self.notify("")

    def retry(self):
        test, code = self.retry_target
        if not test:
            self.select_agent(code)
        self.submit(test, code)

    def header(self):
        header = QHBoxLayout()
        header.setSpacing(2)
        brand = label("Dual AI", "brand")
        brand.setToolTip("상단을 드래그해서 이동")
        mark = label("")
        mark.setPixmap(self.windowIcon().pixmap(23, 23))
        header.addWidget(mark)
        header.addSpacing(4)
        header.addWidget(brand)
        header.addSpacing(10)

        def segment():
            box = QFrame()
            box.setObjectName("segment")
            row = QHBoxLayout(box)
            row.setContentsMargins(3, 3, 3, 3)
            row.setSpacing(1)
            header.addWidget(box)
            return row

        choices = segment()
        for code, name in NAMES.items():
            agent = button(f"비서 {code}", "agent", lambda _, c=code: self.select_agent(c))
            agent.setCheckable(True)
            agent.setToolTip(f"{name} 선택")
            agent.setAccessibleName(f"비서 {code} · {name}")
            self.agents[code] = agent
            choices.addWidget(agent)
        header.addSpacing(4)
        tabs = segment()
        for index, name in enumerate(("대화", "문서", "기록")):
            tab = button(name, "tab")
            tab.setCheckable(True)
            tab.setChecked(index == 0)
            self.tabs.addButton(tab, index)
            tabs.addWidget(tab)
        self.tabs.idClicked.connect(self.change_page)
        header.addStretch()

        def tool(title, action=None):
            btn = button("", "tool", action)
            btn.setAccessibleName(title)
            btn.setToolTip(title)
            btn.setFixedSize(32, 32)
            btn.setIconSize(QSize(18, 18))
            header.addWidget(btn)
            return btn

        self.theme_btn = tool("테마", self.switch_theme)
        self.settings_btn = tool("비서 프로필 설정", self.edit_profiles)
        self.more_btn = tool("더보기")
        menu = QMenu(self.more_btn)
        self.stream = menu.addAction("스트리밍")
        self.stream.setCheckable(True)
        self.export_btn = menu.addAction("대화 내보내기…", self.export_chat)
        menu.addSeparator()
        self.key_btn = menu.addMenu("API 키 설정")
        for code, name in NAMES.items():
            self.key_btn.addAction(f"{code}   {name}", lambda checked=False, c=code: self.configure(c))
        self.more_btn.setMenu(menu)
        self.expand_btn = tool("확장", self.resize_card)
        self.close_btn = tool("숨기기 · Esc", self.close)
        return header

    def refresh_icons(self):
        dark = self.theme == "dark"
        color = COLORS["muted"][0 if dark else 1]
        accent = COLORS["accent"][0 if dark else 1]
        for btn, name in ((self.theme_btn, "sun" if dark else "moon"),
                          (self.settings_btn, "gear"), (self.more_btn, "more"),
                          (self.expand_btn, "shrink" if self.expanded else "expand"),
                          (self.close_btn, "close")):
            btn.setIcon(icon(name, color))
        for btn, title in ((self.theme_btn, "라이트 모드" if dark else "다크 모드"),
                           (self.expand_btn, "축소" if self.expanded else "확장")):
            btn.setToolTip(title)
            btn.setAccessibleName(title)
        for btn, name in zip(self.quick, ("code", "api", "car")):
            btn.setIcon(icon(name, accent))
        self.new_btn.setIcon(icon("plus", accent))

    def edit_profiles(self):
        try:
            data = profiles()
        except UserError as exc:
            self.notify(str(exc), "warn")
            return
        dialog = ProfileDialog(self, data)
        self.settings_dialog = dialog
        dialog.exec()
        self.settings_dialog = None
        dialog.deleteLater()

    def apply_theme(self):
        dark = self.theme == "dark"
        self.refresh_icons()
        if self.dark_action is not None:
            self.dark_action.setChecked(dark)
        self.setStyleSheet(stylesheet(self.theme))

    def switch_theme(self):
        self.theme = "light" if self.theme == "dark" else "dark"
        self.apply_theme()
        try:
            save_theme(self.theme)
        except (OSError, ValueError):
            self.notify("테마를 적용했지만 저장하지 못했어요. 설정 파일을 확인해 주세요.", "warn")

    def chat_page(self):
        page = QWidget()
        stack = QVBoxLayout(page)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(0)
        line = QFrame()
        line.setObjectName("line")
        line.setFixedHeight(1)
        stack.addWidget(line)
        self.content = QStackedWidget()
        self.content.addWidget(self.welcome())
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.messages = QWidget()
        self.feed = QVBoxLayout(self.messages)
        self.feed.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.feed.setContentsMargins(0, 16, 12, 16)
        self.feed.setSpacing(8)
        self.feed.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.messages)
        self.scroll.viewport().installEventFilter(self)
        self.content.addWidget(self.scroll)
        stack.addWidget(self.content, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(3)
        self.progress.hide()
        stack.addWidget(self.progress)
        stack.addSpacing(9)
        examples = QHBoxLayout()
        examples.setSpacing(8)
        self.quick = []
        for caption, question in (
            ("코드 예시", "두 수의 합을 구하는 파이썬 함수를 코드 블록으로 보여 줘."),
            ("API 개념", "API가 무엇인지 일상적인 예를 들어 쉽게 설명해 줘."),
            ("자율주행 원리", "자율주행차는 주변 물체를 어떻게 인식하는지 세 줄로 설명해 줘."),
        ):
            chip = button(caption, "quick", lambda _, q=question: self.fill(q))
            chip.setToolTip(question)
            self.quick.append(chip)
            examples.addWidget(chip, 1)
        stack.addLayout(examples)
        stack.addSpacing(9)
        composer = QFrame()
        composer.setObjectName("composer")
        bar = QHBoxLayout(composer)
        bar.setContentsMargins(8, 6, 6, 6)
        self.input = QLineEdit()
        self.input.setAccessibleName("비서에게 보낼 질문")
        self.input.setClearButtonEnabled(True)
        self.input.returnPressed.connect(lambda: self.submit())
        self.send_btn = button("전송", "primary", lambda: self.submit())
        self.send_btn.setToolTip("Enter로 전송 · 현재 대화가 선택한 서비스에 전달돼요.")
        self.send_btn.setEnabled(False)
        self.input.textChanged.connect(self.update_send)
        bar.addWidget(self.input, 1)
        bar.addWidget(self.send_btn)
        stack.addWidget(composer)

        self.notice = QWidget()
        bottom = QHBoxLayout(self.notice)
        bottom.setContentsMargins(4, 6, 0, 0)
        self.status = label("", "status")
        self.status.setWordWrap(True)
        bottom.addWidget(self.status, 1)
        self.retry_btn = button("다시 시도", "link", self.retry)
        self.retry_btn.hide()
        self.input.textEdited.connect(self.retry_btn.hide)
        bottom.addWidget(self.retry_btn)
        stack.addWidget(self.notice)
        self.notice.hide()
        self.notice_timer = QTimer(self)
        self.notice_timer.setSingleShot(True)
        self.notice_timer.timeout.connect(self.notice.hide)

        row = QHBoxLayout()
        row.setSpacing(6)
        row.setContentsMargins(2, 6, 0, 0)
        self.shortcut = label("Alt + Space", "keycap")
        self.shortcut.setToolTip("창 열기 · Esc로 숨기기 · 트레이에서 종료")
        row.addWidget(self.shortcut)
        row.addStretch()
        for code, name in NAMES.items():
            check = button(f"{name} 테스트", "check", lambda checked=False, c=code: self.submit(True, c))
            self.checks[code] = check
            self.states[code] = label("", "connection")
            row.addWidget(self.states[code])
            row.addWidget(check)
            row.addSpacing(6)
        self.test_btn = self.checks["A"]
        row.addStretch()
        self.new_btn = button("새 대화", "link", self.new_chat)
        self.new_btn.setAccessibleName("새 대화")
        row.addWidget(self.new_btn)
        stack.addLayout(row)
        return page

    def welcome(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addStretch()
        logo = label("")
        logo.setPixmap(self.windowIcon().pixmap(46, 46))
        layout.addWidget(logo, 0, CENTER)
        self.title = label("무엇이 궁금한가요?", "title")
        self.title.setAlignment(CENTER)
        self.title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.title)
        layout.addStretch()
        return widget

    def fill(self, question):
        self.retry_btn.hide()
        self.input.setText(question)
        self.input.setFocus()

    def notify(self, text, mode=""):
        self.notice_timer.stop()
        self.notice.setVisible(bool(text))
        if mode == "good":
            self.notice_timer.start(3200)
        self.status.setText(text)
        self.status.setProperty("mode", mode)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def set_state(self, code, text, mode=""):
        widget = self.states[code]
        widget.setText("●")
        widget.setAccessibleName(text)
        widget.setToolTip(text)
        check = self.checks[code]
        check.setToolTip(f"비서 {code} · {text} · 클릭하여 연결 테스트")
        check.setAccessibleName(f"비서 {code} · {text} · 연결 테스트")
        name = NAMES[code]
        if mode == "good":
            check.setText(f"{name} 연결됨")
        elif mode == "warn":
            check.setText(f"{name} 키 없음" if "키 없음" in text else f"{name} 재시도")
        else:
            check.setText(f"{name} 테스트")
        widget.setProperty("mode", mode)
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def prompt_key(self, changed=None):
        if self.keys_pending:
            self.keys_pending = False
            self.available.clear()
        for code in NAMES:
            exists = key_available(code)
            if code == changed or self.available.get(code) != exists:
                if exists:
                    self.set_state(code, "키 등록됨 · 연결 미확인")
                else:
                    self.set_state(code, "키 없음 · 키 설정에서 등록", "warn")
            self.available[code] = exists
        if not self.available[self.selected]:
            self.selected = next((c for c in NAMES if self.available[c]), "A")
        self.select_agent(self.selected)

    def select_agent(self, code):
        self.retry_btn.hide()
        self.selected = code
        if self.pages.currentIndex() != 0:
            self.tabs.button(0).setChecked(True)
            self.change_page(0)
        ready = self.available[code]
        try:
            profile = profiles()[code]
            role = (profile["name"][:10] + " · " + profile["role"][:16]).replace("\n", " ")
        except UserError:
            role = "프로필 파일 확인 필요"
        for c, btn in self.agents.items():
            btn.setChecked(c == code and ready)
        self.update_controls()
        if ready:
            self.input.setPlaceholderText(f"{NAMES[code]}에게 질문하기")
            self.input.setToolTip(f"{role} · Enter로 전송")
            if self.turns and self.turns[-1]["assistant"] != code.lower():
                self.notify(f"이전 문답도 {NAMES[code]}에 전달돼요. 분리하려면 새 대화를 시작하세요.")
            else:
                self.notify("")
        else:
            self.input.setPlaceholderText("API 키를 등록해 주세요")
            self.notify("더보기(…)에서 API 키를 설정하세요.", "warn")
        self.input.setFocus()

    def update_controls(self):
        for code, exists in self.available.items():
            self.agents[code].setEnabled(exists and not self.busy)
            self.checks[code].setEnabled(exists and not self.busy)
        for chip in self.quick:
            chip.setEnabled(not self.busy)
        self.stream.setEnabled(not self.busy)
        self.progress.setVisible(self.busy)
        self.input.setEnabled(not self.busy)
        self.tabs.button(2).setEnabled(not self.busy)
        self.export_btn.setEnabled(bool(self.turns) and not self.busy)
        self.new_btn.setEnabled(not self.busy)
        self.settings_btn.setEnabled(not self.busy)
        self.key_btn.menuAction().setEnabled(not self.busy)
        self.update_send()

    def configure(self, code):
        dialog = KeyDialog(self, code)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.prompt_key(changed=code)
            self.notify(f"{NAMES[code]} 키를 저장했어요. 하단에서 연결을 테스트하세요.", "good")
        dialog.field.clear()
        dialog.deleteLater()

    def bubble(self, text, mine, code_block=False, card=None):
        self.content.setCurrentIndex(1)
        preview, full = (text, text) if mine or code_block else display_answer(text)
        container = card.body if card else self.feed
        item = Bubble(preview, mine, card or self.messages)
        if code_block:
            item.setObjectName("code")
        if card:
            card.bubbles.append(item)
        else:
            item.fit(self.scroll.viewport().width())
        side = Qt.AlignmentFlag.AlignRight if mine else Qt.AlignmentFlag.AlignLeft
        container.addWidget(item, 0, side)
        if preview != full:
            more = button("전체 답변 보기", "expandReply")
            more.setCheckable(True)

            def expand(checked):
                item.source = full if checked else preview
                if card:
                    card.fit(self.scroll.viewport().width())
                else:
                    item.fit(self.scroll.viewport().width())
                more.setText("답변 접기" if checked else "전체 답변 보기")
                self.feed.activate()
                self.scroll.verticalScrollBar().setValue((card or item).y())

            more.toggled.connect(expand)
            container.addWidget(more, 0, Qt.AlignmentFlag.AlignLeft)
        QTimer.singleShot(0, self, self.scroll_bottom)

    def eventFilter(self, watched, event):
        if (event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress)
                and getattr(self, "keys_pending", False) and watched is not self.scroll.viewport()):
            self.prompt_key()
            if not watched.isEnabled():
                return True
        if event.type() == QEvent.Type.Resize and watched is self.scroll.viewport():
            width = event.size().width()
            if width != event.oldSize().width() and width > 0:
                bar = self.scroll.verticalScrollBar()
                at_bottom = bar.value() == bar.maximum()
                for i in range(self.feed.count()):
                    item = self.feed.itemAt(i).widget()
                    if isinstance(item, (Bubble, AnswerCard)):
                        item.fit(width)
                if at_bottom:
                    QTimer.singleShot(0, self, self.scroll_bottom)
        return super().eventFilter(watched, event)

    def scroll_bottom(self):
        self.feed.activate()
        self.messages.adjustSize()
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def update_send(self):
        ready = self.available.get(self.selected, False)
        self.send_btn.setEnabled(ready and bool(self.input.text().strip()) and not self.busy)

    def submit(self, test=False, target=None):
        if self.keys_pending:
            self.prompt_key()
        question = "" if test else self.input.text().strip()
        if self.busy or (not test and not question):
            return
        if not test and looks_like_key(question):
            self.input.clear()
            self.notify("API 키로 보이는 입력을 지웠어요. 키는 키 설정에서만 등록하세요.", "warn")
            return
        # 연결 테스트는 선택을 바꾸거나 입력 중인 질문을 전송하지 않는다.
        code = target if test and target is not None else self.selected
        if not key_available(code):
            self.prompt_key()
            self.notify(f"비서 {code}의 키가 없어요. 키 설정을 확인해 주세요.", "warn")
            return
        self.retry_btn.hide()
        if not test:
            self.bubble(question, True)
            self.input.clear()
        self.busy = True
        self.update_controls()
        self.set_state(code, "연결 확인 중…" if test else "답변 작성 중…")
        message = "연결 확인 중…" if test else "답변을 작성하고 있어요…"
        self.notify(f"{NAMES[code]}  ·  {message}")
        self.worker = Request(code, question, test, self)
        self.worker.partial.connect(self.on_partial)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    @Slot(str)
    def on_partial(self, text):
        if not text or self.sender() is not self.worker or self.quitting:
            return
        if self.draft is None:
            self.draft = Bubble("", False, self.messages)
            self.feed.addWidget(self.draft, 0, Qt.AlignmentFlag.AlignLeft)
        self.draft.source = text
        self.draft.fit(self.scroll.viewport().width())
        self.scroll_bottom()

    @Slot()
    def on_finished(self):
        if self.draft is not None:
            self.feed.removeWidget(self.draft)
            self.draft.hide()
            self.draft.deleteLater()
            self.draft = None
        job = self.worker
        if self.quitting:
            job.wait()
        self.worker = None
        self.busy = False
        job.deleteLater()
        code = job.assistant
        if job.error:
            if not job.test:
                self.render_chat()
            self.prompt_key()
            self.retry_target = (job.test, code)
            self.retry_btn.setVisible(self.available[code])
            if self.available[code]:
                self.set_state(code, "연결 테스트 실패" if job.test else "요청 실패", "warn")
                self.states[code].setToolTip(job.error)
            self.notify(f"{NAMES[code]}  ·  {job.error}", "warn")
            if not job.test and not self.input.text():
                self.input.setText(job.question)
        else:
            result = job.reply
            info = f"비서 {code}  ·  {job.route}  ·  {result.provider}  ·  {result.model}  ·  {result.latency_ms:,} ms"
            if result.usage is not None:
                info += f"  ·  {result.usage:,} 토큰"
            else:
                info += "  ·  토큰 정보 없음"
            self.set_state(code, f"연결됨  ·  {result.model}  ·  {result.latency_ms:,} ms", "good")
            self.states[code].setToolTip(info)
            if job.test:
                self.notify(f"{NAMES[code]} 연결 성공  ·  {result.model}  ·  {result.latency_ms:,} ms", "good")
            else:
                self.save_reply(job, result)
        self.update_controls()
        if self.quitting:
            self.quit_app()
            return
        if self.settings_dialog and job.test:
            self.settings_dialog.finished_check(code, self.status.text())
        self.input.setFocus()

    def setup_desktop(self):
        self.orb = FloatingButton(self)
        self.orb.show()
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(self.windowIcon(), self)
            self.tray.setToolTip("모빌리티 AI 비서")
            menu = QMenu(self)
            menu.addAction("표시 / 숨기기", self.toggle)
            self.dark_action = menu.addAction("다크 모드")
            self.dark_action.setCheckable(True)
            self.dark_action.setChecked(self.theme == "dark")
            self.dark_action.triggered.connect(self.switch_theme)
            menu.addSeparator()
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
        if self.quitting or QApplication.activeModalWidget() is not None:
            return
        if self.isVisible():
            self.hide()
        else:
            self.bring_forward()

    @Slot()
    def bring_forward(self):
        """바로가기를 다시 누르면 보이는 창도 숨기지 않고 앞으로 가져온다."""
        if self.quitting:
            return
        dialog = QApplication.activeModalWidget()
        if dialog:
            dialog.raise_()
            dialog.activateWindow()
            return
        self.fit_card(self.pos())
        self.showNormal()
        self.raise_()
        self.activateWindow()
        if self.pages.currentIndex() == 0:
            self.input.setFocus()
        else:
            self.records.search.setFocus()

    def closeEvent(self, event):
        if (self.tray or self.orb) and not self.quitting:
            event.ignore()
            self.hide()
        elif self.busy:
            event.ignore()
            self.quit_app()
        else:
            event.accept()

    def quit_app(self):
        if self.unsaved and QMessageBox.question(
            self, "미저장 대화", "기록 저장에 실패했어요. 내보내지 않고 종료할까요?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            self.quitting = False
            self.show()
            return
        self.quitting = True
        if self.busy:
            self.worker.requestInterruption()
            self.worker.quit()
            self.notify("현재 요청이 끝나면 종료해요.")
            return
        if self.orb:
            self.orb.hide()
        self.hide()
        if self.hotkey is not None:
            try:
                import keyboard
                keyboard.remove_hotkey(self.hotkey)
            except Exception:
                # 단축키가 이미 해제된 경우에도 트레이와 앱을 정리한다.
                pass
            self.hotkey = None
        try:
            if self.history:
                self.history.close()
        finally:
            if self.tray:
                self.tray.hide()
            QApplication.quit()


def request_activation(name, lock):
    # 다른 프로세스의 창이 포커스를 받을 수 있게 기존 앱에만 권한을 넘긴다.
    if sys.platform == "win32":
        import ctypes
        pid, _, _ = lock.getLockInfo()
        if pid > 0:
            ctypes.windll.user32.AllowSetForegroundWindow(pid)
    socket = QLocalSocket()
    for _ in range(20):
        socket.connectToServer(name)
        if socket.waitForConnected(100):
            return socket.waitForReadyRead(3000) and bytes(socket.readAll()) == b"shown"
        socket.abort()
        QThread.msleep(50)
    return False


def main():
    qt = QApplication(sys.argv)
    qt.setApplicationName("모빌리티 AI 비서")
    lock = QLockFile(str(ROOT / ".assistant.lock"))
    name = f"DualAssistant-{crc32(os.fsencode(os.path.normcase(ROOT))):08x}"
    if not lock.tryLock(0):
        if lock.error() == QLockFile.LockError.LockFailedError:
            if request_activation(name, lock):
                return 0
            reason = "실행 중인 비서가 응답하지 않아요. 트레이에서 종료한 뒤 다시 열어 주세요."
        else:
            reason = "프로젝트 폴더에 실행 잠금 파일을 만들 수 없어요. 쓰기 권한을 확인해 주세요."
        QMessageBox.warning(None, "AI 비서", reason)
        return 1

    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    if not server.listen(name):
        QMessageBox.warning(None, "AI 비서", "창 호출 기능을 시작하지 못했어요. 다시 실행해 주세요.")
        return 1

    window = MainWindow()

    def activate():
        while server.hasPendingConnections():
            peer = server.nextPendingConnection()
            window.bring_forward()
            peer.write(b"shown")
            peer.flush()
            peer.disconnectFromServer()
            peer.deleteLater()

    server.newConnection.connect(activate)
    qt.setQuitOnLastWindowClosed(False)
    window.bring_forward()
    activate()
    try:
        return qt.exec()
    finally:
        server.close()
        lock.unlock()


if __name__ == "__main__":
    sys.exit(main())
