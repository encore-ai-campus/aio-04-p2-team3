"""Compare only amounts that can be identified in both uploaded documents."""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from importlib import import_module
from typing import Any


def _task(state):
    payload = state.get('payload') or {}
    question = payload.get('_latest_answer') or payload.get('question', '')
    focus = state.get('question_focus') or {}
    if focus.get('document_task'):
        return focus['document_task']
    if focus.get('skill') == 'work_hours':
        return 'sum_attendance'
    if focus.get('skill') in {'wage', 'wage_statement'} or re.search(r'월급|입금|돈.{0,6}받', question):
        return 'reconcile_pay'
    return 'compare_terms' if re.search(r'비교|대조|분석', question) else 'other'


def _has_attendance(doc):
    return bool(doc.data.get('attendance') or any(
        f.get('field') == 'attendance_total_hours' for f in doc.data.get('facts', [])))


def eligible(state: dict[str, Any]) -> bool:
    documents = state.get("documents") or {}
    task = _task(state)
    if any(_has_attendance(doc) for doc in documents.values()):
        if task in {'sum_attendance', 'reconcile_pay'}:
            return True
    return len(documents) >= 2 and task in {'reconcile_pay', 'compare_terms'}


def _amount(value: Any) -> int | None:
    match = re.search(r"\d[\d,]*", str(value or ""))
    return int(match.group().replace(",", "")) if match else None


def _contract_wage(data: dict[str, Any]) -> tuple[int | None, str]:
    for fact in data.get("facts") or []:
        if fact.get("field") in {"monthly_salary", "base_salary"}:
            amount = _amount(fact.get("value"))
            if amount is not None:
                return amount, "월 기본급"
    text = "\n".join(data.get("masked_pages") or [])
    match = re.search(r"월\s*\(\s*일\s*[,，]\s*시간\s*\)\s*급\s*[:：]?\s*(\d[\d,]*)\s*원", text)
    if match:
        return _amount(match.group(1)), "월(일, 시간)급(단위 선택 미확인)"
    return None, ""


def _contract_start(data: dict[str, Any]) -> str:
    text = "\n".join(data.get("masked_pages") or [])
    match = re.search(r"(?:근로계약기간|근로개시일)[^\n]{0,24}?(20\d{2})\s*년\s*(\d{1,2})\s*월", text)
    return f"{match.group(1)}-{int(match.group(2)):02d}" if match else ""


def payslip_period(parsed: dict[str, Any], data: dict[str, Any]) -> str:
    period = (parsed.get("기본정보") or {}).get("귀속연월") or ""
    if period:
        return str(period)[:7]
    text = "\n".join(data.get("masked_pages") or [])
    match = re.search(r"(20\d{2})\s*년\s*(\d{1,2})\s*월\s*(?:임금|급여)\s*명세서", text)
    return f"{match.group(1)}-{int(match.group(2)):02d}" if match else ""


def review(state: dict[str, Any]) -> dict[str, Any]:
    task = _task(state)
    if task in {'reconcile_pay', 'sum_attendance'} and any(
            _has_attendance(doc) for doc in state['documents'].values()):
        return _attendance_review(state, task)
    if (len(state["documents"]) != 2 or
            {doc.data.get('kind') for doc in state['documents'].values()} != {'contract', 'payslip'}):
        return _review_documents(state)
    documents = state["documents"]
    contract = next(doc for doc in documents.values() if doc.data.get("kind") == "contract")
    payslip = next(doc for doc in documents.values() if doc.data.get("kind") == "payslip")
    facts = contract.data.get("facts") or []
    salary, wage_label = _contract_wage(contract.data)
    extractor = import_module("3_analytics.payslip_v2.extractor")
    parsed = extractor.extract_payslip(payslip.model_dump())
    base = next((item["금액"] for item in parsed.get("지급", []) if item.get("항목") == "기본급"), None)
    period = payslip_period(parsed, payslip.data)
    contract_period = next((str(fact.get("value") or "") for fact in facts
                            if fact.get("field") == "contract_period"), "")
    contract_start = _contract_start(contract.data)
    if salary is None or base is None:
        headline = "계약서와 급여명세서의 기본급을 대조할 수 없습니다."
        detail = "계약서의 월 기본급 또는 급여명세서의 기본급을 확인하지 못했습니다. 두 문서의 해당 항목을 원본에서 확인해 주세요."
        status = "partial"
    elif period and ((contract_start and period[:7] < contract_start) or
                     (contract_period and period[:4] not in contract_period)):
        headline = "두 문서에 임금 금액은 있지만 적용 기간이 달라 직접 대조할 수 없습니다."
        detail = (f"계약서 {wage_label} {salary:,}원, 급여명세서 기본급 {base:,}원입니다. "
                  f"계약서 근로개시 {contract_start or contract_period}, 명세서 귀속연월 {period}입니다. "
                  "같은 근로자·적용 기간의 자료인지 확인해 주세요.")
        status = "partial"
    elif wage_label != "월 기본급":
        headline = "두 문서의 임금 금액을 찾았지만 임금 단위를 확인해야 합니다."
        detail = (f"계약서 {wage_label} {salary:,}원, 급여명세서 월 기본급 {base:,}원입니다. "
                  "계약서에서 월급·일급·시급 중 어떤 항목에 표시했는지 확인해야 금액을 직접 비교할 수 있습니다.")
        status = "partial"
    elif salary == base:
        headline = "계약서의 월 기본급과 급여명세서의 기본급이 일치합니다."
        detail = f"두 문서에 각각 {salary:,}원으로 기재되어 있습니다. 실제 지급 여부는 입금 내역으로 별도 확인해야 합니다."
        status = "completed"
    else:
        headline = "계약서의 월 기본급과 급여명세서의 기본급이 다릅니다."
        detail = f"계약서 {salary:,}원, 급여명세서 {base:,}원으로 차이는 {base-salary:+,}원입니다. 근무 기간·시간·계약 변경 여부를 확인해야 지급 부족 여부를 판단할 수 있습니다."
        status = "partial"
    response = dict(state["response"])
    response.update(status=status, headline=headline, answer=f"{headline} {detail}",
                    summary=[detail], missing_inputs=[], matched_issues=[])
    return response


