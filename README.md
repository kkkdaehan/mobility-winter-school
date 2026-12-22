# 모빌리티 윈터스쿨

겨울 계절학기 실습에서 만든 코드와 회차별 변경 내용을 정리합니다.

## 01 · Windows AI 비서

단축키로 대화창을 열고 Gemini의 응답을 받는 Windows 앱을 만드는 실습입니다. 현재는 **개발 환경 점검** 단계입니다. 앱 구현과 API 호출은 아직 진행하지 않았습니다.

같은 PC에서 `python`과 `py`가 서로 다른 버전을 실행했습니다. 설치한 패키지를 앱에서 찾지 못하는 문제를 예방하기 위해 두 명령이 사용하는 Python 버전과 패키지 설치 상태를 비교합니다.

```powershell
python .\01-windows-assistant\check_env.py
py .\01-windows-assistant\check_env.py
```

[환경 점검 스크립트](01-windows-assistant/check_env.py)는 실습 준비 때 확인했던 내용을 Codex로 다시 실행할 수 있게 정리한 도구입니다. 표준 라이브러리만 사용하며 패키지 설치, API 키 조회, 외부 요청은 하지 않습니다.

다음 실습에서는 전용 가상환경을 구성하고 첫 응답을 확인할 예정입니다.

[변경 기록](CHANGELOG.md)
