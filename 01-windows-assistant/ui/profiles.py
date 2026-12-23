"""비서별로 저장하며 연결 테스트는 메인 창의 작업 스레드를 재사용한다."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QTabWidget, QVBoxLayout, QWidget)

from agents.agent import DEFAULTS, FIELDS, profiles, save_profile
from gemini_client import NAMES, UserError


class ProfileDialog(QDialog):
    def __init__(self, owner, data):
        super().__init__(owner)
        self.owner = owner
        self.setWindowTitle("비서 프로필")
        self.resize(560, 480)
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.inputs, self.notes = {}, {}
        for code, service in NAMES.items():
            page = QWidget()
            form = QFormLayout(page)
            form.setSpacing(12)
            self.inputs[code] = {}
            for key, caption in FIELDS.items():
                if key in ("goal", "rules", "output_format"):
                    field = QPlainTextEdit(data[code][key])
                    field.setTabChangesFocus(True)
                    field.setMaximumHeight(84)
                else:
                    field = QLineEdit(data[code][key])
                    field.setMaxLength(1000)
                field.setObjectName("secret")
                field.setAccessibleName(caption)
                form.addRow(caption, field)
                self.inputs[code][key] = field
            self.notes[code] = QLabel(owner.states[code].toolTip())
            self.notes[code].setTextFormat(Qt.TextFormat.PlainText)
            self.notes[code].setWordWrap(True)
            form.addRow(self.notes[code])
            self.tabs.addTab(page, f"{code}   {service}")
        layout.addWidget(self.tabs)
        bar = QHBoxLayout()
        for title, slot in (("기본값 복원", self.restore), ("연결 테스트", self.test),
                            ("닫기", self.reject), ("선택한 비서 저장", self.save)):
            btn = QPushButton(title)
            btn.setAutoDefault(False)
            btn.clicked.connect(slot)
            if title == "연결 테스트":
                self.check = btn
                bar.addWidget(btn)
                bar.addStretch()
                continue
            if title.endswith("저장"):
                btn.setObjectName("primary")
            bar.addWidget(btn)
        layout.addLayout(bar)
        self.tabs.currentChanged.connect(self.update_check)
        self.tabs.setCurrentIndex(list(NAMES).index(owner.selected))
        self.update_check()

    def code(self):
        return list(NAMES)[self.tabs.currentIndex()]

    def update_check(self):
        self.check.setEnabled(self.owner.available[self.code()] and not self.owner.busy)

    def restore(self):
        code = self.code()
        try:
            default = profiles(DEFAULTS)[code]
        except UserError as exc:
            self.notes[code].setText(str(exc))
            return
        for key, field in self.inputs[code].items():
            if isinstance(field, QLineEdit):
                field.setText(default[key])
            else:
                field.setPlainText(default[key])
        self.notes[code].setText("기본값을 불러왔어요. 저장을 누르면 적용돼요.")

    def save(self):
        code = self.code()
        values = {k: w.text() if isinstance(w, QLineEdit) else w.toPlainText()
                  for k, w in self.inputs[code].items()}
        try:
            save_profile(code, values)
        except (UserError, OSError) as exc:
            self.notes[code].setText(str(exc) if isinstance(exc, UserError) else "저장에 실패했어요.")
            return
        self.owner.select_agent(self.owner.selected)
        self.notes[code].setText(f"비서 {code} 저장 완료 · 다음 질문부터 적용돼요.")

    def test(self):
        code = self.code()
        self.owner.submit(True, code)
        self.notes[code].setText(self.owner.states[code].toolTip())
        self.update_check()

    def finished_check(self, code, text):
        self.notes[code].setText(text)
        self.update_check()
