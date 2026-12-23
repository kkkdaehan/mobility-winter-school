"""사용자가 명시적으로 선택한 비서만 허용한다."""
from gemini_client import UserError


def route(assistant_id: str) -> str:
    if assistant_id not in ("A", "B"):
        raise UserError("비서 A 또는 B를 선택해 주세요.")
    return "router_" + assistant_id.lower()
