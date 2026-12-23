# Windows AI 비서

다른 창을 열어 둔 채로 짧게 질문할 수 있는 Windows 대화창입니다. 시스템 트레이 아이콘이나 `Alt + Space`로 창을 열고, 질문을 입력하면 Gemini에 한 번 요청합니다. 각 질문은 독립적으로 전송하며 대화 내용을 디스크에 기록하지 않습니다.

## 실행

Windows 11과 Python 3.12.0에서 확인했습니다. 이 폴더에서 PowerShell을 열고 Python 3.12가 설치된 경우 아래 순서로 실행합니다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

이미 가상환경을 만들었다면 [run.cmd](run.cmd)를 더블클릭해도 됩니다. 설치된 Python 중 어떤 버전을 쓸지 모호할 때는 위처럼 가상환경의 실행 파일을 직접 지정합니다.

1. 창 오른쪽 위 **키 설정**을 열고 [Google AI Studio](https://aistudio.google.com/apikey)에서 발급받은 Gemini API 키를 입력합니다. 키는 이 폴더의 `.env`에 평문으로 저장되므로 공유하지 마세요. 이미 `GEMINI_API_KEY` 환경 변수를 사용 중이면 그 값이 우선합니다.
2. **연결 테스트**를 누르면 짧은 실제 요청을 한 번 보냅니다. 질문 칸에 입력한 내용은 전송하지 않습니다. 테스트와 질문은 계정의 API 사용량에 포함될 수 있습니다.
3. 질문을 입력한 뒤 Enter를 누릅니다. 답변 아래에 모델과 소요 시간이 표시됩니다. 토큰 수는 서버가 제공하는 경우에만 보입니다.
4. Esc 또는 ×로 창을 숨기고, 완전히 종료하려면 트레이 아이콘을 우클릭해 **종료**를 선택합니다. 단축키를 쓸 수 없는 경우 트레이 아이콘을 클릭합니다.

## 구현

- [app.py](app.py)와 [style.qss](style.qss)에서 대화창, 키 설정, 트레이와 전송 상태를 처리합니다. 별도 스레드에서 응답을 기다리는 동안 전송 버튼을 잠가 중복 요청을 막습니다.
- [gemini_client.py](gemini_client.py)는 [설정 파일](config/settings.json)의 모델과 [Google의 OpenAI 호환 API](https://ai.google.dev/gemini-api/docs/openai)를 사용합니다. 연결 실패, 인증 오류, 사용량 제한을 구분하고 서버 오류 원문은 표시하지 않습니다.
- 사용자는 앱을 실습 주제로 정하고 작업 위치와 결과물 보관 범위를 지정했습니다. Codex가 강의 요구사항을 바탕으로 화면과 통신 코드, 자동 테스트를 작성하고 실행했습니다.

| [패키지](requirements.txt) | 사용한 기능 |
| --- | --- |
| PySide6 6.12.1 | 대화창, 트레이, QThread와 시그널 |
| openai 3.74.1 | Gemini에 질문을 보내는 클라이언트 |
| python-dotenv 1.2.4 | 로컬 API 키 저장과 불러오기 |
| keyboard 0.13.5 | 전역 단축키 등록 |

## 확인한 범위

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

[화면 테스트](tests/test_ui.py)와 [통신 테스트](tests/test_gemini_client.py) 16개를 통과했습니다. 실제 API 대신 모의 응답으로 전송 중 중복 클릭, 키 누락, 응답 표시, 인증 오류, 사용량 제한, 시간 초과 등을 확인했습니다. Windows에서 앱 실행, 트레이 아이콘 생성과 단축키 등록도 확인했습니다.

2026년 12월 23일 앱에서 Gemini에 질문 한 건을 보내 대기 중 전송 버튼이 비활성화되고 답변과 모델명이 표시되는 것을 확인했습니다. 이 요청의 응답 시간은 3,326 ms, 총 사용량은 129토큰이었습니다. 별도 연결 테스트 버튼과 한영 전환은 이번 확인 범위에서 제외했습니다.

비서 A만 사용할 수 있습니다. 비서 B, 문서 검색, 대화 기록은 아직 지원하지 않습니다.
