"""Compare only amounts that can be identified in both uploaded documents."""
from __future__ import annotations

import re
from importlib import import_module
from typing import Any


def eligible(state: dict[str, Any]) -> bool:
    question = state.get("payload", {}).get("question", "")
    if not re.search(r"비교|대조|분석", question):
        return False
    documents = state.get("documents") or {}
    return 2 <= len(documents) <= 3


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
    for fact in data.get("facts") or []:
        if fact.get("field") == "hourly_wage":
            amount = _amount(fact.get("value"))
            if amount is not None:
                return amount, "시급"
    match = re.search(r"시급\s*[:：]?\s*(\d[\d,]*)\s*원", text)
    if match:
        return _amount(match.group(1)), "시급"
    return None, ""


def _contract_start(data: dict[str, Any]) -> str:
    text = "\n".join(data.get("masked_pages") or [])
    match = re.search(r"(?:근로계약기간|계약기간|근로개시일)[^\n]{0,40}?(20\d{2})\s*년\s*(\d{1,2})\s*월", text)
    return f"{match.group(1)}-{int(match.group(2)):02d}" if match else ""


def payslip_period(parsed: dict[str, Any], data: dict[str, Any]) -> str:
    period = (parsed.get("기본정보") or {}).get("귀속연월") or ""
    if period:
        return str(period)[:7]
    text = "\n".join(data.get("masked_pages") or [])
    match = re.search(r"(20\d{2})\s*년\s*(\d{1,2})\s*월\s*(?:임금|급여)\s*명세서", text)
    return f"{match.group(1)}-{int(match.group(2)):02d}" if match else ""


def review(state: dict[str, Any]) -> dict[str, Any]:
    if len(state["documents"]) != 2 or {doc.data.get("kind") for doc in state["documents"].values()} != {"contract", "payslip"}:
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
    elif wage_label == "시급":
        headline = "계약서의 시급과 급여명세서의 월 기본급을 확인했습니다."
        detail = (f"계약서 시급 {salary:,}원, 급여명세서 기본급 {base:,}원입니다. "
                  "단위가 달라 해당 월의 유급 근로시간을 확인한 뒤 환산해야 금액을 대조할 수 있습니다.")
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
