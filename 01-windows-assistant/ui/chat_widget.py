"""일반 텍스트와 백틱 코드 블록을 구분해 표시한다."""
import re

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QMenu,
                               QPushButton, QVBoxLayout)

PLAIN = Qt.TextFormat.PlainText


def segments(text):
    active = False
    lines = []
    for line in text.splitlines(keepends=True):
        if not active and re.fullmatch(r"\s*```[^`\n]*\n?", line):
            if "".join(lines).strip():
                yield False, "".join(lines).strip()
            lines = []
            active = True
        elif active and line.strip() == "```":
            yield True, "".join(lines).removesuffix("\n").removesuffix("\r")
            lines = []
            active = False
        else:
            lines.append(line)
    if lines and (active or "".join(lines).strip()):
        yield active, "".join(lines)


def copy_button(source):
    copy = QPushButton("코드 복사")
    copy.setObjectName("copyCode")
    copy.setCursor(Qt.CursorShape.PointingHandCursor)

    def to_clipboard():
        QApplication.clipboard().setText(source)
        copy.setText("복사됨 ✓")
        QTimer.singleShot(1500, copy, lambda: copy.setText("코드 복사"))

    copy.clicked.connect(to_clipboard)
    return copy


class Bubble(QLabel):
    """화면 폭이 바뀔 때 원문에서 다시 배치한다."""
    def __init__(self, text, mine, parent):
        super().__init__(parent)
        self.setObjectName("question" if mine else "answer")
        self.setTextFormat(PLAIN)
        self.setWordWrap(True)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse
                                     | Qt.TextInteractionFlag.TextSelectableByKeyboard)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.source = text
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.copy_menu)

    def copy_selection(self):
        QApplication.clipboard().setText(self.selectedText().replace("\u200b", ""))

    def keyPressEvent(self, event):
        if self.hasSelectedText() and event.matches(QKeySequence.StandardKey.Copy):
            self.copy_selection()
            return
        super().keyPressEvent(event)

    def copy_menu(self, point):
        menu = QMenu(self)
        if self.hasSelectedText():
            menu.addAction("선택 복사", self.copy_selection)
        menu.addAction("전체 복사", lambda: QApplication.clipboard().setText(self.source))
        menu.exec(self.mapToGlobal(point))

    def fit(self, available):
        self.ensurePolished()
        metrics = self.fontMetrics()
        inside = isinstance(self.parentWidget(), AnswerCard)
        limit = max(80, available if inside else int(available * .78))
        width = min(limit, 40 + max((metrics.horizontalAdvance(s)
                                     for s in self.source.splitlines()), default=0))
        if inside:
            width = limit
        self.setMinimumHeight(0)
        self.setMaximumHeight(16777215)
        self.setFixedWidth(width)

        def wrap_token(match):
            token = match.group()
            if metrics.horizontalAdvance(token) <= width - 40:
                return token
            # 일반 단어 경계가 없는 주소도 줄바꿈이 가능하도록 표시용으로만 분리한다.
            return "\u200b".join(token)

        shown = re.sub(r"\S+", wrap_token, self.source)
        if shown != self.text():
            self.setText(shown)
        padding = 4 if inside and self.objectName() == "answer" else 28
        self.setFixedHeight(max(self.heightForWidth(width) + 4, metrics.height() + padding))
        self.updateGeometry()


class AnswerCard(QFrame):
    """메타데이터는 짧은 항목으로 나누고 경로와 원본 모델명은 도움말에 둔다."""
    def __init__(self, turn, parent):
        super().__init__(parent)
        self.setObjectName("response")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(14, 12, 14, 12)
        self.body.setSpacing(9)
        row = self.meta = QHBoxLayout()
        row.setSpacing(6)
        self.body.addLayout(row)
        code = turn["assistant"].upper()

        def badge(text, name):
            widget = QLabel(self)
            widget.setTextFormat(PLAIN)
            widget.setObjectName(name)
            widget.setProperty("assistant", code)
            widget.setText(text)
            row.addWidget(widget)
            return widget

        badge(f"비서 {code}", "replyInfo")
        provider = {"gemini": "Gemini", "groq": "Groq"}.get(turn["provider"], "AI")
        badge(provider, "provider")
        self.model = str(turn["model"] or "")
        self.detail = badge("", "model")
        self.detail.setToolTip(f"{self.model} · {turn['route']}")
        row.addStretch()
        if turn["latency_ms"] is not None:
            badge(f"{turn['latency_ms'] / 1000:.2f}초", "latency")
        if turn["usage"] is not None:
            badge(f"{turn['usage']:,} 토큰", "tokens")
        self.bubbles = []

    def fit(self, available):
        width = max(300, int(available * .82))
        self.setFixedWidth(width)
        room = width - 32
        for i in range(self.meta.count()):
            field = self.meta.itemAt(i).widget()
            if field is None:
                continue
            field.ensurePolished()
            if field is not self.detail:
                room -= field.sizeHint().width() + self.meta.spacing()
        self.detail.setText(self.detail.fontMetrics().elidedText(
            self.model, Qt.TextElideMode.ElideMiddle, max(0, room)))
        for item in self.bubbles:
            item.fit(width - 30)
        self.body.invalidate()
        self.setFixedHeight(self.body.sizeHint().height() + 2)
        self.updateGeometry()
