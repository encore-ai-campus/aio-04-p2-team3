# 근로기준법.zip

> 근로계약서·급여명세서·근무표와 질문을 바탕으로 근로조건, 관련 법령과 조건부 예상 임금을 확인하는 AI 서비스

## 1. 프로젝트 소개

**근로기준법.zip**은 질문과 문서를 함께 살펴보고, 확인한 사실·관련 법령·추가로 필요한 조건을 정리하는 서비스입니다. 사용자는 대화창에서 질문하고 문서를 첨부한 뒤 답변과 연결된 근거를 확인할 수 있습니다.

- 근로조건에 관한 자연어 질문과 추가 확인
- 근로계약서·급여명세서·근무표 등 문서 업로드
- 문서 정보 추출과 개인정보 마스킹
- 법령·판례 검색과 공식 원문 확인
- 조건에 따른 예상 임금·수당 계산

결과는 법률 자문을 대신하지 않습니다. 계약 명칭만으로 근로자성이나 법 적용 여부를 단정하지 않습니다.

## 2. 주요 기능

### 1) AI 근로조건 상담

질문과 첨부 문서를 바탕으로 확인할 쟁점을 정리합니다. 분석 진행 내역과 답변을 대화 화면에 표시하고, 부족한 조건은 추가 질문으로 확인합니다.

### 2) 문서 분석과 근거 확인

문서에서 내용을 추출하고 개인정보를 마스킹합니다. **근거 보기**에서 추출값과 원문 미리보기를 확인할 수 있습니다. 추출값과 OCR 판독값은 원본 대조가 필요할 수 있습니다.

### 3) 법령·판례 조회

M2 검색 모듈을 통해 관련 법령·판례를 조회합니다. **법령 보기**에서 관련 근거와 공식 원문 링크를 확인합니다. 실제 조회에는 인증 정보와 호출 권한 설정이 필요합니다.

### 4) 조건부 임금·수당 계산

문서와 추가 답변에서 계산 조건을 확인하고, 지원하는 경로에 따라 예상 금액·산식·가정을 제공합니다. 개인별 근무표 계산은 대상자의 근무 기록을 읽고 시급·휴게시간 등 부족한 조건을 추가 확인합니다. OCR로 읽은 기록은 판독 확인이 필요합니다.

## 3. 서비스 이용 흐름

```mermaid
flowchart TD
    A[질문 입력·선택적 문서 첨부] --> B[질문·문서 내용 확인]
    B --> C[관련 법령·판례 조회]
    C --> D{추가 확인 필요}
    D -->|필요| E[추가 질문·조건 확인]
    E --> B
    D -->|결과 제공 가능| F[답변·조건부 계산 결과]
    F --> G[문서 근거·법령 출처 확인]
```

문서 첨부 시 추출·마스킹 단계를 거칩니다. 일반 문서 분석과 개인별 근무표 계산은 각각의 확인 절차를 사용합니다.

## 4. 화면별 구현 내용

| 화면·영역 | 구현 내용 |
|---|---|
| 첫 질문 화면 | 자연어 질문 입력, 문서 첨부 |
| 대화 화면 | 분석 진행 내역, 답변, 후속 질문 |
| 추가 확인 | 부족한 계산 조건 입력, 판독 내용 확인 |
| 문서 근거 패널 | 문서 추출값, 원문 미리보기 |
| 법령 패널 | 관련 법령, 출처, 공식 원문 링크 |
| 계산 결과 | 예상 금액, 상세 산식, 적용 조건 |

## 5. 시스템 구성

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

## 6. 주요 API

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

## 7. 프로젝트 문서

현재 저장소에 존재하는 경로를 기준으로 안내합니다.

| 문서·코드 | 내용 |
|---|---|
| [통합 서버](modules/app.py) | 웹 화면 제공과 API 라우터 등록 |
| [Windows 실행 파일](modules/Run.bat) | 가상환경 생성·설치·서버 실행 |
| [공통 의존성](requirements.txt) | 전체 앱의 Python 패키지 |
| [API 라우터](modules/1_agent_backend/api/router.py) | API 경로와 처리 흐름 |
| [공통 데이터 모델](modules/1_agent_backend/schemas/contracts.py) | 요청·응답 계약 |
| [공식 서식 자료 안내](modules/3_analytics/reference/README.md) | 공식 서식 원본과 검색 준비 데이터 |

