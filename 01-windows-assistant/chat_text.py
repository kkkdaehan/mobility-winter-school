"""두 비서의 대화용 일반 텍스트 정리. 질문과 코드의 원문은 건드리지 않는다."""
import re

BULLET = re.compile(r"^(?:[-*+•]|\d+[.)])\s+")
DIVIDER = re.compile(r":?-{2,}:?")


def display_answer(text: str) -> tuple[str, str]:
    """접힌 답변과 전체 답변을 반환한다. 초과한 줄도 펼쳐서 읽을 수 있다."""
    lines = []
    preview = []
    bullets = 0
    in_code = False
    folded = False
    for raw in text.splitlines():
        if raw.lstrip().startswith(("```", "~~~")):
            in_code = not in_code
            continue
        if in_code:
            lines.append(raw)
            if len(preview) >= 8:
                folded = True
            if not folded:
                preview.append(raw)
            continue
        row = re.sub(r"<br\s*/?>", "\n", raw, flags=re.I).strip()
        for part in row.splitlines():
            line = re.sub(r"\*\*(.+?)\*\*", r"\1", part.strip())
            line = re.sub(r"^#{1,6}\s+", "", line)
            if not line:
                continue
            if line.count("|") >= 2 or " | " in line:
                cells = [c.strip() for c in line.strip("|").split("|") if c.strip()]
                if not cells or all(DIVIDER.fullmatch(c) for c in cells):
                    continue
                line = "- " + " · ".join(cells)
            if BULLET.match(line):
                line = BULLET.sub("- ", line, count=1)
                bullets += 1
            lines.append(line)
            if len(preview) >= 8 or bullets > 5:
                folded = True
            if not folded:
                preview.append(line)
    full = "\n".join(lines).strip() or text.strip()
    return "\n".join(preview) or full, full
