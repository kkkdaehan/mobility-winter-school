"""사용자가 직접 선택한 위치에 현재 문답만 저장한다."""
import re
from datetime import date


def filename(title):
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title).strip(" .")[:60]
    return f"{date.today().isoformat()}_{clean or '대화'}"


def transcript(title, turns, markdown):
    prefix = "## " if markdown else ""
    blocks = [("# " if markdown else "") + title]
    for row in turns:
        name = "나" if row["role"] == "user" else "비서 " + row["assistant"].upper()
        blocks.append(prefix + name + " · " + row["created_at"][:16].replace("T", " "))
        blocks.append(row["content"])
    return "\n\n".join(blocks) + "\n"
