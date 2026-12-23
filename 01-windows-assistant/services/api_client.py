"""연결 확인 요청에는 대화나 프로필을 실어 보내지 않는다."""
from agents.agent import Agent, profiles
from agents.router import route
from gemini_client import Reply, request_completion


def dispatch(code, question, test):
    route(code)
    if test:
        return request_completion(code, "", test=True, system_prompt="")
    data = profiles()
    return Agent(code, data["output_rules"]).answer(question, data[code])


def call_a(prompt: str, *, test=False) -> Reply:
    return dispatch("A", prompt, test)


def call_b(prompt: str, *, test=False) -> Reply:
    return dispatch("B", prompt, test)
