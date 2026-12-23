"""공통 화면 색상과 테마 저장. 비서 설정은 원래 값으로 유지한다."""
import json
from pathlib import Path
from string import Template

from PySide6.QtCore import QSaveFile, QIODevice

ROOT = Path(__file__).resolve().parent
SETTINGS = ROOT / "config" / "settings.json"
STYLE = Template((ROOT / "style.qss").read_text(encoding="utf-8"))

# 각 색상은 다크, 라이트 순서다.
COLORS = {
    "text": ("#e9ebf5", "#202338"),
    "card": ("#151922", "#f9fbff"),
    "window": ("#141620", "#f9fbff"),
    "border": ("#373a4d", "#d9e1ed"),
    "title": ("#f3f4fc", "#17192c"),
    "muted": ("#acb2c9", "#545e76"),
    "quiet": ("#969fb8", "#63728a"),
    "status": ("#a8b1cb", "#515d76"),
    "warning": ("#ffd094", "#944508"),
    "success": ("#81ddc4", "#086954"),
    "divider": ("#2b2e40", "#dfe3f0"),
    "surface": ("#242838", "#f0f4fb"),
    "hover": ("#31374e", "#dfe4f4"),
    "pressed": ("#3c425c", "#d3d9ec"),
    "disabled": ("#9099b5", "#6b7287"),
    "inactive": ("#1c1f2c", "#f1f3f9"),
    "accent": ("#9ebfff", "#2954c5"),
    "primary": ("#8aadff", "#365fd6"),
    "primaryText": ("#19142f", "#ffffff"),
    "primaryHover": ("#a4c1ff", "#2b52c1"),
    "primaryPressed": ("#739eff", "#2245a8"),
    "inactivePrimary": ("#39364d", "#dee8ff"),
    "inactiveText": ("#b4aed3", "#4c65a0"),
    "aSurface": ("#253961", "#e3ecff"),
    "aLine": ("#8674d8", "#8370d4"),
    "aText": ("#b4cfff", "#234fc1"),
    "bSurface": ("#193a39", "#dbf6ef"),
    "bLine": ("#428d80", "#389782"),
    "bText": ("#92ecda", "#076453"),
    "input": ("#202432", "#ffffff"),
    "inputLine": ("#4e526a", "#bdc6dc"),
    "selection": ("#2c57be", "#2c57be"),
    "onSelection": ("#ffffff", "#ffffff"),
    "question": ("#345bbe", "#3863d7"),
    "scroll": ("#515875", "#a2abc5"),
}


def stylesheet(theme):
    index = 1 if theme == "light" else 0
    return STYLE.substitute({name: pair[index] for name, pair in COLORS.items()})


def read_settings():
    data = json.loads(SETTINGS.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("설정은 JSON 객체여야 합니다.")
    return data


def load_theme():
    try:
        return "light" if read_settings().get("theme") == "light" else "dark"
    except (OSError, ValueError):
        return "dark"


def save_theme(theme):
    # 저장이 실패해도 기존 모델과 서버 주소가 담긴 파일은 보존한다.
    data = read_settings()
    data["theme"] = theme
    encoded = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    target = QSaveFile(str(SETTINGS))
    if not target.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(target.errorString())
    if target.write(encoded) != len(encoded):
        target.cancelWriting()
        raise OSError(target.errorString())
    if not target.commit():
        raise OSError(target.errorString())
