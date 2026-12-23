# Windows AI 비서

대화창에서 비서 A(Gemini)와 비서 B(Groq)를 선택합니다. A는 목표와 선택지를 분석하고 B는 작업 순서와 확인 방법을 제안합니다. 각 질문은 선택한 서비스에 한 번만 보내며 이전 대화는 전송하거나 디스크에 저장하지 않습니다.

## 실행

이미 설치했다면 트레이의 기존 앱을 우클릭해 **종료**한 뒤 [run.cmd](run.cmd) 또는 기존 바로가기로 다시 엽니다. 처음 설치할 때는 Windows에서 Python 3.12로 이 폴더의 PowerShell에서 아래 명령을 실행합니다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

트레이 아이콘이나 Alt + Space로 창을 열고 Esc 또는 ×로 숨깁니다. 단축키 등록에 실패하면 트레이 아이콘을 사용합니다.

## 키와 사용량

**키 설정**에서 비서별로 키를 저장하거나 프로젝트의 `.env`에 한 줄씩 등록합니다. Windows 환경 변수에 값이 있으면 해당 값이 우선합니다. 키는 공유하지 않습니다. 앱 밖에서 등록했다면 앱을 완전히 종료하고 다시 엽니다.

| 비서 | 항목 | 키 발급 | 한도 확인 |
| --- | --- | --- | --- |
| A | `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/apikey) | [현재 계정 한도](https://aistudio.google.com/rate-limit?timeRange=last-28-days) |
| B | `GROQ_API_KEY` | [Groq Console](https://console.groq.com/keys) | [Free Plan Limits와 계정별 Limits](https://console.groq.com/docs/rate-limits) |

‘키 등록됨’은 값이 있다는 뜻입니다. **A 테스트**와 **B 테스트**는 각각 짧은 실제 요청 한 건을 보냅니다. 성공하면 해당 비서 아래에 ‘연결됨’과 모델명, 소요 시간이 나타납니다. 입력 중인 질문은 테스트에 포함되지 않습니다. 테스트와 질문 모두 API 사용량에 포함될 수 있습니다.

## 실습 01 추가 기능 직접 확인표

상단에는 누르면 전환될 모드가 표시됩니다. 트레이 아이콘을 우클릭하면 현재 다크 모드 여부를 체크 표시로 확인하거나 바꿀 수 있습니다. [theme.py](theme.py)가 [style.qss](style.qss)의 공통 색상과 [설정 파일](config/settings.json)의 theme 값을 관리합니다.

| 확인할 동작 | 기대 결과 | 결과 |
| --- | --- | --- |
| 질문과 답변이 있는 상태에서 상단 모드 전환 | 대화를 유지하고 창, 탭, 버튼, 말풍선, 배지, 입력창, 스크롤바 색상이 즉시 바뀜 | 미확인 |
| 트레이에서 다크 모드 체크 변경 | 상단 버튼과 화면이 함께 바뀌고 설정의 theme이 dark 또는 light로 저장됨 | 미확인 |
| 트레이에서 종료 후 다시 실행 | 마지막으로 고른 테마가 유지됨 | 미확인 |
| 각 테마에서 연결 테스트와 질문 1회 | 두 모드 모두 결과가 읽기 쉽게 표시됨 | 미확인 |
| Esc, ×, 트레이 왼쪽 클릭 | 창만 숨겨지고 트레이 클릭이나 Alt + Space로 다시 열림 | 미확인 |
| 트레이 우클릭 후 종료 | 아이콘과 단축키 해제. 요청 중이라면 해당 작업이 끝난 뒤 프로세스 종료 | 미확인 |

## 실습 02 직접 확인표

다음은 기대 동작입니다. 실습 02 버전의 실제 요청과 최종 동작은 아직 확인하지 않았습니다.

두 비서에게 같은 질문을 보냅니다. “시각장애인의 보행을 돕는 AI 안경을 대학생 두 명이 4주 안에 시제품으로 만들고 싶어. 어디서부터 시작하면 좋을까?”

| 확인할 동작 | 기대 결과 | 결과 |
| --- | --- | --- |
| A 테스트 후 B 테스트 | 각 비서의 연결 결과가 따로 남고 선택은 유지됨 | 미확인 |
| A 선택 후 질문 | 보라색 A가 선택되고 Gemini가 핵심 기능과 판단 근거를 설명함 | 미확인 |
| B 선택 후 같은 질문 | 민트색 B가 선택되고 Groq가 구현 순서와 확인 방법을 제시함 | 미확인 |
| 응답 정보와 대기 중 조작 | 대기 중 창을 옮길 수 있고 재전송은 차단됨. 답변 아래에 비서, 제공자, 모델, 시간과 제공된 토큰 수가 보임 | 미확인 |
| A 키만 있는 경우 | B 선택과 B 테스트만 비활성화되고 A는 답변함 | 미확인 |
| B 키만 있는 경우 | A 선택과 A 테스트만 비활성화되고 B는 답변함 | 미확인 |
| 기존 단축키 | Alt + Space로 표시, Esc로 숨기기, 한영 전환 후 한글 입력 가능 | 미확인 |
| A와 B에 각각 “너는 어떤 일을 할 수 있니?” 전송 | 두 비서의 역할이 구분되고 강조 기호, 표, HTML 줄바꿈 태그 없이 읽을 수 있음 | 미확인 |
| 긴 질문과 긴 주소를 붙여서 전송 | 대화 영역의 78% 안에서 줄바꿈되고 가로 스크롤 없이 마지막 줄까지 보임 | 미확인 |
| 두 비서의 긴 답변 | 새 답변으로 자동 스크롤되고 접힌 내용은 ‘전체 답변 보기’로 펼쳐짐 | 미확인 |

두 비서에게 결론 1~2문장과 목록 최대 5개, 전체 8줄 이내로 답하도록 요청합니다. [chat_text.py](chat_text.py)는 긴 답변을 줄바꿈 문자 기준으로 접고 표를 목록으로 바꿉니다. 창 폭에 따라 화면에 보이는 줄 수는 늘어날 수 있습니다. 코드 블록 안의 기호는 보존합니다.

키 하나만 있는 상태는 원본 키를 삭제하지 않고 확인할 수 있습니다. 앱을 종료하고 아래 명령 중 하나로 별도 실행하면 해당 프로세스에서만 지정한 키를 없는 것으로 취급합니다. 창을 트레이에서 종료한 후 다른 명령을 실행합니다. 일반 실행에는 이 설정이 남지 않습니다.

```powershell
# A만 사용
.\.venv\Scripts\python.exe -c "import gemini_client as g, app; get_key=g._key; g._key=lambda c: '' if c=='B' else get_key(c); app.main()"
# B만 사용
.\.venv\Scripts\python.exe -c "import gemini_client as g, app; get_key=g._key; g._key=lambda c: '' if c=='A' else get_key(c); app.main()"
```

## 구현과 파일

- [app.py](app.py)와 [style.qss](style.qss)는 PySide6로 선택 상태와 응답 정보를 표시합니다. 요청할 때 선택한 비서를 QThread에 전달하며 처리 중에는 중복 요청을 막습니다.
- [services/api_client.py](services/api_client.py)의 `call_a`와 `call_b`는 [profiles.json](config/profiles.json)의 역할을 각각 적용합니다. 연결 테스트에는 역할을 넣지 않습니다.
- [gemini_client.py](gemini_client.py)는 [settings.json](config/settings.json)의 제공자, 모델, 공식 서버 주소를 확인하고 OpenAI 호환 API로 요청합니다. 공통 결과는 `text`, `provider`, `model`, `latency_ms`, `usage`입니다. usage는 총 토큰 수이며 제공하지 않으면 화면에 ‘토큰 정보 없음’으로 표시합니다.
- 키 누락, 인증 실패(401), 모델 오류(404), 한도 초과(429), 시간 초과와 네트워크 오류를 구분합니다. 실패한 요청을 다른 서비스에 자동으로 보내지 않습니다.

| [의존성](requirements.txt) | 용도 |
| --- | --- |
| PySide6 6.12.1 | 대화창, 트레이, QThread와 시그널 |
| openai 3.74.1 | Gemini와 Groq의 OpenAI 호환 API 호출 |
| python-dotenv 1.2.4 | 로컬 키 저장과 불러오기 |
| keyboard 0.13.5 | 전역 단축키 등록 |

## 이전 확인 기록

실습 01 버전에서 [화면](tests/test_ui.py)과 [통신](tests/test_gemini_client.py) 모의 테스트 16개가 통과했습니다. 2026년 12월 23일 Gemini 실제 요청 한 건에서 응답 시간 3,326 ms, 총 129토큰을 확인했습니다. 실습 02에서는 사용자가 직접 최종 동작을 검증합니다. 문서 검색, 기록, 자동 분류와 프로필 편집은 이번 범위에 포함하지 않았습니다.
