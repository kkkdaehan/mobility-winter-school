# 로봇 3대의 적재·이송·분리 공정

Visual Components Premium OLP 5.1에서 로봇 3대와 컨베이어 8개를 연결한다. 왼쪽 로봇은 빈 상자와 물품을 결합하고, 가운데 로봇은 두 라인의 이송을 맡는다. 오른쪽 로봇은 분리한 물품과 빈 상자를 각각 다른 지점으로 보낸다.

## 구성

| 구간 | 연결 및 역할 |
| --- | --- |
| 왼쪽 | 공급점 FP01·FP02와 R01, 직선부 P01 → C01~C04 → P02 |
| 중앙 | R02와 상단 P03 → C05 → P04 |
| 하단 | 공급기 F01 → C07 → P06, 반대편 P07 → C08 |
| 오른쪽 | R03, P05 → C06, 독립 인계점 P08 |

로봇 R01~R03은 같은 번호의 TC01~TC03에 연결한다. 빈 상자, 병이 든 상자, 라벨 박스는 제품 정의를 위해 옆에 둔다. FP01·FP02와 P08은 컨베이어와 떨어져 있는 지점이다. 표의 화살표는 설비 연결 방향만 나타낸다.

## 실행

1. 로컬 e카탈로그에서 Flow Components, Conveyors, Robots, Transport Controllers, Products and Containers 항목을 준비한다. Windows 공용 문서의 기본 5.1 카탈로그 경로를 사용한다.
2. [WinterCell93](WinterCell93) 폴더를 사용자 문서의 `Visual Components/5.1/My Commands/Python 2/` 아래에 복사한다. [명령 등록](WinterCell93/__init__.py)과 [배치 코드](WinterCell93/build_cell.py)를 같은 폴더에 둔다.
3. 프로그램을 재시작하고 빈 레이아웃에서 **홈 → Winter → Build 93**을 실행한다. 기존 부품이 있으면 생성을 중단한다. 파일 메뉴에서 새 이름으로 저장한다.

VC 내장 Python 2의 `vcCommand`는 모델 로드와 인터페이스 연결, `vcMatrix`는 위치·회전, `vcVector`는 시점 지정에 사용한다. 표준 모듈 `math`로 대각선 컨베이어의 끝 좌표를 계산한다.

## 검증 범위

[구조 검사](check_layout.py)는 Python 3 표준 라이브러리로 저장 파일의 부품명, 공정명과 연결 쌍을 검사한다. 초기 배치 파일이 있는 경로를 인수로 넘긴다.

```sh
python check_layout.py "WS93-Layout.vcmx"
```


## 공정 구성과 실행

1. [Flow93](Flow93) 폴더를 위의 WinterCell93과 같은 위치에 두고 VC를 재시작한다. 초기 배치 파일을 열어 재생 전 **홈 → Winter → Configure 93**을 한 번 실행한다. 새 파일 intermediate.vcmx로 저장한다.
2. 다음 명령을 이 문서가 있는 폴더에서 실행한다. 두 번째 명령은 기존 시뮬레이션을 검사할 때 사용한다. 출력 파일명은 새 이름이어야 한다.

```sh
python Flow93/flow93.py intermediate.vcmx WS93-Simulation.vcmx
python Flow93/flow93.py WS93-Simulation.vcmx
```

3. VC에서 WS93-Simulation.vcmx를 열고 **공정 → 흐름**에서 아래 세 경로를 확인한 뒤 재생한다. 번호는 각 Process 번호다. 초기 배치용 접두사는 제거하며 제어기는 청록·흰색·자홍으로 구분한다.

| 제품 | 경로 |
| --- | --- |
| Empty Crate | Feeder → 1 → 2 → 3 → 4 → 8 |
| Crate | Feeder #2 → 1 → 2 → 3 → 4 → 5 |
| Generic Labeled Box | 6 → 7 |

[공정 코드](Flow93/flow93.py)는 1번에서 패턴 전입 후 물품을 빈 상자에 부착하고 4번에서 분리한다. 두 공급기가 같은 제품을 만들지 않도록 제품 ID를 각각 지정한다. VC 5.1에서 기존 API가 저장하지 못한 ProcessSequences2는 Python 3 표준 라이브러리 zipfile과 re로 저장 파일에 기록한다. 이 변환기는 이 프로젝트에서 생성한 5.1 중간 파일 전용이다.

## 확인 결과와 한계

초기 배치에서 부품 28개와 설비 연결 14쌍을 확인했다. 공정 설정 후 저장본과 VC에서 다시 저장한 사본 모두 제품 경로 3개, 이송 연결 11개, 공정 10개와 작업명령 24개가 일치했다. 배치·공정 함수는 VC 안에서 실행했고 메뉴 설치부터의 전체 절차는 별도로 검증하지 않았다.

그림을 기준으로 직선 구간은 각 1,125 mm, 공급 간격은 8초와 6초, 적재 오프셋은 12 mm로 정했다. 첫 전출 후 다음 상자를 먼저 준비하는 동작이 관찰됐다. 다음 벨트의 전입 완료를 기다리는 제어는 미적용이다. 전체 반복 운전과 충돌 여부는 검증하지 않았다. 교재와 모델이 포함된 설계 파일은 로컬에 보관한다.
