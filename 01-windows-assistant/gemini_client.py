"""Gemini 요청을 한 번 실행하고 화면에 표시할 결과만 반환한다."""

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from dotenv import dotenv_values
from openai import APIConnectionError, APIStatusError, APITimeoutError, DefaultHttpxClient, OpenAI

ROOT = Path(__file__).resolve().parent
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


class UserError(Exception):
    """키나 서버 응답 원문을 포함하지 않는 사용자용 오류."""


@dataclass(frozen=True)
class Reply:
    text: str
    model: str
    elapsed_ms: int
    tokens: int | None


def _key() -> str:
    # 매 요청마다 다시 읽어 앱을 재시작하지 않고도 키 변경을 반영한다.
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if key:
        return key
    try:
        values = dotenv_values(ROOT / ".env", encoding="utf-8-sig", interpolate=False)
    except (OSError, UnicodeError):
        return ""
    return (values.get("GEMINI_API_KEY") or "").strip()


def key_available() -> bool:
    return bool(_key())


def _settings() -> tuple[str, str]:
    try:
        config = json.loads((ROOT / "config" / "settings.json").read_text(encoding="utf-8-sig"))
        model, url = config["model"], config["base_url"]
    except (OSError, ValueError, TypeError, KeyError):
        raise UserError("config/settings.json에서 모델과 서버 주소를 확인해 주세요.") from None
    if url != GEMINI_URL:
        raise UserError("키 보호를 위해 Gemini 공식 서버 주소만 사용할 수 있어요.")
    if not isinstance(model, str) or not re.fullmatch(r"gemini-[A-Za-z0-9._-]+", model):
        raise UserError("config/settings.json에서 Gemini 모델 이름을 확인해 주세요.")
    return model, url


def ask(prompt: str, *, test: bool = False) -> Reply:
    question = "OK라고만 답해 줘." if test else prompt.strip()
    if not question:
        raise UserError("질문을 입력해 주세요.")
    model, url = _settings()
    key = _key()
    if not key:
        raise UserError("프로젝트의 .env 파일에 GEMINI_API_KEY를 입력한 뒤 다시 시도해 주세요.")

    start = perf_counter()
    try:
        with OpenAI(
            api_key=key,
            base_url=url,
            timeout=12.0,
            max_retries=0,
            http_client=DefaultHttpxClient(follow_redirects=False),
        ) as client:
            result = client.chat.completions.create(
                model=model, messages=[{"role": "user", "content": question}]
            )
    except APITimeoutError:
        raise UserError("응답 시간이 초과됐어요. 잠시 후 다시 시도해 주세요.") from None
    except APIConnectionError:
        raise UserError("Gemini 서버에 연결할 수 없어요. 네트워크를 확인해 주세요.") from None
    except APIStatusError as error:
        messages = {
            400: "요청이 거부됐어요. API 키와 모델 설정을 확인해 주세요.",
            401: "API 키 인증에 실패했어요. .env 파일의 키를 확인해 주세요.",
            403: "이 키로 Gemini를 사용할 권한이 없어요. 프로젝트 권한을 확인해 주세요.",
            404: "모델을 찾을 수 없어요. 설정한 모델 이름과 사용 가능 여부를 확인해 주세요.",
            429: "요청 한도를 초과했어요. 사용량을 확인하고 잠시 후 다시 시도해 주세요.",
        }
        message = messages.get(error.status_code, "Gemini 요청에 실패했어요. 잠시 후 다시 시도해 주세요.")
        raise UserError(f"{message} ({error.status_code})") from None
    except Exception:
        # SDK 예외에는 요청 헤더나 응답 원문이 포함될 수 있다.
        raise UserError("Gemini와 통신 중 오류가 발생했어요. 연결 설정을 확인해 주세요.") from None

    elapsed = round((perf_counter() - start) * 1000)
    choices = getattr(result, "choices", None)
    message = getattr(choices[0], "message", None) if isinstance(choices, list) and choices else None
    text = getattr(message, "content", None)
    if not isinstance(text, str) or not text.strip():
        raise UserError("표시할 답변이 없어요. 질문을 바꿔 다시 시도해 주세요.")
    tokens = getattr(result.usage, "total_tokens", None)
    if not isinstance(tokens, int) or tokens < 0:
        tokens = None
    return Reply(text.strip().replace(key, "•••"), model, elapsed, tokens)
