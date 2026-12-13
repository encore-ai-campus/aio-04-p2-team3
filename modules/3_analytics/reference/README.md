# 공식 서식 자료와 RAG 준비 데이터

원본 출처는 고용노동부의 2025-03-07 게시물입니다.
https://www.moel.go.kr/policy/policydata/view.do?bbs_seq=20250300356
2026-12-07 공식 첨부를 다시 다운로드하여 기존 원본과 해시가 동일함을 확인했습니다.
더 최근의 고용노동부 일반 배포본은 확인하지 못했습니다. 게시일을 법령 시행일로 취급하지 않습니다.
기관·업종별 별도 서식 전체의 최신성을 검증했다는 의미는 아닙니다.

## 보관 자료

- general_contract_moel_2025.hwp: 게시물의 공식 첨부 원본.
- contract_forms_moel_2025.txt: 해당 HWP에서 추출한 5종 계약서와 친권자 동의서.
- contract_forms_catalog.json: 유형별 제목·문단 범위·절 번호·원문 해시.
- template_chunks.jsonl: 서식·절 단위의 검색 준비용 61개 조각.
- minimum_wage_rates.json: 2026년 적용 시급과 확정된 2027년 적용 시급·효력 기간·출처.
- minimum_wage_decisions.html: 최저임금위원회 공식 연도별 결정 현황 원문. 해시로 확인.
- calculation_sources.json: 계산 산식 조사에 사용한 공식 출처와 범위.
- payslip_sources.json: 급여명세서 기재 항목의 공식 참고 자료.

이전 기관용 PDF·텍스트·source.json과 중복 일반 작성 안내 HTML·텍스트·출처 JSON은
삭제했습니다. 분석과 검색은 위 최신 확인 원본·동일 원문 파생 데이터에만 의존합니다.

HWP 텍스트는 일회성 준비 도구로 OLE BodyText의 PARA_TEXT 레코드를 읽어,
압축을 해제하고 HWP 제어코드를 제거한 UTF-16LE 문자열입니다.
추출 준비에 olefile을 사용했으나 제품 실행에는 필요하지 않습니다.
페이지·표 배치를 복원한 결과가 아니므로 page는 null입니다.
동의서 인적사항의 완성도 점검과 단시간 표 셀의 자동 대응은 구현하지 않았습니다.
기관용 PDF나 2019년 서식은 보관하지 않습니다.
외국인·농축산업 등 이번 2025 첨부에 없는 서식은 지원 대상으로 표시하지 않습니다.
