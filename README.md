# 모빌리티 윈터스쿨

## Windows AI 비서

[실행 안내](01-windows-assistant/README.md)에 따라 의존성을 설치하고 Windows에서 `python app.py`로 시작합니다. 원형 버튼이나 Alt + Space로 대화창을 부릅니다.

비서별 [프로필](01-windows-assistant/ui/profiles.py)을 편집하고 같은 대화에서 기획과 구현을 이어 갈 수 있습니다. 현재 대화의 문답은 다음 질문과 함께 선택한 제공자에게 전송됩니다. [SQLite 기록](01-windows-assistant/services/history.py)은 로컬에 저장하고 검색·복원·삭제할 수 있습니다. 코드 복사, Markdown·TXT 내보내기와 선택적 스트리밍을 지원합니다.

창 상단이나 트레이에서 다크·라이트 모드를 전환할 수 있습니다. 마지막 테마는 [설정 파일](01-windows-assistant/config/settings.json)에 저장합니다.

두 비서의 [공통 출력 규칙](01-windows-assistant/config/profiles.json)에 따라 짧은 답변을 요청합니다. 긴 답변은 [대화창](01-windows-assistant/chat_text.py)에서 펼쳐 볼 수 있습니다.

작은 대화창에서 목표와 기획을 검토할 때는 Gemini를, 구현 순서와 확인 방법이 필요할 때는 Groq를 선택합니다. 한쪽 키가 없어도 다른 비서에 질문할 수 있도록 연결 상태를 따로 관리합니다.

- [실행 방법과 직접 확인표](01-windows-assistant/README.md) · [화면 코드](01-windows-assistant/app.py) · [비서별 호출](01-windows-assistant/services/api_client.py) · [공통 통신](01-windows-assistant/gemini_client.py)
- [의존성 목록](01-windows-assistant/requirements.txt) · [동작 테스트](01-windows-assistant/tests) · [변경 기록](CHANGELOG.md)

11회차에서 오프라인 테스트 20개가 통과했습니다. Windows 바로가기를 다시 실행하면 숨겨 둔 기존 창이 열리는 것을 확인했습니다. 실제 API 응답과 재시작 후 기록 복원은 이번 검증에서 제외했습니다.

## 로봇 3대 복합공정 배치

[Visual Components 5.1 배치와 실행 방법](02-robot-cell/README.md) · [설비 배치 코드](02-robot-cell/WinterCell93/build_cell.py) · [저장 파일 검사](02-robot-cell/check_layout.py)

직선과 대각선 컨베이어에 공정 노드를 연결하고 로봇 3대에 개별 컨트롤러를 연결합니다. 초기 레이아웃의 부품 28개, 공정명 10개, 연결 14쌍을 확인했습니다. 제품 이송과 로봇 동작은 후속 실습 범위입니다.
