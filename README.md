# 모빌리티 윈터스쿨

## Windows AI 비서

창 상단이나 트레이에서 다크·라이트 모드를 전환할 수 있습니다. 마지막 테마는 [설정 파일](01-windows-assistant/config/settings.json)에 저장합니다.

두 비서의 [공통 출력 규칙](01-windows-assistant/config/profiles.json)에 따라 짧은 답변을 요청합니다. 긴 답변은 [대화창](01-windows-assistant/chat_text.py)에서 펼쳐 볼 수 있습니다.

작은 대화창에서 목표와 기획을 검토할 때는 Gemini를, 구현 순서와 확인 방법이 필요할 때는 Groq를 선택합니다. 한쪽 키가 없어도 다른 비서에 질문할 수 있도록 연결 상태를 따로 관리합니다.

- [실행 방법과 직접 확인표](01-windows-assistant/README.md) · [화면 코드](01-windows-assistant/app.py) · [비서별 호출](01-windows-assistant/services/api_client.py) · [공통 통신](01-windows-assistant/gemini_client.py)
- [의존성 목록](01-windows-assistant/requirements.txt) · [동작 테스트](01-windows-assistant/tests) · [변경 기록](CHANGELOG.md)

실습 01에서 오프라인 테스트 16개와 Gemini 실제 응답 1건을 확인했습니다. 실습 02의 A/B 전환과 실제 응답, 키 누락 시 동작은 아직 실행 검증 전입니다.
