"""실습 02. 사용자가 선택한 비서의 역할을 해당 요청에만 적용한다."""
import json

from gemini_client import ROOT, Reply, UserError, ask, request_completion


def _profile(assistant: str) -> str:
    try:
        data = json.loads((ROOT / "config" / "profiles.json").read_text(encoding="utf-8-sig"))
        prompt = data[assistant]["system_prompt"]
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError
        rules = data.get("output_rules", "")
        if not isinstance(rules, str):
            raise ValueError
        return "\n".join(part.strip() for part in (prompt, rules) if part.strip())
    except (OSError, ValueError, KeyError, TypeError):
        raise UserError(f"config/profiles.json에서 비서 {assistant}의 역할을 확인해 주세요.") from None


def call_a(prompt: str, *, test=False) -> Reply:
    return ask(prompt, test=test, system_prompt="" if test else _profile("A"))


def call_b(prompt: str, *, test=False) -> Reply:
    return request_completion("B", prompt, test=test, system_prompt="" if test else _profile("B"))
