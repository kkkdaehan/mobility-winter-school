"""오프스크린에서 키 조회와 Gemini 요청을 대체해 실습 01 화면을 검증한다."""

import os
import threading
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

import app
from gemini_client import Reply


class MainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        # Windows의 offscreen 플러그인은 시스템 글꼴을 자동으로 불러오지 않는다.
        if os.name == "nt":
            fonts = Path(os.environ["WINDIR"]) / "Fonts"
            for filename in ("malgun.ttf", "malgunbd.ttf", "segoeui.ttf", "segoeuib.ttf"):
                QFontDatabase.addApplicationFont(str(fonts / filename))

    def setUp(self):
        self.ask = self.enterContext(patch.object(app, "ask"))
        self.key = self.enterContext(patch.object(app, "key_available", return_value=True))
        self.ask.return_value = Reply("테스트 답변입니다.", "test-model", 1500, 20)

    def open_window(self):
        self.window = app.MainWindow(desktop=False)
        self.addCleanup(self.window.close)
        self.addCleanup(self.wait_until, lambda: not self.window.busy)
        self.window.show()
        self.qt.processEvents()

    def wait_until(self, condition):
        deadline = time.monotonic() + 5
        while not condition():
            if time.monotonic() >= deadline:
                self.fail("제한 시간 안에 화면 상태가 바뀌지 않았습니다.")
            QTest.qWait(10)
        self.qt.processEvents()

    def messages(self):
        return "\n".join(label.text() for label in self.window.messages.findChildren(QLabel))

    def test_compact_welcome_and_options(self):
        self.open_window()
        self.window.resize(self.window.minimumSize())
        self.qt.processEvents()
        title = self.window.title
        self.assertTrue(title.isVisible())
        self.assertGreaterEqual(title.height(), title.sizeHint().height())
        self.assertGreaterEqual(title.width(), title.fontMetrics().horizontalAdvance(title.text()))
        self.assertFalse(self.window.notice.isVisible())
        self.assertIn(self.window.stream, self.window.more_btn.menu().actions())
        self.assertFalse(self.window.export_btn.isEnabled())

    def test_answer_fits_after_resize_and_theme_change(self):
        self.open_window()
        self.ask.return_value = Reply("한글 문장으로 답변 줄바꿈을 확인합니다. " * 8,
                                      "gemini-3.5-flash-lite", 1850, 200)
        self.window.input.setText("기획안을 알려 줘.")
        self.window.send_btn.click()
        self.wait_until(lambda: not self.window.busy)
        self.assertTrue(self.window.export_btn.isEnabled())
        card = self.window.messages.findChild(app.AnswerCard)
        self.assertIsNotNone(card)
        for theme, width in (("light", 600), ("dark", 920), ("light", 660)):
            self.window.theme = theme
            self.window.apply_theme()
            self.window.resize(width, 550)
            QTest.qWait(40)
            self.assertLessEqual(card.width(), self.window.scroll.viewport().width())
            self.assertEqual(card.detail.text(), "gemini-3.5-flash-lite")
            for field in card.findChildren(QLabel):
                self.assertTrue(card.rect().contains(field.geometry()))
                self.assertGreaterEqual(field.height(), field.fontMetrics().height())
            for body in card.bubbles:
                self.assertGreaterEqual(body.height(), body.heightForWidth(body.width()))

    def test_blank_input_is_ignored(self):
        self.open_window()
        self.window.input.setText("   ")
        QTest.keyClick(self.window.input, Qt.Key.Key_Return)
        self.window.send_btn.click()
        self.assertFalse(self.window.busy)
        self.ask.assert_not_called()

    def test_send_waits_for_one_reply_and_shows_metadata(self):
        started = threading.Event()
        release = threading.Event()

        def slow_reply(prompt, *, test=False):
            started.set()
            if not release.wait(5):
                raise AssertionError("화면이 응답 대기 중에 멈췄습니다.")
            return self.ask.return_value

        self.ask.side_effect = slow_reply
        self.open_window()
        self.addCleanup(release.set)
        self.window.input.setText("테스트 질문")
        QTest.keyClick(self.window.input, Qt.Key.Key_Return)
        self.wait_until(started.is_set)
        self.assertTrue(self.window.busy)
        self.assertFalse(self.window.send_btn.isEnabled())
        self.assertFalse(self.window.test_btn.isEnabled())
        self.window.send_btn.click()
        self.window.test_btn.click()
        release.set()
        self.wait_until(lambda: not self.window.busy)
        self.ask.assert_called_once()
        self.assertEqual(self.ask.call_args.args[0], "테스트 질문")
        self.assertFalse(self.ask.call_args.kwargs.get("test", False))
        self.assertTrue(self.window.test_btn.isEnabled())
        self.window.input.setText("다음 질문")
        self.assertTrue(self.window.send_btn.isEnabled())
        text = self.messages()
        self.assertIn("테스트 답변입니다.", text)
        self.assertIn("test-model", text)
        self.assertRegex(text, r"1,?500|1\.5")

    def test_connection_test_calls_backend_once(self):
        self.open_window()
        self.window.test_btn.click()
        self.wait_until(lambda: not self.window.busy)
        self.ask.assert_called_once()
        self.assertIs(self.ask.call_args.kwargs.get("test"), True)
        self.assertTrue(self.window.test_btn.isEnabled())

    def test_missing_key_is_explained(self):
        self.key.return_value = False
        self.ask.side_effect = app.UserError("Gemini API 키를 설정해 주세요.")
        self.open_window()
        self.window.input.setText("안녕하세요")
        self.window.send_btn.click()
        self.wait_until(lambda: not self.window.busy)
        self.assertRegex(self.window.status.text() + self.messages(), r"키|KEY|\.env")

    def test_error_is_displayed_and_next_request_is_possible(self):
        self.ask.side_effect = app.UserError("연결을 다시 확인해 주세요.")
        self.open_window()
        self.window.input.setText("첫 질문")
        self.window.send_btn.click()
        self.wait_until(lambda: not self.window.busy)
        self.assertIn("연결을 다시 확인해 주세요.", self.window.status.text() + self.messages())
        self.ask.side_effect = None
        self.window.input.setText("재시도")
        self.window.send_btn.click()
        self.wait_until(lambda: not self.window.busy)
        self.assertIn("테스트 답변입니다.", self.messages())

    def test_escape_hides_window_from_input(self):
        self.open_window()
        self.assertTrue(self.window.isVisible())
        QTest.keyClick(self.window.input, Qt.Key.Key_Escape)
        self.wait_until(lambda: not self.window.isVisible())
        self.ask.assert_not_called()

    def test_save_key_locally_without_sending_or_echoing(self):
        self.open_window()
        with TemporaryDirectory() as directory, patch.object(app, "ROOT", Path(directory)), \
                patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            dialog = app.KeyDialog(self.window)
            dialog.field.setText("placeholder-for-unit-test")
            self.assertNotIn("placeholder", dialog.field.displayText())
            dialog.save()
            self.assertEqual(dialog.field.text(), "")
            self.assertTrue((Path(directory) / ".env").is_file())
            self.ask.assert_not_called()

    def test_repeated_activation_shows_one_window_and_preserves_input(self):
        self.open_window()
        self.window.input.setText("작성 중인 질문")
        self.window.hide()
        self.window.bring_forward()
        self.window.bring_forward()
        self.qt.processEvents()
        self.assertTrue(self.window.isVisible())
        self.assertEqual(self.window.input.text(), "작성 중인 질문")
        self.ask.assert_not_called()

    def test_desktop_waits_for_user_input_before_key_check(self):
        with patch.object(app.MainWindow, "setup_desktop"), patch.object(app, "DATABASE", ":memory:"), \
                patch("ui.overlay.QSettings", return_value=None):
            w = app.MainWindow()
            self.addCleanup(w.close)
            w.bring_forward()
            self.key.assert_not_called()
            QTest.keyClick(w.input, Qt.Key.Key_A)
            self.assertEqual(self.key.call_count, 2)
            self.assertTrue(w.agents["A"].isEnabled())
            self.ask.assert_not_called()

    def test_tray_toggle_without_service(self):
        self.open_window()
        trigger = app.QSystemTrayIcon.ActivationReason.Trigger
        self.window.tray_action(trigger)
        self.assertFalse(self.window.isVisible())
        self.window.tray_action(trigger)
        self.assertTrue(self.window.isVisible())
        self.ask.assert_not_called()
