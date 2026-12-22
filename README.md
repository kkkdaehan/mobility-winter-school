# 모빌리티 윈터스쿨

## Windows AI 비서

다른 작업을 하면서 단축키로 작은 대화창을 열고 Gemini에 질문하는 Windows 앱입니다. 네트워크 응답을 기다리는 동안에도 창을 조작할 수 있도록 화면과 API 호출을 분리했습니다.

- [실행 방법과 사용 기술](01-windows-assistant/README.md) · [화면 코드](01-windows-assistant/app.py) · [Gemini 연결](01-windows-assistant/gemini_client.py)
- [의존성 목록](01-windows-assistant/requirements.txt) · [동작 테스트](01-windows-assistant/tests) · [변경 기록](CHANGELOG.md)

Windows에서 앱 실행과 오프라인 테스트 16개 통과를 확인했습니다. 실제 Gemini 응답은 API 키 설정 후 확인할 예정입니다.
