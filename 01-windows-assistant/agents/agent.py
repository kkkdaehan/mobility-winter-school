"""선택한 비서의 프로필과 현재 대화만으로 요청을 구성한다."""
import json
from tempfile import NamedTemporaryFile
from pathlib import Path

from agents.router import route
from gemini_client import ROOT, UserError, looks_like_key, request_completion

FIELDS = {"name": "이름", "role": "역할", "goal": "목표", "tone": "말투",
          "rules": "규칙", "output_format": "출력 형식"}
PROFILES = ROOT / "config" / "profiles.json"
DEFAULTS = PROFILES.with_name("default_profiles.json")


def validate(profile):
    if not isinstance(profile, dict) or any(
        not isinstance(profile.get(k), str) or not profile[k].strip()
        or len(profile[k]) > 1000 for k in FIELDS
    ):
        raise UserError("프로필 여섯 항목을 각각 1~1,000자로 입력해 주세요.")


def profiles(path=PROFILES):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        for code in ("A", "B"):
            validate(data[code])
        if not isinstance(data["output_rules"], str):
            raise ValueError
        return data
    except (OSError, KeyError, ValueError, TypeError, UserError):
        raise UserError("config 폴더의 프로필 파일과 여섯 항목을 확인해 주세요.") from None


def save_profile(code, profile):
    route(code)
    validate(profile)
    if any(looks_like_key(profile[k]) for k in FIELDS):
        raise UserError("프로필에 API 키를 입력할 수 없어요.")
    data = profiles()
    data[code] = {k: profile[k].strip() for k in FIELDS}
    temp = None
    try:
        with NamedTemporaryFile(mode="w", dir=PROFILES.parent, delete=False,
                                encoding="utf-8") as handle:
            temp = Path(handle.name)
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        temp.replace(PROFILES)
    except OSError:
        if temp:
            temp.unlink(missing_ok=True)
        raise UserError("프로필을 저장하지 못했어요. 폴더 권한을 확인해 주세요.") from None


def build_system_prompt(profile, output_rules):
    validate(profile)
    fields = [f"[{label}] {profile[k]}" for k, label in FIELDS.items()]
    return "\n".join(fields + [output_rules, "현재 대화의 맥락만 참고하고 없는 사실을 만들지 마세요."])


class Agent:
    def __init__(self, assistant_id, output_rules, history=(), on_delta=None):
        self.on_delta = on_delta
        self.history = history
        self.route = route(assistant_id)
        self.code = assistant_id
        self.output_rules = output_rules

    def answer(self, question, profile, evidence=None):
        prompt = build_system_prompt(profile, self.output_rules)
        return request_completion(self.code, question, test=False, system_prompt=prompt,
                                  history=self.history, on_delta=self.on_delta)
