# M2 인수인계

김지훈 · `feature/jihun` · 담당 범위 `modules/2_data_search/`

## 이번 변경

- 법제처 API 응답은 XML 파싱과 응답 검증이 끝난 뒤 캐시에 저장합니다. 이전 조회의 잘못된 XML이나 거부 응답이 다음 조회에 재사용되는 문제를 막았습니다.
- 평가기는 `verified` 조문만 적중으로 집계하고, 복합 질문에서는 필요한 조문을 모두 찾았는지와 누락된 조문을 출력합니다.
- 일상어 보강은 `--ab-plain-language` 평가 옵션으로 비교할 수 있습니다. 근로조건 서면 교부, 재직 중 임금체불, 해고예고, 이전 직장의 퇴직 후 임금 정산 표현을 처리합니다. 다른 쟁점과 섞이기 쉬운 단서는 절과 대상 회사의 문맥을 확인합니다. 팀 서비스는 기존 기본 검색을 사용합니다.

## 모듈 연결

```mermaid
flowchart LR
    UI["M4 대화·근거 화면"] -->|분석·법령 조회 요청| Agent["M1 API·Agent"]
    Agent -->|질문·기준일·허용된 문서 용어| Law["M2 법령·판례 검색"]
    Law -->|시행 판본·사례 조회| Official["법제처 API"]
    Official -->|검증할 XML| Law
    Law -->|검증된 조문·쟁점·계산 계획| Agent
    Agent -->|첨부 문서 추출·승인 후 계산| Analytics["M3 문서·계산 Tool"]
    Analytics -->|마스킹된 문서 사실·계산 결과| Agent
    Agent -->|쟁점·법령 근거·계산 결과| UI
```

| 연결 | 관련 코드 | 확인할 값 |
| --- | --- | --- |
| M1 → M2 | [M1 도구 등록](../1_agent_backend/agent/tools.py), [Agent 법령 조회](../1_agent_backend/agent/workflow.py), [M2 검색](search.py), [조문·판례 조회](fetch.py) | `search_law_articles`에는 질문·기준일·분류가 들어갑니다. 분석 흐름은 `include_cases=True`를 사용합니다. M2 Tool 공통 키는 `status`, `data`, `sources`, `missing_inputs`, `error`입니다. |
| M2 → M1 | [근거 연결](issue_links.py), [공통 응답 모델](../1_agent_backend/schemas/contracts.py) | `data.issue_links`에서 질문 구절, 근거, 확인 질문, 사례가 같은 쟁점에 연결되는지 확인합니다. `sources[].verified`와 시행일을 확인하고 `data.warnings`는 부분 조회 실패 여부를 보는 데 사용합니다. |
| M1 ↔ M3 | [문서 문맥](../1_agent_backend/agent/document_context.py), [M2 계산 준비](calculation_requirements.py), [M1 계산 호출](../1_agent_backend/agent/graph.py), [M3 계산](../3_analytics/calc.py) | M1이 M3에서 받은 문서 사실을 바탕으로 M2에 허용된 검색어를 전달합니다. M2의 `data.analytics_plan`은 계산 제안입니다. M1이 검토 승인과 입력을 확인한 뒤 전체 `law_result`를 M3에 넘기며, M3는 기준일과 검증된 근거를 확인합니다. |
| M4 ↔ M1 | [M4 요청·화면 처리](../4_frontend/web/app.js), [M1 라우터](../1_agent_backend/api/router.py), [통합 앱](../app.py) | 분석 화면은 `POST /v1/analyze/stream`의 분석 결과를 사용합니다. 법령 화면은 `GET /v1/laws/search`와 `GET /v1/precedents`의 조문·사례·공식 링크를 사용합니다. |

## 확인 절차

저장소 루트에서 실행합니다. 모의 XML 테스트와 평가셋 지문 검사는 법제처 인증 없이 실행할 수 있습니다.

```powershell
python -B -m unittest modules.2_data_search.test_data_search modules.2_data_search.test_document_pipeline modules.2_data_search.evaluation.test_evaluate
python -B -m modules.2_data_search.evaluation.evaluate --validate
```

실조회에서는 `modules/2_data_search/.env` 또는 루트 `.env`에 `LAW_API_OC`를 설정합니다. 팀 요구사항을 설치한 환경에서 `python -m uvicorn modules.app:app --host 127.0.0.1 --port 8005`로 구동하고 아래 흐름을 확인합니다.

1. `/ui/`에서 ‘근로기준법 제56조도 궁금하고 회사에서 태움을 당했어요.’를 입력합니다. 분석의 `issue_links`와 화면의 근거 보기에서 제56조와 제76조의2가 각각의 쟁점에 연결되는지 대조합니다.
2. 법령 검색에서 같은 기준일과 `근로기준법 제56조`를 조회한 뒤 조문 원문 링크와 판례·해석례 상태를 확인합니다. 법제처 키나 호출 권한이 없으면 `status`, `error` 또는 `data.warnings`를 먼저 확인합니다.
3. 합성 급여명세서를 첨부하고 문서 사실과 쟁점 근거가 이어지는지 확인합니다. 계산 입력이 부족할 때는 확인 질문이 나오고, 검토 승인과 필수 입력이 갖춰졌을 때 계산 결과가 표시되는지 확인합니다.

일상어 9문항의 기본·보강 비교는 아래 명령으로 실행합니다. 오탐 대조 문항은 별도 평가셋에 있습니다. [일상어 9문항](evaluation/plain_language_qa.json) · [오탐 대조 12문항](evaluation/plain_language_false_positive_qa.json)

```powershell
python -B -m modules.2_data_search.evaluation.evaluate --ab-plain-language --reference-date 2026-12-10 --limit 8
```

## 이전 실조회 기준선

기준일 2026-12-10, 상위 8개, 로컬 의미 모델 미사용 조건의 M2 법제처 실조회 결과입니다. 일상어 9문항의 1위 적중은 `2/9 → 8/9`, 오탐 대조 12문항은 `11/12 → 12/12`였습니다. 이전 직장의 퇴직 후 임금 정산은 상위 8개 밖에서 검증된 제36조 1위로 올라갔습니다. 블라인드 60문항에서는 반환 순서가 모두 같았고, 신규 오탐과 핵심 조문 순위 하락은 0건이었습니다. 해당 블라인드 문항에는 보강 규칙이 발동하지 않았습니다.
