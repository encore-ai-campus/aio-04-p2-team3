# 근로기준법.zip

근로계약서·급여명세서·근무표와 질문을 바탕으로 근로조건, 관련 법령과 조건부 임금 계산을 확인하는 서비스입니다. 결과는 법률 자문을 대신하지 않습니다.

## 로컬 실행

Python 3.12를 설치하고 저장소 루트에서 `Run.bat`을 실행합니다. 배치파일은 `.venv`를 만들고 `requirements.txt`를 설치한 뒤 서버를 시작합니다.

기존 로컬 가상환경으로 직접 실행할 경우:

```powershell
.\.venv312\Scripts\python.exe -m uvicorn dev.app:app --host 127.0.0.1 --port 8005
```

화면은 `http://127.0.0.1:8005/ui/`, 상태 확인은 `http://127.0.0.1:8005/health`입니다. 프런트엔드와 API는 같은 서버에서 제공합니다.

## 배포

저장소 루트를 기준으로 Python 3.12 환경에서 실행합니다. Render Web Service 설정:

| 항목 | 값 |
| --- | --- |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `python -m uvicorn dev.app:app --host 0.0.0.0 --port $PORT` |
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

의미 검색·재순위 모델을 로컬에서 사용한다면 해당 파일을 배포 서버에도 준비하고 서버 기준 경로를 설정합니다. 기본 OCR에는 저장소에 포함된 `3_analytics/.ocr_models/ch_PP-OCRv5_det_mobile.onnx`, `korean_PP-OCRv5_rec_mobile.onnx`가 필요합니다.

선택 기능인 Granite를 사용한다면 `3_analytics/requirements-granite.txt`의 별도 실행 환경과 모델을 준비하고 `M3_PRECISION_ENABLED`, `M3_PRECISION_PYTHON`, `M3_GRANITE_MODEL_DIR` 등을 동일하게 설정합니다. MCP 보조 조회를 사용한다면 `2_data_search/labor-slang-mapper/start_mcp.py`가 호출하는 외부 실행 환경도 준비합니다.

배포 후 `/health`, `/ui/`, 법령 검색, 문서 업로드·미리보기, 근무표 계산을 확인합니다. DOCX 미리보기의 글꼴 탐색은 현재 Windows 글꼴 경로를 사용하므로 다른 OS에서는 해당 기능을 별도로 확인해야 합니다.

## 실행 자료와 저장소

- `1_agent_backend/`, `2_data_search/`, `3_analytics/`: API·검색·문서 분석·계산 코드.
- `4_frontend/web/`: 웹 화면과 정적 파일.
- `dev/app.py`: 배포에서도 사용하는 통합 서버 진입점.
- `config/`, `1_agent_backend/policy/`, `2_data_search/workplace_sources.json`: 계산 기준·쟁점·검색 데이터.
- `reference/`: 실제 검색에서 사용하는 고용노동부 질의회시집 PDF.
- `3_analytics/reference/`: 공식 서식 원본, 검색 조각, 최저임금·계산 출처 자료.

업로드·검토·대화·추적 기록과 SQLite는 기본적으로 `dev/uploads/`, `dev/reviews/`, `dev/sessions/`, `dev/traces/`, `dev/cases.sqlite3`에 저장합니다. 재배포 후에도 보존하려면 영구 저장소를 연결하고 `M1_UPLOAD_DIR`, `M1_REVIEW_DIR`, `M1_SESSION_DIR`, `M1_TRACE_DIR`, `M1_CASE_DB`를 해당 경로로 설정합니다. 배포 서비스의 임시 파일 시스템에서는 재시작·재배포 후 데이터가 사라질 수 있습니다.

## 참고 프로젝트

[LangGraph](https://github.com/langchain-ai/langgraph), [Retrieval Agent Template](https://github.com/langchain-ai/retrieval-agent-template), [Lawgent](https://github.com/WenzhuoXu/lawgent/blob/main/legal_helper/citations/validate.py), [lemini-pub](https://github.com/maantano/lemini-pub), [Starlette](https://github.com/encode/starlette), [pypdfium2](https://github.com/pypdfium2-team/pypdfium2), [RapidOCR](https://github.com/RapidAI/RapidOCR), [Pillow](https://github.com/python-pillow/Pillow), [Korean Law MCP](https://github.com/chrisryugj/korean-law-mcp)를 구현·API 참고에 사용했습니다. 각 프로젝트의 라이선스는 해당 저장소에서 확인합니다.
