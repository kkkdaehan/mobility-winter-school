"""Windows AI 비서 · 실습 04. 실행은 python app.py."""
import os
import sys
from pathlib import Path

from dotenv import set_key
from PySide6.QtCore import QEvent, QLockFile, QStandardPaths, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import (QColor, QDesktopServices, QIcon, QKeySequence, QLinearGradient,
                           QPainter, QPainterPath, QPixmap, QShortcut)
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QFileDialog, QMessageBox, QProgressBar, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QLayout, QMenu, QPushButton, QScrollArea, QStackedWidget, QSystemTrayIcon,
    QVBoxLayout, QWidget,
)

from ui.chat_widget import Bubble, segments, copy_button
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
from theme import load_theme, save_theme, stylesheet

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
        body.setContentsMargins(18, 12, 18, 13)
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
        if desktop:
            self.setup_desktop()
        self.prompt_key()
        if self.history is None:
            self.notify("기록 파일을 열지 못했어요. 현재 대화는 메모리에만 유지돼요.", "warn")
        elif self.history.notice and any(self.available.values()):
            self.notify(self.history.notice + " 비서를 선택하고 질문하세요.")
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
        if turns:
            self.notify("기록을 불러왔어요. 다음 질문에는 현재 프로필을 적용해요.")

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
        code = turn["assistant"].upper()
        for code_block, body in segments(turn["content"]):
            if code_block:
                self.feed.addWidget(copy_button(body), 0, Qt.AlignmentFlag.AlignLeft)
            self.bubble(body, False, code_block, code)
        info = f"{code}  ·  {turn['provider']}  ·  {turn['model']}  ·  {turn['route']}"
        if turn["latency_ms"] is not None:
            info += f"  ·  {turn['latency_ms']:,} ms"
        info += f"  ·  {turn['usage']:,} 토큰" if turn["usage"] is not None else "  ·  토큰 정보 없음"
        badge = label(info, "replyInfo")
        badge.setProperty("assistant", code)
        badge.setWordWrap(True)
        self.feed.addWidget(badge, 0, Qt.AlignmentFlag.AlignLeft)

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
            self.notify(f"비서 {job.assistant} 답변 완료  ·  기록에 저장됨", "good")

    def retry(self):
        test, code = self.retry_target
        if not test:
            self.select_agent(code)
        self.submit(test, code)

    def header(self):
        header = QHBoxLayout()
        header.setSpacing(5)
        icon = label("")
        icon.setPixmap(self.windowIcon().pixmap(30, 30))
        header.addWidget(icon)
        icon.setToolTip("상단을 드래그해서 이동")
        for code, name in NAMES.items():
            agent = button(f"{code}  {name}", "agent",
                           lambda checked=False, c=code: self.select_agent(c))
            agent.setCheckable(True)
            agent.setProperty("assistant", code)
            agent.setToolTip(f"비서 {code} · {name} 선택")
            self.agents[code] = agent
            header.addWidget(agent)
        header.addSpacing(8)
        for index, name in enumerate(("대화", "문서", "기록")):
            tab = button(name, "tab")
            tab.setCheckable(True)
            tab.setChecked(index == 0)
            self.tabs.addButton(tab, index)
            header.addWidget(tab)
        self.tabs.idClicked.connect(self.change_page)
        header.addStretch()
        self.settings_btn = button("⚙", "settings", self.edit_profiles)
        self.settings_btn.setToolTip("비서 프로필 설정")
        self.settings_btn.setAccessibleName("비서 프로필 설정")
        header.addWidget(self.settings_btn)
        self.theme_btn = button("", "theme", self.switch_theme)
        header.addWidget(self.theme_btn)
        self.expand_btn = button("확장", "theme", self.resize_card)
        header.addWidget(self.expand_btn)
        close = button("×", "close", self.close)
        close.setFixedSize(32, 32)
        close.setAccessibleName("창 닫기")
        close.setToolTip("창 숨기기 · 완전히 종료하려면 트레이 메뉴를 사용하세요")
        header.addWidget(close)
        return header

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
        self.theme_btn.setText("라이트" if dark else "다크")
        self.theme_btn.setToolTip(self.theme_btn.text() + " 모드로 전환")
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
        examples = QHBoxLayout()
        self.quick = []
        for caption, question in (
            ("코드 예시", "두 수의 합을 구하는 파이썬 함수를 코드 블록으로 보여 줘."),
            ("API 쉽게 이해하기", "API가 무엇인지 일상적인 예를 들어 쉽게 설명해 줘."),
            ("자율주행 원리 알아보기", "자율주행차는 주변 물체를 어떻게 인식하는지 세 줄로 설명해 줘."),
        ):
            chip = button(caption, "quick", lambda _, q=question: self.fill(q))
            self.quick.append(chip)
            examples.addWidget(chip)
        examples.addStretch()
        self.stream = QCheckBox("스트리밍")
        self.stream.setToolTip("답변을 생성하는 동안 도착한 부분부터 표시")
        examples.addWidget(self.stream)
        stack.addLayout(examples)
        options = QHBoxLayout()
        hint = label("현재 대화 전체가 선택한 서비스에 전달돼요.", "note")
        options.addWidget(hint, 1)
        self.export_btn = button("내보내기", "link", self.export_chat)
        self.new_btn = button("＋ 새 대화", "link", self.new_chat)
        options.addWidget(self.export_btn)
        options.addWidget(self.new_btn)
        stack.addLayout(options)
        composer = QFrame()
        composer.setObjectName("composer")
        bar = QHBoxLayout(composer)
        bar.setContentsMargins(10, 9, 9, 9)
        self.input = QLineEdit()
        self.input.setAccessibleName("비서에게 보낼 질문")
        self.input.setClearButtonEnabled(True)
        self.input.returnPressed.connect(lambda: self.submit())
        self.send_btn = button("전송   ↑", "primary", lambda: self.submit())
        self.send_btn.setEnabled(False)
        self.input.textChanged.connect(self.update_send)
        caption = label("질문", "muted")
        caption.setBuddy(self.input)
        bar.addWidget(caption)
        bar.addWidget(self.input, 1)
        self.shortcut = label("Alt + Space", "keycap")
        self.shortcut.setToolTip("창 표시 및 숨기기")
        bar.addWidget(self.shortcut)
        bar.addWidget(self.send_btn)
        stack.addWidget(composer)
        stack.addSpacing(9)
        bottom = QHBoxLayout()
        self.status = label("", "status")
        self.status.setWordWrap(True)
        bottom.addWidget(self.status, 1)
        self.retry_btn = button("다시 시도", "link", self.retry)
        self.retry_btn.hide()
        self.input.textEdited.connect(self.retry_btn.hide)
        bottom.addWidget(self.retry_btn)
        bottom.addWidget(label("Esc 숨기기 · 트레이로 열기", "note"))
        stack.addLayout(bottom)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.setContentsMargins(0, 10, 0, 0)
        for code in NAMES:
            check = button(f"{code} 테스트", "check", lambda checked=False, c=code: self.submit(True, c))
            self.checks[code] = check
            self.states[code] = label("", "connection")
            self.states[code].setWordWrap(True)
            row.addWidget(check)
            row.addWidget(self.states[code], 1)
        self.test_btn = self.checks["A"]
        self.key_btn = button("키 설정", "link")
        menu = QMenu(self.key_btn)
        for code, name in NAMES.items():
            menu.addAction(f"{code}   {name}", lambda checked=False, c=code: self.configure(c))
        self.key_btn.setMenu(menu)
        row.addWidget(self.key_btn)
        stack.addLayout(row)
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
        self.intro.setWordWrap(True)
        self.intro.setAlignment(CENTER)
        layout.addWidget(self.intro, 0, CENTER)
        layout.addSpacing(6)
        layout.addStretch()
        return widget

    def fill(self, question):
        self.retry_btn.hide()
        self.input.setText(question)
        self.input.setFocus()

    def notify(self, text, mode=""):
        self.status.setText(text)
        self.status.setProperty("mode", mode)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def set_state(self, code, text, mode=""):
        widget = self.states[code]
        widget.setText(text)
        widget.setToolTip(text)
        widget.setProperty("mode", mode)
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def prompt_key(self, changed=None):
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
            self.input.setPlaceholderText(f"{code} · {NAMES[code]}에게 질문하기")
            self.intro.setText(f"비서 {code}  ·  {role}  ·  예시를 선택하거나 질문을 입력하세요.")
            self.notify(f"선택한 비서  {code}   {NAMES[code]}  ·  {role}")
        else:
            self.input.setPlaceholderText("먼저 사용할 비서의 키를 등록하세요")
            self.intro.setText("오른쪽 아래 ‘키 설정’에서 사용할 비서를 선택하세요.")
            self.notify("사용 가능한 비서가 없어요. API 키를 등록해 주세요.", "warn")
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
        self.key_btn.setEnabled(not self.busy)
        self.update_send()

    def configure(self, code):
        dialog = KeyDialog(self, code)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.prompt_key(changed=code)
            self.notify(f"{NAMES[code]} 키를 저장했어요. {code} 테스트로 확인해 보세요.", "good")
        dialog.field.clear()
        dialog.deleteLater()

    def bubble(self, text, mine, code_block=False, assistant=None):
        self.content.setCurrentIndex(1)
        preview, full = (text, text) if mine or code_block else display_answer(text)
        item = Bubble(preview, mine, self.messages)
        if code_block:
            item.setObjectName("code")
        if assistant:
            item.setProperty("assistant", assistant)
        item.fit(self.scroll.viewport().width())
        side = Qt.AlignmentFlag.AlignRight if mine else Qt.AlignmentFlag.AlignLeft
        self.feed.addWidget(item, 0, side)
        if preview != full:
            more = button("전체 답변 보기", "expandReply")
            more.setCheckable(True)

            def expand(checked):
                item.source = full if checked else preview
                item.fit(self.scroll.viewport().width())
                more.setText("답변 접기" if checked else "전체 답변 보기")
                self.feed.activate()
                self.scroll.verticalScrollBar().setValue(item.y())

            more.toggled.connect(expand)
            self.feed.addWidget(more, 0, Qt.AlignmentFlag.AlignLeft)
        QTimer.singleShot(0, self, self.scroll_bottom)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Resize and watched is self.scroll.viewport():
            width = event.size().width()
            if width != event.oldSize().width() and width > 0:
                bar = self.scroll.verticalScrollBar()
                at_bottom = bar.value() == bar.maximum()
                for item in self.messages.findChildren(Bubble):
                    item.fit(width)
                if at_bottom:
                    QTimer.singleShot(0, self, self.scroll_bottom)
        return super().eventFilter(watched, event)

    def scroll_bottom(self):
        self.feed.activate()
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def update_send(self):
        ready = self.available.get(self.selected, False)
        self.send_btn.setEnabled(ready and bool(self.input.text().strip()) and not self.busy)

    def submit(self, test=False, target=None):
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
        self.notify(f"비서 {code}  ·  {NAMES[code]}  ·  {message}")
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
                self.notify(f"연결 성공  ·  {info}", "good")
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


def main():
    qt = QApplication(sys.argv)
    qt.setApplicationName("모빌리티 AI 비서")
    lock = QLockFile(str(ROOT / ".assistant.lock"))
    if not lock.tryLock(0):
        QMessageBox.information(None, "AI 비서", "이미 실행 중이거나 폴더에 쓸 수 없어요. 트레이 또는 원형 버튼을 확인하세요.")
        return 1
    window = MainWindow()
    qt.setQuitOnLastWindowClosed(False)
    window.show()
    return qt.exec()


if __name__ == "__main__":
    sys.exit(main())
