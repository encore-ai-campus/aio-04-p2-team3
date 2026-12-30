# OpenAI 문서·대화·법령 연결 검증

검증일: 2026-12-14. 테스트 Python: `.venv312/Scripts/python.exe`.

## 변경 내용

- 환경변수와 루트/기존 모듈 `.env`를 공통으로 읽는다. 기존 키 파일은 변경하지 않았다.
- OpenAI가 질문·최근 대화·상담 사실에서 주제와 요청을 구조화한다. 모델이 제안한 사실은 원문 근거를 확인하고 미확인 상태로 관리한다.
- 업로드와 상담의 문서 분석을 같은 함수로 연결했다. 텍스트는 마스킹 후 분석하고, 스캔·이미지는 시각 입력으로 복구한다. 로컬 OCR 작업 자체가 실패한 경우도 지원한다.
- 모델 후보값은 페이지·원문 인용·값을 대조한다. 시각 전사는 원본 확인 대상으로 표시한다. 충돌값과 기존 로컬 결과를 보존한다.
- 질문·문서 근거·조회한 법령·현재 계산 결과로 최종 답변을 생성한다. 출처 ID는 스키마의 허용값으로 제한한다. 미확인 인용·수치가 나오면 한 번 보정하고 재실패 시 기본 답변을 유지한다.
- 설명 요청에 대해 불필요한 임금 계산 입력을 요구하지 않도록 구분했다.
- 최근 사용자/답변은 기존 마스킹 세션에 최대 8개, 메시지당 1,500자로 보관한다. 상담 DB에는 질문 원문을 새로 저장하지 않는다.
- 실패한 OpenAI 분석 캐시는 재시도한다. 모델 설정 변경 시 캐시를 무효화한다.

## 법령 조회 원인

실제 법제처 인증과 조문 조회는 성공했다. 인증 실패로 재현되지는 않았다.

기준일을 생략한 분석 요청이 빈 문자열을 법령 모듈에 전달해 `missing_input(reference_date)`로 중단되는 문제를 재현했다. 생략 시 한국의 오늘 날짜를 사용하고 기존 상담에서는 기존 기준일을 유지하도록 수정했다. 직접 법령 검색과 별도 근무표 경로도 날짜 기본값을 보완했다.

법령 검색/상세 조회의 모듈 이름이 달라 공식 클라이언트와 캐시가 두 번 로드되는 문제를 통일했다. 앱 라우터 역시 `modules.1_agent_backend`와 `1_agent_backend`가 별도로 로드되던 경로를 통일했다. 이 중복은 테스트 대체 함수가 실제 앱에 적용되지 않고 실제 외부 조회가 실행되는 문제도 만들었다.

HTTP 401/403, 호출 한도 429, 기타 HTTP 오류를 구분한다. 오류 메시지에 인증값이나 요청 URL을 넣지 않는다.

## 실행 결과

실제 외부 API 검증에는 합성 문서만 사용했다.

- 합성 DOCX 업로드 → OpenAI 항목 추출 → 실제 법령 조회 → 자연어 답변 → 생략된 후속 질문 처리: HTTP 200, 문서 분석 `completed`, 법령 `verified` 확인.
- 실제 법령 검색: 근로기준법 제56조 등의 공식 근거 조회 성공.
- 로컬 OCR 실패를 가정한 합성 PNG: 실제 OpenAI 시각 분석으로 시급 12,000원, 근로시간, 휴게시간 복구 성공. 추출값은 모두 원본 확인 대상으로 표시.
- 핵심 회귀 테스트: 243개 통과, 153개 하위 사례 통과. 이후 추가한 대화 이력·REST/스트리밍·후속 세션 변경의 별도 회귀 테스트도 69개 통과했다.
- 전체 M1 및 M2 법령 테스트 실행: 425개 통과, 15개 건너뜀, 3개 실패, 하위 사례 158개 통과.

전체 실행에 남은 실패:

1. `test_schedule_paid_hours_buttons_advance_instead_of_repeating`: 저장소에 없는 `modules/outputs/01a25d43-roster-test/근무표_변환.xlsx`에 의존한다.
2. `test_hangul_upload_continue_preserves_ui_and_privacy[.hwpx]`
3. `test_hangul_upload_continue_preserves_ui_and_privacy[.hwp]`

2·3은 `needs_input` 기대값에 대해 기존 근무표 경로가 잠정 계산 결과를 `partial`로 반환해서 실패한다. 이번 변경 전 workflow/tools 코드를 메모리에서 실행하는 비교에서도 동일하게 재현했다. 이 결과를 통과로 보고하지 않았다. 별도로 발견된 근무표 계산식의 법령 출처 유지 테스트는 앱 라우터 통일 후 통과했다.

## 재실행

```powershell
$env:PYTHONPATH = "$PWD/modules;$PWD"
.\.venv312\Scripts\python.exe -m modules.diagnose_integrations
.\.venv312\Scripts\python.exe -m modules.diagnose_integrations --live
```

`--live`는 합성 문서로 실제 외부 API를 호출하며 비용이 발생한다. 키 값은 출력하지 않는다.

오프라인 회귀 테스트에서는 실제 API 호출을 끈다.

```powershell
$env:M1_LANGUAGE_ENABLED = '0'
$env:M3_OPENAI_ENABLED = '0'
$env:M1_CASE_DB = "$PWD/modules/runtime/test-cases.sqlite3"
$env:M1_TRACE_DIR = "$PWD/modules/runtime/test-traces"
$env:M1_SESSION_DIR = "$PWD/modules/runtime/test-sessions"
$env:M1_UPLOAD_DIR = "$PWD/modules/runtime/test-uploads"
.\.venv312\Scripts\python.exe -m pytest modules/1_agent_backend/tests modules/2_data_search/test_data_search.py -q
```

실서비스를 실행할 새 터미널에서는 두 기능의 비활성화 환경변수를 제거하거나 `1`로 설정한다. 이 작업 환경의 `.venv`는 원래 Python 경로가 없어 실행되지 않았으며, `.venv312`로 검증했다.
