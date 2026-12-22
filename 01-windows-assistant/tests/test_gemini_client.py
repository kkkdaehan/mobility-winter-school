"""실제 API 키와 네트워크 없이 Gemini 요청 경계를 검증한다."""

import json
import unittest
from unittest.mock import Mock, patch

import httpx2 as httpx

import gemini_client as gemini


class GeminiClientTest(unittest.TestCase):
    def setUp(self):
        # SDK는 그대로 사용하되 실제 전송 계층과 로컬 파일 읽기를 대체한다.
        self.server = Mock()
        self.enterContext(patch.dict("os.environ", {}, clear=True))
        self.env = self.enterContext(patch.object(gemini, "dotenv_values"))
        self.env.return_value = {"GEMINI_API_KEY": "test-credential"}
        self.settings = self.enterContext(patch.object(gemini.Path, "read_text"))
        self.config = {"model": "gemini-test", "base_url": gemini.GEMINI_URL}
        self.settings.side_effect = lambda **_: json.dumps(self.config)
        self.enterContext(patch.object(
            gemini, "DefaultHttpxClient",
            side_effect=lambda **kw: httpx.Client(transport=httpx.MockTransport(self.server), **kw),
        ))

    def test_question(self):
        self.server.return_value = httpx.Response(200, json={
            "choices": [{"message": {"role": "assistant", "content": "안녕하세요!"}}],
            "usage": {"total_tokens": 12},
        })
        reply = gemini.ask("  안녕  ")
        self.server.assert_called_once()
        request = self.server.call_args.args[0]
        self.assertEqual(str(request.url), gemini.GEMINI_URL + "chat/completions")
        self.assertEqual(json.loads(request.content)["messages"][0]["content"], "안녕")
        self.assertEqual((reply.text, reply.model, reply.tokens), ("안녕하세요!", "gemini-test", 12))
        self.assertGreaterEqual(reply.elapsed_ms, 0)

    def test_connectivity_check_is_one_separate_request(self):
        self.server.return_value = httpx.Response(200, json={
            "choices": [{"message": {"role": "assistant", "content": "OK"}}]
        })
        reply = gemini.ask("입력 중인 질문", test=True)
        self.server.assert_called_once()
        body = json.loads(self.server.call_args.args[0].content)
        self.assertNotIn("입력 중인 질문", str(body))
        self.assertEqual(reply.text, "OK")
        self.assertIsNone(reply.tokens)

    def test_blank_question_and_missing_key(self):
        self.assertTrue(gemini.key_available())
        with self.assertRaisesRegex(gemini.UserError, "질문"):
            gemini.ask("  ")
        self.env.return_value = {"GEMINI_API_KEY": " "}
        self.assertFalse(gemini.key_available())
        with self.assertRaisesRegex(gemini.UserError, "GEMINI_API_KEY"):
            gemini.ask("안녕")
        self.server.assert_not_called()

    def test_invalid_configuration_cannot_send_key(self):
        self.config["model"] = ""
        with self.assertRaisesRegex(gemini.UserError, "모델"):
            gemini.ask("안녕")
        self.config.update(model="gemini-test", base_url="https://invalid.example/")
        with self.assertRaisesRegex(gemini.UserError, "공식"):
            gemini.ask("안녕")
        self.server.assert_not_called()

    def test_no_redirects(self):
        self.server.return_value = httpx.Response(
            307, headers={"Location": "https://invalid.example/"}
        )
        with self.assertRaisesRegex(gemini.UserError, "307"):
            gemini.ask("", test=True)
        self.server.assert_called_once()

    def test_status_errors_hide_server_detail_and_never_retry(self):
        for status in (400, 401, 403, 404, 429, 500):
            with self.subTest(status=status):
                self.server.reset_mock()
                self.server.return_value = httpx.Response(status, text="test-credential")
                with self.assertRaisesRegex(gemini.UserError, str(status)) as caught:
                    gemini.ask("안녕")
                self.assertNotIn("test-credential", str(caught.exception))
                self.server.assert_called_once()

    def test_network_errors(self):
        for exc, message in [(httpx.ReadTimeout, "시간"), (httpx.ConnectError, "네트워크")]:
            with self.subTest(error=exc):
                self.server.side_effect = exc("test-credential")
                with self.assertRaisesRegex(gemini.UserError, message) as caught:
                    gemini.ask("안녕")
                self.assertNotIn("test-credential", str(caught.exception))

    def test_empty_result(self):
        for choices in ([], [{}], [{"message": {"content": " "}}]):
            with self.subTest(choices=choices):
                self.server.return_value = httpx.Response(200, json={"choices": choices})
                with self.assertRaisesRegex(gemini.UserError, "답변"):
                    gemini.ask("안녕")
