"""Gemini 호출과 두 비서가 공유하는 OpenAI 호환 통신 처리."""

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
# 설정 파일을 수정해도 다른 서버로 인증 정보가 전송되지 않도록 한다.
ENDPOINTS = {"gemini": GEMINI_URL, "groq": "https://api.groq.com/openai/v1/"}
PROVIDERS = {"A": "gemini", "B": "groq"}
NAMES = {"A": "Gemini", "B": "Groq"}


class UserError(Exception):
    """키나 서버 응답 원문을 포함하지 않는 사용자용 오류."""


@dataclass(frozen=True)
class Reply:
    text: str
    model: str
    latency_ms: int
    usage: int | None  # 제공자가 반환한 전체 토큰 수
    provider: str = "gemini"

    # 실습 01에서 사용하던 속성도 계속 읽을 수 있다.
    @property
    def elapsed_ms(self):
        return self.latency_ms

    @property
    def tokens(self):
        return self.usage


def key_name(assistant):
    return PROVIDERS[assistant].upper() + "_API_KEY"


def _key(assistant: str) -> str:
    name = key_name(assistant)
    key = os.getenv(name, "").strip()
    if key:
        return key
    try:
        values = dotenv_values(ROOT / ".env", encoding="utf-8-sig", interpolate=False)
    except (OSError, UnicodeError):
        return ""
    return (values.get(name) or "").strip()


def key_available(assistant="A") -> bool:
    return bool(_key(assistant))


def looks_like_key(text):
    return bool(re.search(r"(?:AIza[\w-]{25,}|gsk_[\w-]{20,}|(?:GEMINI|GROQ)_API_KEY\s*=)", text))


def _settings(assistant: str) -> tuple[str, str]:
    provider = PROVIDERS[assistant]
    try:
        config = json.loads((ROOT / "config" / "settings.json").read_text(encoding="utf-8-sig"))
        # 이전 단일 Gemini 설정도 지원한다.
        if assistant == "A" and "model" in config and "A" not in config:
            entry = config
        else:
            entry = config[assistant]
            if entry["provider"] != provider:
                raise ValueError
        model, url = entry["model"], entry["base_url"]
    except (OSError, ValueError, KeyError, TypeError):
        raise UserError(f"config/settings.json의 비서 {assistant} 설정을 확인해 주세요.") from None
    if url != ENDPOINTS[provider]:
        raise UserError(f"키 보호를 위해 {NAMES[assistant]} 공식 서버 주소만 사용할 수 있어요.")
    if not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)?", model):
        raise UserError("config/settings.json에서 모델 이름을 확인해 주세요.")
    if assistant == "A" and not model.startswith("gemini-"):
        raise UserError("Gemini 모델 이름을 확인해 주세요.")
    return model, url


def ask(prompt: str, *, test=False, system_prompt="") -> Reply:
    return request_completion("A", prompt, test=test, system_prompt=system_prompt)


def safe_text(text, key, system_prompt, partial=False):
    # 스트리밍 청크 경계에서 보호 대상 문자열의 일부가 잠깐 보이지 않도록 한다.
    for secret in (key, system_prompt):
        if not secret:
            continue
        text = text.replace(secret, "•••")
        if partial:
            start = text.find(secret[0], max(0, len(text) - len(secret) + 1))
            while start >= 0:
                if secret.startswith(text[start:]):
                    text = text[:start]
                    break
                start = text.find(secret[0], start + 1)
    return text


def request_completion(assistant: str, prompt: str, *, test: bool, system_prompt: str,
                       history=(), on_delta=None) -> Reply:
    question = "OK라고만 답해 줘." if test else prompt.strip()
    if not question:
        raise UserError("질문을 입력해 주세요.")
    model, url = _settings(assistant)
    key = _key(assistant)
    if not key:
        raise UserError(f"{key_name(assistant)} 키를 등록한 뒤 다시 시도해 주세요.")
    messages = []
    if system_prompt and not test:
        messages.append({"role": "system", "content": system_prompt})
    if not test:
        messages.extend({"role": turn["role"], "content": turn["content"]}
                        for turn in history if turn["role"] in ("user", "assistant"))
    messages.append({"role": "user", "content": question})
    if not test and any(key in m["content"] or looks_like_key(m["content"]) for m in messages):
        raise UserError("대화 또는 프로필에 API 키로 보이는 값이 있어 전송을 중단했어요.")

    start = perf_counter()
    try:
        with OpenAI(
            api_key=key, base_url=url, timeout=12.0, max_retries=0,
            http_client=DefaultHttpxClient(follow_redirects=False),
        ) as client:
            if on_delta is None or test:
                result = client.chat.completions.create(model=model, messages=messages)
                choices = getattr(result, "choices", None)
                message = getattr(choices[0], "message", None) if choices else None
                text = getattr(message, "content", None)
                tokens = getattr(getattr(result, "usage", None), "total_tokens", None)
            else:
                text, tokens, last_update = "", None, 0.0
                finished = False
                stream = client.chat.completions.create(model=model, messages=messages, stream=True)
                for chunk in stream:
                    usage = getattr(chunk, "usage", None) or getattr(getattr(chunk, "x_groq", None), "usage", None)
                    if usage:
                        tokens = getattr(usage, "total_tokens", None)
                    if not chunk.choices:
                        continue
                    choice = chunk.choices[0]
                    if getattr(choice, "finish_reason", None):
                        finished = True
                    part = getattr(choice.delta, "content", None)
                    if isinstance(part, str) and part:
                        text += part
                        if perf_counter() - last_update >= 0.06:
                            on_delta(safe_text(text, key, system_prompt, partial=True))
                            last_update = perf_counter()
                if not finished:
                    raise UserError("스트리밍이 중단됐어요. 옵션을 끄고 다시 시도해 주세요.")
    except UserError:
        raise
    except APITimeoutError:
        raise UserError("응답 시간이 초과됐어요. 잠시 후 다시 시도해 주세요.") from None
    except APIConnectionError:
        raise UserError("서버에 연결할 수 없어요. 네트워크를 확인해 주세요.") from None
    except APIStatusError as error:
        reasons = {
            400: "요청 형식과 모델 설정을 확인해 주세요.",
            401: "API 키 인증에 실패했어요. 등록한 키를 확인해 주세요.",
            403: "이 모델을 사용할 권한이 없어요. 프로젝트 권한을 확인해 주세요.",
            404: "모델을 찾을 수 없어요. 모델 이름과 사용 가능 여부를 확인해 주세요.",
            429: "사용 한도를 초과했어요. 사용량을 확인하고 잠시 후 다시 시도해 주세요.",
        }
        message = reasons.get(error.status_code, "요청에 실패했어요. 잠시 후 다시 시도해 주세요.")
        raise UserError(f"{message} ({error.status_code})") from None
    except Exception:
        raise UserError("통신 중 오류가 발생했어요. 연결 설정을 확인해 주세요.") from None

    elapsed = round((perf_counter() - start) * 1000)
    if not isinstance(text, str) or not text.strip():
        raise UserError("표시할 답변이 없어요. 질문을 바꿔 다시 시도해 주세요.")
    return Reply(text=safe_text(text.strip(), key, system_prompt), provider=PROVIDERS[assistant],
                 model=model, latency_ms=elapsed, usage=tokens if isinstance(tokens, int) else None)