def _duration(minutes):
    hours, remainder = divmod(minutes, 60)
    return f'{hours}시간' + (f' {remainder}분' if remainder else '')


def _stated_total(doc, fid, period):
    facts = [dict(f, file_id=fid) for f in doc.data.get('facts', [])
             if f['field'] in {'attendance_period', 'attendance_total_hours'}]
    periods = {f['value'] for f in facts if f['field'] == 'attendance_period'}
    hours = {str(f['value']).removesuffix('시간').strip() for f in facts
             if f['field'] == 'attendance_total_hours' and
             (f.get('unit') in {'시간', 'h'} or '시간' in str(f['value']))}
    if len(hours) != 1 or len(periods) > 1 or (period and periods != {period}):
        return '요청한 기간에 해당하는 근무기록 합계를 하나로 특정할 수 없습니다.', facts, False
    return f"근무기록의 {next(iter(periods), '기간 미표기')} 집계란에는 총 {hours.pop()}시간이 기재되어 있습니다.", facts, True


def _attendance_review(state, task):
    from .display_language import field_label
    docs = state['documents']
    evidence, lines, totals = [], [], []
    focus = state.get('question_focus') or {}
    period = focus.get('period')
    partial = False
    for fid, doc in docs.items():
        all_rows = doc.data.get('attendance') or []
        rows = all_rows
        if not rows:
            if _has_attendance(doc):
                conclusion, sources, complete = _stated_total(doc, fid, period)
                lines.append(conclusion)
                evidence.extend(sources)
                partial |= not complete
            continue
        if period:
            if re.fullmatch(r'\d{4}-\d{2}(?:-\d{2})?', period):
                rows = [r for r in rows if r['date'].startswith(period)]
            elif re.fullmatch(r'\d{4}-\d{2}-\d{2}\s*~\s*\d{4}-\d{2}-\d{2}', period):
                start, end = map(str.strip, period.split('~'))
                rows = [r for r in rows if start <= r['date'] <= end]
            else:
                rows = []
        if not rows:
            lines.append('요청한 기간을 근무표 날짜와 연결하려면 시작일과 종료일이 필요합니다.')
            partial = True
            continue
        days = [r['date'] for r in rows]
        if any(r['multiple_workers'] for r in rows) or len(days) != len(set(days)):
            lines.append('여러 사람 또는 같은 날짜의 기록이 있어 개인별 근무시간을 구분해야 합니다.')
            partial = True
            continue
        weeks = defaultdict(int)
        for r in rows:
            page = r['page']
            evidence.append(dict(file_id=fid, page=page, location_basis='office_block', field='work_hours',
                display_label=f"근무표 {r['row']}행", value=_duration(r['minutes']) if r['minutes'] is not None else '미확인',
                raw_text=doc.data['masked_pages'][page-1], needs_review=True))
            if r['minutes'] is not None:
                weeks[date.fromisoformat(r['date']).isocalendar()[:2]] += r['minutes']
        if any(r['minutes'] is None for r in rows):
            lines.append('출퇴근·휴게 또는 실근로시간을 판독하지 못한 행이 있어 기간 전체 합계를 확정할 수 없습니다.')
            partial = True
            continue
        start, end = min(days), max(days)
        minutes = sum(weeks.values())
        # Compare monthly pay only to all available records for that payroll month.
        # A weekly follow-up must never divide the month's pay by one week's hours.
        for month in sorted({day[:7] for day in days}):
            monthly = [r for r in rows if r['date'][:7] == month]
            if len(monthly) == sum(r['date'][:7] == month for r in all_rows):
                month_days = [r['date'] for r in monthly]
                totals.append((min(month_days), max(month_days), sum(r['minutes'] for r in monthly)))
        lines.append(f'근무표의 {start}부터 {end}까지 기록된 실근로시간은 총 {_duration(minutes)}입니다.')
        if task == 'reconcile_pay':
            excess = sum(max(0, value - 40*60) for value in weeks.values())
            if excess:
                lines.append(f'월요일부터 일요일까지 주별로 합산하면 40시간을 넘은 부분은 모두 {_duration(excess)}입니다.')

    if task == 'reconcile_pay':
        extractor = import_module('3_analytics.payslip_v2.extractor')
        statements = [(fid, d, payslip_period(extractor.extract_payslip(d.model_dump()), d.data))
                      for fid, d in docs.items() if d.data.get('kind') == 'payslip']
        rate_facts = []
        for fid, doc in docs.items():
            if doc.data.get('kind') == 'contract':
                rates = [f for f in doc.data.get('facts', []) if f['field'] == 'hourly_wage']
                periods = [f['value'] for f in doc.data.get('facts', []) if f['field'] == 'contract_period']
                rate_facts.extend((f['value'], periods) for f in rates)
                evidence.extend(dict(f, file_id=fid) for f in rates)
        if not statements:
            lines.append('근무시간에 대응하는 지급액을 대조하려면 같은 기간의 임금명세서가 필요합니다.')
        for fid, doc, month in statements:
            amounts = defaultdict(set)
            for fact in doc.data.get('facts') or []:
                if fact['field'] in {'base_salary','gross_pay','deductions','net_pay','overtime_pay','night_pay','holiday_pay'}:
                    amount = str(fact['value']).replace(',', '').removesuffix('원').strip()
                    if amount.isdecimal():
                        amounts[fact['field']].add(int(amount))
                        evidence.append(dict(fact, file_id=fid))
            displayed = [f'{field_label(field)} ' + ' / '.join(f'{n:,}원' for n in sorted(values))
                         for field, values in amounts.items()]
            lines.append(f"{month or '귀속월 미확인'} 명세서 기재액은 " +
                         (', '.join(displayed) + '입니다.' if displayed else '판독되지 않았습니다.'))
            matching = [(s, e, m) for s, e, m in totals if s[:7] == e[:7] == month]
            if len(matching) != 1 or sum(other_month == month for _, _, other_month in statements) != 1:
                lines.append('동일 기간의 근무표와 명세서를 한 쌍으로 특정할 수 없어 금액 대조를 유보합니다.')
                continue
            start, end, minutes = matching[0]
            paid_hours = [f for f in doc.data.get('facts', []) if f['field'] == 'paid_hours'
                          and re.fullmatch(r'\d+(?:\.\d+)?(?:\s*시간)?', str(f['value'])) and
                          (f.get('unit') in {'시간', 'h'} or '시간' in str(f['value']))]
            if paid_hours:
                evidence.extend(dict(f, file_id=fid) for f in paid_hours)
                hours = ', '.join(dict.fromkeys(str(f['value']).removesuffix('시간').strip() for f in paid_hours))
                lines.append(f'근무표에는 {_duration(minutes)}, 명세서 기본급 산정에는 {hours}시간이 기재되어 있습니다.')
            rates = {int(v) for v, periods in rate_facts if str(v).isdecimal() and any(
                len(span := re.split(r'\s*[~∼]\s*', p)) == 2 and span[0] <= start <= end <= span[1] for p in periods)}
            if len(rates) == 1 and len(amounts['base_salary']) == 1:
                rate = rates.pop()
                numerator = rate * minutes
                if numerator % 60 == 0:
                    base = numerator // 60
                    comparison = '일치합니다' if base in amounts['base_salary'] else '차이가 있습니다'
                    lines.append(f'같은 근로자의 자료라면 기록된 시간에 계약 시급 {rate:,}원을 곱한 단순 기본임금은 {base:,}원으로, 명세서 기본급과 {comparison}.')
            else:
                if len(amounts['base_salary']) == 1 and minutes:
                    amount = next(iter(amounts['base_salary']))
                    lines.append(f"해당 근로자의 귀속월 근무기록이 모두 포함됐다면, 기본급을 {_duration(minutes)}으로 나눈 값은 시간당 약 {round(amount * 60 / minutes):,}원입니다. 계약 시급과 유급시간 포함 여부를 확인해야 기본급이 맞는지 판단할 수 있습니다.")
                else:
                    lines.append('기본급을 검산하려면 해당 기간에 적용된 시급과 기본급 산정 기준이 필요합니다.')
        if statements:
            lines.append('수당까지 모두 지급됐는지는 항목별 산정 내역과 적용 조건을, 실제 입금액은 계좌 거래내역을 대조해야 합니다.')
        partial = True
    response = dict(state['response'])
    headline = lines[0]
    if task == 'reconcile_pay' and statements:
        headline = next((line for line in lines if '단순 기본임금은' in line or '명세서 기재액은' in line), headline)
    response.update(status='partial' if partial else 'completed', headline=headline, answer=' '.join(lines),
                    summary_items=[], matched_issues=[dict(issue_id=1,
                        title='근무시간과 임금 대조' if task == 'reconcile_pay' else '근무시간 집계',
                        document_evidence=evidence, law_refs=[])])
    return response