## 8. 프로젝트 구조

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

## 9. 로컬 실행 방법

Python 3.12를 설치하고 `modules/Run.bat`을 실행합니다. 실행 위치와 관계없이 배치파일이 저장소 루트로 이동합니다. 배치파일은 `.venv`를 만들고 `requirements.txt`를 설치한 뒤 서버를 시작합니다.

기존 로컬 가상환경으로 직접 실행할 경우:

```powershell
.\.venv312\Scripts\python.exe -m uvicorn modules.app:app --host 127.0.0.1 --port 8005
```

화면은 `http://127.0.0.1:8005/ui/`, 상태 확인은 `http://127.0.0.1:8005/health`입니다. 프런트엔드와 API는 같은 서버에서 제공합니다.

### 새 가상환경에서 직접 실행

Windows PowerShell에서 저장소 루트를 기준으로 실행합니다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn modules.app:app --host 127.0.0.1 --port 8005
```

루트 `.env`에 사용하는 기능의 환경 변수를 설정합니다. 필요한 변수와 모델 준비 사항은 아래 배포 항목에도 정리했습니다. API 문서는 `http://127.0.0.1:8005/docs`에서 확인합니다.

## 10. 배포

저장소 루트를 기준으로 Python 3.12 환경에서 실행합니다. Render Web Service 설정:

| 항목 | 값 |
| --- | --- |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `python -m uvicorn modules.app:app --host 0.0.0.0 --port $PORT` |
| Health Check Path | `/health` |

환경 변수는 배포 서비스에 직접 등록합니다. 로컬 `.env`와 가상환경은 배포하지 않습니다. 루트 및 모듈별 `.env`의 설정을 배포 환경에도 옮겨야 같은 기능을 사용할 수 있습니다.

| 설정 | 용도 |
| --- | --- |
| `OPENAI_API_KEY` | 설명 생성 및 문서 분석 API |
| `LAW_API_OC` | 법제처 조회 인증. 배포 서버의 호출 IP·도메인 사용 허용 필요 |
| `M1_REVIEW_API_KEY` | 문서 검토 확인 API 인증 |
| `OPENAI_MODEL`, `M1_PLANNER_MODEL` | 별도로 지정한 설명·계획 모델 |
| `M3_OPENAI_MODEL`, `M3_OPENAI_VISION_MODEL` | 문서 분석 모델 |
| `M2_SEMANTIC_MODEL_DIR` | 의미 검색 모델 폴더. `model.onnx`, `tokenizer.json` 필요 |
| `M2_RERANKER_MODEL_DIR` | 재순위 모델 폴더. `model.onnx`, `tokenizer.json` 필요 |
| `M3_RAPIDOCR_MODEL_DIR` | OCR 모델 위치를 별도로 지정한 경우 설정 |

의미 검색·재순위 모델을 로컬에서 사용한다면 해당 파일을 배포 서버에도 준비하고 서버 기준 경로를 설정합니다. 기본 OCR에는 저장소에 포함된 `modules/3_analytics/.ocr_models/ch_PP-OCRv5_det_mobile.onnx`, `korean_PP-OCRv5_rec_mobile.onnx`가 필요합니다.

모든 Python 의존성은 루트 `requirements.txt` 한 파일로 설치합니다. 문서 변환과 CPU용 Granite 패키지도 포함합니다. Granite 모델 파일은 별도로 준비하고 `M3_PRECISION_ENABLED`, `M3_GRANITE_MODEL_DIR` 등을 설정합니다. 기존 별도 실행 환경을 계속 사용한다면 `M3_PRECISION_PYTHON`도 지정합니다. CPU PyTorch 패키지는 공식 PyTorch CPU 인덱스에서 설치합니다. MCP 보조 조회를 사용한다면 `modules/2_data_search/labor-slang-mapper/start_mcp.py`가 호출하는 외부 실행 환경도 준비합니다.

배포 후 `/health`, `/ui/`, 법령 검색, 문서 업로드·미리보기, 근무표 계산을 확인합니다. DOCX 미리보기의 글꼴 탐색은 현재 Windows 글꼴 경로를 사용하므로 다른 OS에서는 해당 기능을 별도로 확인해야 합니다.

