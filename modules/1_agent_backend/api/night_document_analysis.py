"""Conditional night premium comparison across a roster, contract and payslip."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from importlib import import_module
import re

from .extraction_cache import load_extraction
from .file_store import authorized_file


def _text(document):
    return '\n'.join((document.get('data') or {}).get('masked_pages') or [])


def _amount(text, label):
    match = re.search(re.escape(label) + r'\s*\n?\s*([\d,]+)\s*원?', text)
    return int(match[1].replace(',', '')) if match else None


def analyze(payload):
    question = str(payload.get('question') or '')
    if not ('야간' in question and re.search(r'수당|임금', question)
            and re.search(r'누락|빠|미지급|차이|비교|대조|확인|얼마', question)):
        return None
    files = []
    for file_id in payload.get('file_ids') or []:
        path = authorized_file(file_id, (payload.get('file_access_tokens') or {}).get(file_id))
        if path is None:
            return None
        files.append((file_id, path))
    if len(files) != 3 or sum(path.suffix.lower() == '.xlsx' for _, path in files) != 1:
        return None
    roster_id, roster_path = next((item for item in files if item[1].suffix.lower() == '.xlsx'))
    documents = []
    for file_id, path in files:
        if file_id == roster_id:
            continue
        document = load_extraction(file_id, path)
        if document is None:
            document = import_module('3_analytics.extract').extract_document_facts(file_id, str(path))
        documents.append(document)
    kinds = {doc.get('data', {}).get('kind'): doc for doc in documents}
    if not {'contract', 'payslip'} <= kinds.keys():
        return None
    contract, payslip = kinds['contract'], kinds['payslip']
    rows, missing = [], []
    def row(status, item, detail):
        rows.append(f'[{status}] {item}: {detail}')
    try:
        sheets = import_module('3_analytics.office_readers').read_workbook(roster_path)
    except (OSError, ValueError, KeyError):
        return dict(status='needs_input', headline='근무표의 날짜·시간 열을 확인해야 합니다.',
                    answer='근무표를 읽지 못해 야간수당을 계산하지 않았습니다.',
                    summary=['[확인 필요] 근무표: 날짜·출근·퇴근·휴게 열을 읽을 수 있는 원본을 올려 주세요.'],
                    missing_inputs=['근무표 파일 형식과 셀 값을 확인해 주세요.'])
    candidates, names, rates, months, uncertain = [], set(), set(), set(), []
    for sheet in sheets:
        for header_index, header in enumerate(sheet['rows']):
            labels = {str(cell['value']).strip(): col for col, cell in header['cells'].items()}
            if not {'이름', '날짜', '출근', '퇴근', '휴게'} <= labels.keys():
                continue
            for record in sheet['rows'][header_index + 1:]:
                def cell(label):
                    entry = record['cells'].get(labels.get(label), {})
                    if entry.get('formula'):
                        uncertain.append(f'{sheet["name"]} {record["row"]}행 {label} 수식 셀 원본 확인')
                        return ''
                    return str(entry.get('value') or '').strip()
                day, start, end = cell('날짜'), cell('출근'), cell('퇴근')
                if not re.fullmatch(r'20\d{2}-\d{2}-\d{2}', day):
                    continue
                names.add(cell('이름'))
                months.add(day[:7])
                if '시급' in labels and cell('시급'):
                    rates.add(cell('시급').replace(',', ''))
                if not re.fullmatch(r'(?:[01]?\d|2[0-3]):[0-5]\d', start) or not re.fullmatch(r'(?:[01]?\d|2[0-3]):[0-5]\d', end):
                    uncertain.append(f'{day} 출퇴근 시각 확인')
                    continue
                start_min = int(start[:2])*60 + int(start[3:])
                end_min = int(end[:2])*60 + int(end[3:])
                if end_min <= start_min:
                    uncertain.append(f'{day} 익일 퇴근 여부 확인')
                    continue
                night = max(0, min(end_min, 1440)-max(start_min, 1320))
                if night:
                    note = cell('비고') if '비고' in labels else ''
                    stated = re.search(r'야간\s*(?:근무)?\s*(\d+(?:\.\d+)?)\s*시간', note)
                    if not stated or Decimal(stated[1])*60 != night:
                        uncertain.append(f'{day} 야간 구간과 휴게시간 원본 확인')
                    candidates.append((day, night, sheet['name'], record['row']))
            break
    contract_facts = (contract.get('data') or {}).get('facts') or []
    contract_periods = [str(fact.get('value') or '') for fact in contract_facts
                        if fact.get('field') == 'contract_period']
    rate_values = {str(fact.get('value', '')).replace(',', '') for fact in contract_facts
                   if fact.get('field') in {'hourly_wage', 'base_hourly_wage'}}
    contract_rate = int(next(iter(rate_values))) if len(rate_values) == 1 and next(iter(rate_values)).isdigit() else None
    payslip_text = _text(payslip)
    payslip_rate = _amount(payslip_text, '통상시급')
    paid = _amount(payslip_text, '야간근로수당')
    period_match = re.search(r'(20\d{2})\s*년\s*(\d{1,2})\s*월분\s*(?:급여|임금)명세서', payslip_text)
    period = f'{period_match[1]}-{int(period_match[2]):02d}' if period_match else None
    if len(names) != 1 or not next(iter(names), ''):
        missing.append('근무표의 대상 근로자를 한 명으로 확인해 주세요.')
    if len(months) != 1 or not period or months != {period}:
        missing.append('근무표와 명세서의 귀속월이 같은지 확인해 주세요.')
    if not contract_periods or not all(re.fullmatch(r'20\d{2}-\d{2}-\d{2}', day)
                                       and any(start <= day <= end for start, end in
                                               re.findall(r'(20\d{2}-\d{2}-\d{2})\s*[~～-]\s*(20\d{2}-\d{2}-\d{2})',
                                                          '\n'.join(contract_periods)))
                                       for day, _, _, _ in candidates):
        missing.append('근무일이 계약서 적용 기간에 포함되는지 확인해 주세요.')
    size = re.search(r'상시근로자\s*수\s*(\d+)\s*명', _text(contract))
    if not size or int(size[1]) < 5:
        missing.append('야간 가산 적용을 위한 상시 근로자 수를 확인해 주세요.')
    if contract_rate is None or len(rates) != 1 or str(contract_rate) not in rates or payslip_rate != contract_rate:
        missing.append('계약서·근무표·명세서의 통상시급이 일치하는지 확인해 주세요.')
    if paid is None:
        missing.append('명세서의 야간근로수당 지급액을 확인해 주세요.')
    missing.extend(uncertain)
    night_minutes = sum(minutes for _, minutes, _, _ in candidates)
    row('확인', '근무표 야간근로', ', '.join(f'{day} {minutes//60}시간 {minutes%60}분 ({sheet} {number}행)'
                                  for day, minutes, sheet, number in candidates) or '기록 없음')
    row('확인', '통상시급', f'계약서 {contract_rate or "미확인"}원 · 근무표 {", ".join(sorted(rates)) or "미확인"}원 · 명세서 {payslip_rate or "미확인"}원')
    row('확인', '명세서 야간근로수당', f'{paid:,}원' if paid is not None else '미확인')
    if not candidates:
        missing.append('근무표에서 22:00 이후의 근무기록을 확인하지 못했습니다.')
    if missing:
        row('확인 필요', '계산 조건', ' · '.join(dict.fromkeys(missing)))
    expected = (int((Decimal(night_minutes) / 60 * Decimal(contract_rate) * Decimal('0.5'))
                    .quantize(Decimal(1), rounding=ROUND_HALF_UP)) if contract_rate is not None else None)
    if expected is not None:
        row('조건부 추정', '야간 가산액', f'{night_minutes//60}시간 {night_minutes%60}분 × {contract_rate:,}원 × 50% = {expected:,}원')
    difference = max(0, expected-paid) if expected is not None and paid is not None else None
    if difference is not None:
        row('조건부 추정', '명세서 대비 차이', f'{expected:,}원 − {paid:,}원 = {difference:,}원')
    conclusion = (f'야간근로수당 차이는 조건부로 {difference:,}원입니다.' if difference is not None
                  else '야간근로수당 차이를 계산할 근거가 부족합니다.')
    if missing:
        conclusion += ' 확인이 필요한 조건이 있어 미지급액으로 확정하지 않았습니다.'
    else:
        conclusion += ' 실제 지급 여부와 휴게시간은 원본 대조가 필요합니다.'
    row('법령 확인 필요', '법적 근거',
        '근로기준법 제56조 제3항은 22:00~다음 날 06:00의 야간근로에 통상임금 50% 이상 가산을 규정합니다. '
        '계약서에도 제56조가 기재돼 있으나 요청 기준일의 공식 조문 조회는 별도로 확인해야 합니다.')
    return dict(status='partial', headline=conclusion, answer=conclusion, summary=rows,
                missing_inputs=list(dict.fromkeys(missing)), law_lookup_status='unavailable',
                overall_assessment='needs_review', cautions=[
                    '근무표 비고의 야간시간과 실제 휴게시간을 원본에서 대조하세요.',
                    '개인정보가 마스킹돼 있어 세 문서의 대상 근로자가 같은지 원본에서 확인하세요.'])