def _review_documents(state: dict[str, Any]) -> dict[str, Any]:
    documents = list(state["documents"].values())
    labels = {"contract": "근로계약서", "payslip": "임금명세서", "unknown": "기타 문서"}
    fields = {"contract_period": "계약 기간", "work_hours": "근로시간",
              "break_time": "휴게시간", "hourly_wage": "시급",
              "monthly_salary": "월 기본급", "base_salary": "월 기본급",
              "workplace": "근무 장소", "working_days": "근무 요일"}
    values: dict[str, list[tuple[str, str]]] = {}
    rows = []
    for index, doc in enumerate(documents, 1):
        kind = doc.data.get("kind")
        label = f"{'근무표' if kind == 'unknown' and doc.data.get('source_format') == 'xlsx' else labels.get(kind, '기타 문서')} {index}"
        found = False
        for fact in doc.data.get("facts") or []:
            field = fact.get("field")
            if field in fields and fact.get("value"):
                values.setdefault(fields[field], []).append((label, str(fact["value"])))
                found = True
        if doc.data.get("kind") == "payslip":
            parsed = import_module("3_analytics.payslip_v2.extractor").extract_payslip(doc.model_dump())
            for item in parsed.get("지급") or []:
                if item.get("항목") == "기본급" and item.get("금액") is not None:
                    values.setdefault("월 기본급", []).append((label, f"{item['금액']:,}원"))
                    found = True
            period = (parsed.get("기본정보") or {}).get("귀속연월")
            if period:
                values.setdefault("귀속연월", []).append((label, str(period)))
                found = True
            text = "\n".join(doc.data.get("masked_pages") or [])
            if not found:
                base = re.search(r"기본급\s*\n?\s*([\d,]+)", text)
                period = re.search(r"귀속연월\s*\n?\s*(20\d{2})\s*년\s*(\d{1,2})\s*월", text)
                if base:
                    values.setdefault("월 기본급", []).append((label, f"{int(base[1].replace(',', '')):,}원"))
                    found = True
                if period:
                    values.setdefault("귀속연월", []).append((label, f"{period[1]}-{int(period[2]):02d}"))
                    found = True
        if not found:
            rows.append(f"[확인 필요] {label}: 비교할 항목을 자동 추출하지 못했습니다. 원본을 확인해 주세요.")
        if getattr(doc, "status", None) == "error":
            rows.append(f"[확인 필요] {label}: 일부 내용을 읽지 못했습니다. 원본을 확인해 주세요.")
    compared = differences = 0
    for field, entries in values.items():
        detail = ", ".join(f"{label} {value}" for label, value in entries)
        if len(entries) < 2:
            rows.append(f"[확인 필요] {field}: {detail}. 다른 문서의 같은 항목은 확인되지 않았습니다.")
            continue
        compared += 1
        normalized = {re.sub(r"[\s,원]", "", value) for _, value in entries}
        status = "일치" if len(normalized) == 1 else "차이 있음"
        differences += status == "차이 있음"
        rows.append(f"[{status}] {field}: {detail}")
    if not values:
        rows.append("[확인 필요] 비교 항목: 문서에서 공통으로 확인할 항목을 추출하지 못했습니다.")
    if len(documents) < len(state.get("payload", {}).get("file_ids") or []):
        rows.append("[확인 필요] 첨부 문서: 일부 파일의 판독 결과가 없어 비교에서 제외됐습니다.")
    conclusion = (f"공통 항목 {compared}개 중 {differences}개에서 기재 내용이 다릅니다."
                  if compared else "문서 간 같은 항목을 확인하지 못해 일치 여부를 판단할 수 없습니다.")
    response = dict(state["response"])
    response.update(status="partial" if differences or not compared else "completed",
                    headline=conclusion, answer=conclusion, summary=rows,
                    overall_assessment="needs_review")
    return response
