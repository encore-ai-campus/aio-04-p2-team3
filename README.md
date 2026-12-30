# 근로기준법.zip

> 근로계약서·급여명세서·근무표와 질문을 바탕으로 근로조건, 관련 법령과 조건부 예상 임금을 확인하는 AI 서비스

> **처음 실행하시나요?** [11. 로컬 실행 방법](#11-로컬-실행-방법)에서 설치·설정·실행을 확인하세요. 서비스는 [Render 배포 주소](https://aio4-second-project.onrender.com/ui/)에서 바로 이용할 수 있습니다.

## 1. 프로젝트 소개

**근로기준법.zip**은 질문과 문서를 함께 살펴보고, 확인한 사실·관련 법령·추가로 필요한 조건을 정리하는 서비스입니다. 사용자는 대화창에서 질문하고 문서를 첨부한 뒤 답변과 연결된 근거를 확인할 수 있습니다.

- 근로조건에 관한 자연어 질문과 추가 확인
- 근로계약서·급여명세서·근무표 등 문서 업로드
- 문서 정보 추출과 개인정보 마스킹
- 법령·판례 검색과 공식 원문 확인
- 조건에 따른 예상 임금·수당 계산

결과는 법률 자문을 대신하지 않습니다. 계약 명칭만으로 근로자성이나 법 적용 여부를 단정하지 않습니다.

## 2. 구성원 역할 분담

| 구성원 | 담당 | 주요 역할 |
|---|---|---|
| 김바로 | M1 | Agent, FastAPI, 공통 데이터 계약, 모듈 연동 |
| 김지훈 | M2 | 법령·조문·판례 검색 및 공식 데이터 조회 |
| 임이레 | M3, M4 | 문서 추출, 개인정보 마스킹, 계산 모듈, 웹 화면, 대화 인터페이스, API 연동|

## 3. 주요 기능

### 1) AI 근로조건 상담

질문과 첨부 문서를 바탕으로 확인할 쟁점을 정리합니다. 분석 진행 내역과 답변을 대화 화면에 표시하고, 부족한 조건은 추가 질문으로 확인합니다.

### 2) 문서 분석과 근거 확인

문서에서 내용을 추출하고 개인정보를 마스킹합니다. **근거 보기**에서 추출값과 원문 미리보기를 확인할 수 있습니다. 추출값과 OCR 판독값은 원본 대조가 필요할 수 있습니다.

### 3) 법령·판례 조회

M2 검색 모듈을 통해 관련 법령·판례를 조회합니다. **법령 보기**에서 관련 근거와 공식 원문 링크를 확인합니다. 실제 조회에는 인증 정보와 호출 권한 설정이 필요합니다.

### 4) 조건부 임금·수당 계산

문서와 추가 답변에서 계산 조건을 확인하고, 지원하는 경로에 따라 예상 금액·산식·가정을 제공합니다. 개인별 근무표 계산은 대상자의 근무 기록을 읽고 시급·휴게시간 등 부족한 조건을 추가 확인합니다. OCR로 읽은 기록은 판독 확인이 필요합니다.

## 4. 서비스 이용 흐름

![서비스 이용 흐름](docs/assets/service-flow.gif)

문서 첨부 시 추출·마스킹 단계를 거칩니다. 일반 문서 분석과 개인별 근무표 계산은 각각의 확인 절차를 사용합니다.

추가 조건이 필요하면 질문에 답한 뒤 다시 분석합니다. 이미지에서는 선 겹침을 피하기 위해 재분석 경로를 별도 갈래로 표시했습니다.

## 5. 화면별 구현 내용

| 화면·영역 | 구현 내용 |
|---|---|
| 첫 질문 화면 | 자연어 질문 입력, 문서 첨부 |
| 대화 화면 | 분석 진행 내역, 답변, 후속 질문 |
| 추가 확인 | 부족한 계산 조건 입력, 판독 내용 확인 |
| 문서 근거 패널 | 문서 추출값, 원문 미리보기 |
| 법령 패널 | 관련 법령, 출처, 공식 원문 링크 |
| 계산 결과 | 예상 금액, 상세 산식, 적용 조건 |

## 6. 시스템 구성

```text
사용자 브라우저
      │
      ▼
M4 웹 화면 — HTML · CSS · JavaScript
      │
      ▼
FastAPI 통합 서버 — modules/app.py
      │
      └─ M1 Agent · API
           ├─ M2 법령·판례 검색
           ├─ M3 문서 추출·마스킹·계산
           └─ OpenAI 설명·문서 분석 API
```

프런트엔드와 API는 같은 서버에서 제공합니다. 일반 분석은 M1이 M2·M3 결과를 연결하며, 개인별 근무표 계산은 서버 내부의 별도 경로에서 처리합니다.

### 기술 스택

| 구분 | 기술 |
|---|---|
| 실행 환경 | Python 3.12 |
| Backend | FastAPI, Uvicorn, Starlette |
| Agent·상담 상태 | LangGraph, SQLite 체크포인트, OpenAI API |
| 데이터 검증·설정 | Pydantic, python-dotenv, PyYAML |
| Frontend | HTML, CSS, JavaScript |
| 법령 검색 | 법제처 API, ONNX 의미 검색·재순위화 |
| PDF·OCR | PyMuPDF, pypdf, pypdfium2, RapidOCR |
| 문서·이미지 | python-docx, olefile, python-calamine, Pillow, OpenCV |
| 정밀 분석 | 로컬 Granite, Transformers, CPU PyTorch |

## 7. 주요 API

| 메서드 | 경로 | 기능 |
|---|---|---|
| `GET` | `/health` | 서버 상태 확인 |
| `POST` | `/v1/files` | 문서 업로드·기본 추출 |
| `DELETE` | `/v1/files/{file_id}` | 업로드 문서 삭제 |
| `POST` | `/v1/analyze` | 분석 요청 |
| `POST` | `/v1/analyze/stream` | 분석 진행·결과 스트리밍 |
| `POST` | `/v1/analyze/{session_id}/continue` | 분석 이어가기 |
| `POST` | `/v1/analyze/{session_id}/compare-document` | 추가 문서 대조 |
| `GET` | `/v1/laws/search` | 법령 검색 |
| `GET` | `/v1/precedents` | 판례·해석례 조회 |
| `POST` | `/v1/reviews` | 검토 승인 기록 생성 |
| `POST` | `/v1/files/{file_id}/precision` | 문서 정밀 분석 |
| `DELETE` | `/v1/cases/{case_id}` | 상담 기록 삭제 |

파일별 토큰과 검토자 키 등 인증 조건, 문서 미리보기 API 및 요청·응답 모델은 서버 실행 후 `/docs`에서 확인합니다.

## 8. 프로젝트 문서

현재 저장소에 존재하는 경로를 기준으로 안내합니다.

| 문서·코드 | 내용 |
|---|---|
| [통합 서버](modules/app.py) | 웹 화면 제공과 API 라우터 등록 |
| [Windows 실행 파일](modules/Run.bat) | 가상환경 생성·설치·서버 실행 |
| [공통 의존성](requirements.txt) | 전체 앱의 Python 패키지 |
| [API 라우터](modules/1_agent_backend/api/router.py) | API 경로와 처리 흐름 |
| [공통 데이터 모델](modules/1_agent_backend/schemas/contracts.py) | 요청·응답 계약 |
| [공식 서식 자료 안내](modules/3_analytics/reference/README.md) | 공식 서식 원본과 검색 준비 데이터 |

## 9. 프로젝트 구조

```text
.
├── README.md
├── requirements.txt              # 전체 Python 의존성
├── .python-version               # Python 3.12
├── docs/                         # 문서용 폴더
└── modules/
    ├── __init__.py
    ├── app.py                    # 로컬·배포 공통 진입점
    ├── Run.bat                   # Windows 실행 파일
    ├── 1_agent_backend/          # M1: Agent·API·공통 모델
    │   ├── agent/
    │   ├── api/
    │   ├── policy/
    │   └── schemas/
    ├── 2_data_search/            # M2: 법령·판례·문서 검색
    │   └── labor-slang-mapper/    # MCP 보조 조회 실행 코드
    ├── 3_analytics/              # M3: 문서 추출·마스킹·계산
    │   ├── .ocr_models/          # 로컬 OCR 모델
    │   ├── payslip_v2/
    │   └── reference/            # 공식 서식·계산 출처
    ├── 4_frontend/
    │   └── web/                  # HTML·CSS·JavaScript·정적 파일
    ├── config/                   # 계산 기준 설정
    ├── reference/                # 검색용 질의회시집
    └── runtime/                  # 실행 중 생성되는 기록
```

## 10. 배포

서비스는 **Render**에 배포했습니다.

**서비스 바로가기:** [근로기준법.zip](https://aio4-second-project.onrender.com/ui/)

## 11. 로컬 실행 방법

**Python 3.12 · Git · Windows PowerShell**을 기준으로 합니다. 저장소에 없는 `.env`와 가상환경은 아래 순서로 직접 준비합니다.

### 1) 저장소 복제·패키지 설치

```powershell
git clone https://github.com/encore-ai-campus/aio-04-p2-team3.git
cd aio-04-p2-team3
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

이후 명령은 모두 저장소 루트에서 실행합니다. ZIP을 내려받았다면 압축을 푼 폴더에서 가상환경 생성부터 진행합니다. CPU PyTorch·Granite 관련 패키지가 포함되어 설치에 시간이 걸릴 수 있습니다.

### 2) 환경 변수 설정

루트에 UTF-8 형식의 `.env` 파일을 만들고, 아래 빈 값을 본인의 설정으로 채웁니다. 실제 키는 Git에 올리지 않습니다.

```dotenv
OPENAI_API_KEY=
LAW_API_OC=
M1_REVIEW_API_KEY=

M1_UPLOAD_DIR=./modules/runtime/uploads
M1_REVIEW_DIR=./modules/runtime/reviews
M1_SESSION_DIR=./modules/runtime/sessions
M1_TRACE_DIR=./modules/runtime/traces
M1_CASE_DB=./modules/runtime/cases.sqlite3
```

| 변수 | 필요한 기능·준비 방법 |
|---|---|
| `OPENAI_API_KEY` | AI 설명·분석용 본인 API 키 |
| `LAW_API_OC` | 법제처 조회용 OC 발급 및 실행 PC 호출 권한 등록. [M2 안내](modules/2_data_search/readme.md) 참고 |
| `M1_REVIEW_API_KEY` | 백엔드 문서 검토 승인용 비밀값. 아래 명령으로 생성 |

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
```

화면·서버 상태는 키 없이도 확인할 수 있지만 관련 분석 기능은 제한됩니다. `runtime` 경로는 새 실행 자료의 저장 위치를 명시적으로 지정한 것입니다.

OpenAI 키가 있으면 업로드 문서 분석, 대화 맥락을 반영한 질문 이해, 근거를 연결한 자연어 답변이 기본 활성화됩니다. 설정 예시는 [루트 환경 변수 예시](.env.example)를 참고하세요. `M1_UNDERSTANDING_MODEL`, `M3_OPENAI_MODEL`, `M1_ANSWER_MODEL`, `M1_PLANNER_MODEL`로 작업별 모델을 지정할 수 있으며, 미지정 시 `OPENAI_MODEL`, 그마저 없으면 `gpt-4.1-mini`를 사용합니다.

이미지·스캔 PDF에는 `M3_OPENAI_VISION_MODEL`을 사용합니다. 텍스트용 `M3_OPENAI_MODEL`과 별도로 지정할 수 있으며 기본값 규칙은 같습니다.

설정은 시스템 환경변수 → 루트 `.env` → `modules/.env` → 기존 M3·M2 `.env` 순서로 빈 값을 보충합니다. 루트에는 실제 사용할 값을 넣거나 해당 줄을 생략하세요. 빈 환경변수도 명시적인 설정으로 취급합니다. 키를 브라우저에 입력하거나 프런트엔드 코드에 넣지 마세요.

텍스트 문서는 마스킹한 본문으로 OpenAI 분석을 수행합니다. 이미지·스캔 PDF 또는 OCR 판독이 부족한 PDF는 원본을 시각 입력으로 전송합니다. 시각 입력은 최대 20쪽이고 텍스트 분석은 100,000자까지입니다. 외부 API 사용에 따른 비용이 발생하며, 원본 전송이 허용된 문서만 업로드하세요. `M3_OPENAI_ENABLED=0`으로 외부 문서 분석을, `M1_LANGUAGE_ENABLED=0`으로 모델 질문 이해·최종 답변 생성을 끌 수 있습니다. 실패하면 기존 로컬 판독·답변을 보존하고 추가 확인 항목을 표시합니다.

OpenAI 후보값은 원문 인용·위치·값을 검증하고 원본 확인이 필요한 값으로 표시합니다. 모델이 제안한 상담 사실도 확인되지 않은 값으로 관리합니다. 최종 답변은 조회한 법령과 문서·계산 결과를 함께 사용하며, 지원하지 않는 조문·금액이 검출되면 한 번 보정 후 기본 답변으로 복귀합니다. 법령 조회는 OpenAI와 별개로 법제처 인증·권한이 필요합니다.

분석 요청에서 법령 기준일을 생략하면 한국 날짜의 오늘을 사용하며, 이어지는 상담은 기존 상담의 기준일을 유지합니다. 사용자가 기준일을 지정하면 해당 날짜를 우선합니다.

후속 질문에는 상담의 구조화된 사실·주제와 최근 사용자/답변 메시지를 함께 제공합니다. 최근 메시지는 기존 24시간 세션에 마스킹하여 최대 8개, 메시지별 1,500자로 보관합니다. 상담 체크포인트에는 질문 원문을 추가 저장하지 않습니다.

연결 진단은 아래 명령으로 실행할 수 있습니다. `--live`를 생략하면 설정 유무와 모델명만 확인합니다. 실제 키 값은 출력하지 않습니다. `--live`는 합성 계약서를 생성해 업로드 → 문서 분석 → 법령 검색 → 답변 → 후속 대화까지 실행하므로 OpenAI 호출 비용이 발생합니다.

```powershell
$env:PYTHONPATH = "$PWD/modules;$PWD"
.\.venv\Scripts\python.exe -m modules.diagnose_integrations --live
```

기존 별도 정밀 분석은 [M3 환경 변수 예시](modules/3_analytics/.env.example)와 [M3 안내](modules/3_analytics/README.md)를 참고합니다. 기본 OCR 모델은 저장소에 포함되며, 의미 검색·Granite 모델과 MCP 런타임은 별도 준비 대상입니다.

### 3) 서버 실행·접속

```powershell
$env:PYTHONPATH = "$PWD\modules;$env:PYTHONPATH"
.\.venv\Scripts\python.exe -m uvicorn modules.app:app --host 127.0.0.1 --port 8005 --env-file .env
```

| 주소 | 용도 |
|---|---|
| `http://127.0.0.1:8005/ui/` | 서비스 화면 |
| `http://127.0.0.1:8005/health` | 서버 상태 |
| `http://127.0.0.1:8005/docs` | API 문서 |

질문만 입력해 확인한 뒤 문서를 첨부하고 계산 조건을 추가합니다. 답변의 문서 근거·법령 패널에서 출처를 확인할 수 있습니다. 종료는 `Ctrl+C`, 재실행은 위 두 명령을 사용합니다.

- **모듈을 찾지 못할 때:** 저장소 루트인지, `PYTHONPATH`를 설정했는지 확인합니다.
- **법령 조회·AI 설명이 안 될 때:** `.env`의 실제 키·호출 권한·모델 설정을 확인합니다.
- **다른 PC에서 받은 가상환경은 재사용하지 않습니다.** macOS·Linux는 CPU PyTorch 패키지와 Windows 글꼴 의존성을 별도 확인해야 합니다.

## 12. 실행 자료와 저장소 관리

- `modules/1_agent_backend/`, `modules/2_data_search/`, `modules/3_analytics/`: API·검색·문서 분석·계산 코드.
- `modules/4_frontend/web/`: 웹 화면과 정적 파일.
- `modules/app.py`: 로컬과 배포에서 사용하는 통합 서버 진입점.
- `modules/Run.bat`: Windows 실행 파일.
- `.python-version`: Python 3.12 사용을 지정하는 환경 설정.
- `modules/config/`, `modules/1_agent_backend/policy/`, `modules/2_data_search/workplace_sources.json`: 계산 기준·쟁점·검색 데이터.
- `modules/reference/`: 실제 검색에서 사용하는 고용노동부 질의회시집 PDF.
- `modules/3_analytics/reference/`: 공식 서식 원본, 검색 조각, 최저임금·계산 출처 자료.

업로드·검토·대화·추적 기록과 SQLite는 기본적으로 `modules/runtime/uploads/`, `modules/runtime/reviews/`, `modules/runtime/sessions/`, `modules/runtime/traces/`, `modules/runtime/cases.sqlite3`에 저장합니다. 재배포 후에도 보존하려면 영구 저장소를 연결하고 `M1_UPLOAD_DIR`, `M1_REVIEW_DIR`, `M1_SESSION_DIR`, `M1_TRACE_DIR`, `M1_CASE_DB`를 해당 경로로 설정합니다. 배포 서비스의 임시 파일 시스템에서는 재시작·재배포 후 데이터가 사라질 수 있습니다.

## 13. 참고 프로젝트

[LangGraph](https://github.com/langchain-ai/langgraph), [Retrieval Agent Template](https://github.com/langchain-ai/retrieval-agent-template), [Lawgent](https://github.com/WenzhuoXu/lawgent/blob/main/legal_helper/citations/validate.py), [lemini-pub](https://github.com/maantano/lemini-pub), [Starlette](https://github.com/encode/starlette), [pypdfium2](https://github.com/pypdfium2-team/pypdfium2), [RapidOCR](https://github.com/RapidAI/RapidOCR), [Pillow](https://github.com/python-pillow/Pillow), [Korean Law MCP](https://github.com/chrisryugj/korean-law-mcp)를 구현·API 참고에 사용했습니다. 각 프로젝트의 라이선스는 해당 저장소에서 확인합니다.

## 14. 프로젝트 회고와 향후 개선

구현 경험을 바탕으로 정리한 회고 초안입니다.

### Plus · 잘된 점

- 질문·문서 추출·법령 검색·계산을 하나의 대화 화면으로 연결하고, 답변의 문서 근거·법령 출처·계산 산식을 함께 확인하도록 구성했습니다.
- 입력이 부족하면 추가 질문을 하고, 일반 문서 계산은 검토 승인·입력·법령 조건에 따라 처리하도록 했습니다. 개인별 근무표는 별도 경로에서 조건부 예상액을 제공합니다.
- 실제 조회 근거와 Mock을 구분하고, 추출값·OCR 판독값의 원본 확인이 필요함을 안내했습니다. 미추출 항목을 법적 누락으로 단정하지 않는 원칙을 반영했습니다.
- 업로드 파일에 접근 토큰과 24시간 보관 기간, 요청 시 만료 정리·조기 삭제 절차를 적용했습니다.

### Minus · 아쉬웠던 점과 개선 과제

- 개발 PC의 가상환경·설정에 의존하던 실행 안내를 외부 사용자용 설치·환경 변수·실행 절차로 보완했습니다. 앞으로 모듈별 import와 `.env` 탐색·저장 경로를 코드에서도 통일할 필요가 있습니다.
- 외부 API 인증·모델 파일·배포 OS에 따라 기능 차이가 생깁니다. 복잡한 표·스캔 문서 판독과 API 장애·입력 부족 상황에 대한 통합 검증을 강화해야 합니다.
- 개별 함수 시험과 실제 연동 시험을 구분하고, 동일 조건의 성능 비교·사용자 계정별 권한·운영 모니터링·시연 자료를 보강할 필요가 있습니다.

### Impressive · 인상 깊었던 구현 경험

- 자연어 질문을 쟁점과 확인 조건으로 바꾸고 문서 사실·검색 근거·계산 결과를 연결하려면, 단순 질의응답을 넘어 상담 상태와 출처를 함께 관리해야 했습니다.
- 일반 문서 검토와 개인별 근무표 계산은 입력과 확인 절차가 달라, 같은 화면에서도 별도 처리 경로가 필요했습니다.
- 설계서·시험 보고서·워크플로우를 정리하면서 구현된 기능과 한계, 추가 검증이 필요한 부분을 구분해 설명하는 중요성을 확인했습니다.

---

문서 기준일: 2026-12-14
