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
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

import app
from gemini_client import Reply


class MainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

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

    def test_tray_toggle_without_service(self):
        self.open_window()
        trigger = app.QSystemTrayIcon.ActivationReason.Trigger
        self.window.tray_action(trigger)
        self.assertFalse(self.window.isVisible())
        self.window.tray_action(trigger)
        self.assertTrue(self.window.isVisible())
        self.ask.assert_not_called()
