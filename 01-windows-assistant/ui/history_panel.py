"""기록 화면에서 선택한 대화만 메인 창으로 전달한다."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from services.history import ERRORS

DATA = Qt.ItemDataRole.UserRole


class HistoryPanel(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 0)
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setObjectName("secret")
        self.search.setPlaceholderText("제목 또는 대화 내용 검색")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("기록 검색")
        bar.addWidget(self.search)
        fresh = QPushButton("새 대화")
        fresh.clicked.connect(owner.new_chat)
        bar.addWidget(fresh)
        layout.addLayout(bar)
        self.list = QTreeWidget()
        self.list.setRootIsDecorated(False)
        self.list.setHeaderLabels(["대화 제목", "비서", "마지막 변경", "관리"])
        self.list.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for i, width in enumerate((72, 148, 150), 1):
            self.list.setColumnWidth(i, width)
        self.list.itemClicked.connect(self.open)
        self.list.itemActivated.connect(self.open)
        layout.addWidget(self.list)
        self.note = QLabel()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(self.refresh)
        self.search.textChanged.connect(lambda: self.debounce.start(180))

    def refresh(self):
        self.debounce.stop()
        self.list.clear()
        if self.owner.history is None:
            self.note.setText("기록 파일을 열 수 없어요. 현재 대화는 메모리에만 유지돼요.")
            return
        try:
            rows = self.owner.history.search(self.search.text().strip())
            for row in rows:
                badges = " · ".join(sorted(row["badges"].upper().split(",")))
                when = row["updated_at"][:16].replace("T", " ")
                item = QTreeWidgetItem(self.list, [row["title"], badges, when, ""])
                item.setData(0, DATA, row["id"])
                item.setTextAlignment(1, Qt.AlignmentFlag.AlignCenter)
                buttons = QWidget()
                line = QHBoxLayout(buttons)
                line.setContentsMargins(2, 3, 2, 3)
                for caption, slot in (("수정", self.rename), ("삭제", self.delete)):
                    btn = QPushButton(caption)
                    btn.setAccessibleName(row["title"] + " " + caption)
                    btn.clicked.connect(lambda checked=False, fn=slot, it=item: fn(it))
                    line.addWidget(btn)
                self.list.setItemWidget(item, 3, buttons)
            self.note.setText(f"{len(rows)}개 · 제목을 누르면 해당 대화에 이어 질문할 수 있어요."
                              if rows else "표시할 대화가 없어요.")
        except ERRORS + (AttributeError,):
            self.list.clear()
            self.note.setText("기록을 읽지 못했어요. 원본을 보관하고 DB 상태를 확인해 주세요.")

    def open(self, item, column):
        if column == 3 or self.owner.busy or not self.isVisible():
            return
        try:
            cid = item.data(0, DATA)
            turns = self.owner.history.load(cid)
            self.owner.load_chat(cid, item.text(0), turns)
        except ERRORS:
            self.note.setText("이 대화를 불러올 수 없어요. 다른 기록을 선택해 주세요.")

    def rename(self, item):
        self.debounce.stop()
        cid = item.data(0, DATA)
        text, ok = QInputDialog.getText(self, "제목 수정", "새 제목 (최대 80자)", text=item.text(0))
        if ok and text.strip():
            try:
                self.owner.history.rename(cid, text)
                if self.owner.cid == cid:
                    self.owner.chat_title = text.strip()[:80]
                self.refresh()
            except ERRORS:
                self.note.setText("제목을 저장하지 못했어요.")

    def delete(self, item):
        self.debounce.stop()
        cid = item.data(0, DATA)
        if self.owner.cid == cid and self.owner.unsaved:
            self.note.setText("미저장 대화가 있어요. 내보내기 후 새 대화를 먼저 선택하세요.")
            return
        answer = QMessageBox.question(self, "기록 삭제", "이 대화와 모든 메시지를 삭제할까요?",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            try:
                self.owner.history.delete(cid)
                if self.owner.cid == cid:
                    self.owner.new_chat()
                self.refresh()
            except ERRORS:
                self.note.setText("삭제하지 못했어요. 기록 파일을 확인해 주세요.")