## 11. 실행 자료와 저장소 관리

- `modules/1_agent_backend/`, `modules/2_data_search/`, `modules/3_analytics/`: API·검색·문서 분석·계산 코드.
- `modules/4_frontend/web/`: 웹 화면과 정적 파일.
- `modules/app.py`: 로컬과 배포에서 사용하는 통합 서버 진입점.
- `modules/Run.bat`: Windows 실행 파일.
- `.python-version`: Python 3.12 사용을 지정하는 환경 설정.
- `modules/config/`, `modules/1_agent_backend/policy/`, `modules/2_data_search/workplace_sources.json`: 계산 기준·쟁점·검색 데이터.
- `modules/reference/`: 실제 검색에서 사용하는 고용노동부 질의회시집 PDF.
- `modules/3_analytics/reference/`: 공식 서식 원본, 검색 조각, 최저임금·계산 출처 자료.

업로드·검토·대화·추적 기록과 SQLite는 기본적으로 `modules/runtime/uploads/`, `modules/runtime/reviews/`, `modules/runtime/sessions/`, `modules/runtime/traces/`, `modules/runtime/cases.sqlite3`에 저장합니다. 재배포 후에도 보존하려면 영구 저장소를 연결하고 `M1_UPLOAD_DIR`, `M1_REVIEW_DIR`, `M1_SESSION_DIR`, `M1_TRACE_DIR`, `M1_CASE_DB`를 해당 경로로 설정합니다. 배포 서비스의 임시 파일 시스템에서는 재시작·재배포 후 데이터가 사라질 수 있습니다.

## 12. 구현 시 고려사항과 향후 보완

- 실제 조회한 법령·판례와 출처를 기준으로 안내하며, Mock 데이터를 검증된 결과로 표시하지 않습니다.
- 추출값과 OCR 판독값은 원본 대조가 필요할 수 있습니다. 미추출 항목을 법적 누락으로 단정하지 않습니다.
- 일반 문서 계산은 검토 승인과 입력·법령 검증 절차를 따릅니다. 개인별 근무표 계산은 별도 경로의 조건부 예상액입니다.
- 업로드 파일에는 파일별 접근 토큰과 24시간 보관 기간을 적용합니다. 만료 정리는 관련 요청 시 수행되며 토큰 소유자는 조기 삭제할 수 있습니다.
- 외부 API 인증, 모델 파일, 배포 OS에 따라 사용할 수 있는 기능이 달라집니다.
- 복잡한 표·스캔 문서 정확도, 대표 사례 통합 검증, 사용자 계정별 권한, 운영 모니터링과 시연 자료를 보완할 수 있습니다.

## 13. 구성원 역할 분담

| 구성원 | 담당 | 주요 역할 |
|---|---|---|
| 김바로 | M1 | Agent, FastAPI, 공통 데이터 계약, 모듈 연동 |
| 김지훈 | M2 | 법령·조문·판례 검색 및 공식 데이터 조회 |
| 임이레 | M3, M4 | 문서 추출, 개인정보 마스킹, 계산 모듈, 웹 화면, 대화 인터페이스, API 연동|

## 14. 프로젝트 회고

팀원들의 실제 회고를 확인한 뒤 아래 항목으로 정리합니다.

- **Plus:** 잘된 점
- **Minus:** 아쉬웠던 점과 개선 과제
- **Impressive:** 인상 깊었던 구현·협업 경험

## 15. 참고 프로젝트

[LangGraph](https://github.com/langchain-ai/langgraph), [Retrieval Agent Template](https://github.com/langchain-ai/retrieval-agent-template), [Lawgent](https://github.com/WenzhuoXu/lawgent/blob/main/legal_helper/citations/validate.py), [lemini-pub](https://github.com/maantano/lemini-pub), [Starlette](https://github.com/encode/starlette), [pypdfium2](https://github.com/pypdfium2-team/pypdfium2), [RapidOCR](https://github.com/RapidAI/RapidOCR), [Pillow](https://github.com/python-pillow/Pillow), [Korean Law MCP](https://github.com/chrisryugj/korean-law-mcp)를 구현·API 참고에 사용했습니다. 각 프로젝트의 라이선스는 해당 저장소에서 확인합니다.

---

문서 기준일: 2026-12-13
