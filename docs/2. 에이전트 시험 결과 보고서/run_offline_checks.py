"""Offline component checks. No network, uploads, or production state writes."""
from pathlib import Path
from datetime import datetime, timezone
from copy import deepcopy
import importlib.util
import json
import sys

ROOT = Path(__file__).resolve().parents[2]

def load(name):
    path = ROOT / 'modules' / '1_agent_backend' / 'agent' / f'{name}.py'
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

guard = load('citation_guard')
policy = load('policy')
ref = {'law': '시험법', 'article': '제1조', 'verified': 'verified', 'summary': '시험용 근거입니다.'}

def response(description):
    return {'status': 'completed', 'summary_items': [{'topic_id': 1, 'description': description, 'law_refs': [ref]}],
            'matched_issues': [{'issue_id': 1, 'description': description}], 'missing_inputs': [], 'precedents': []}

cases = []
def check(case_id, title, input_data, expected, observed):
    cases.append({'id': case_id, 'title': title, 'input': input_data, 'expected': expected,
                  'observed': observed, 'passed': observed == expected})

check('T01', '근거에 있는 인용 허용', '시험법 제1조', [], guard.unsupported_citations('시험법 제1조', [ref], []))
check('T02', '근거에 없는 인용 감지', '시험법 제999조', ['시험법 제999조'], guard.unsupported_citations('시험법 제999조', [ref], []))
for cid, title, desc in [('T03', '미확인 인용 정제', '시험법 제999조를 확인하세요.'), ('T04', '새 금액 정제', '50000원을 지급합니다.')]:
    before = response(desc)
    after = guard.validate_response(deepcopy(before))
    observed = {'partial': after['status'] == 'partial', 'removed': desc not in after['summary_items'][0]['description'],
                'matched_synced': after['matched_issues'][0]['description'] == after['summary_items'][0]['description'],
                'has_warning': bool(after['missing_inputs'])}
    check(cid, title, before, dict.fromkeys(observed, True), {'checks': observed, 'response': after}['checks'])
    cases[-1]['output'] = after
safe = response('시험법 제1조를 확인하세요.')
check('T05', '정상 설명 보존', safe, safe, guard.validate_response(deepcopy(safe)))
value = {'summary_items': [], 'missing_inputs': ['확인 필요', '확인 필요']}
check('T06', '부족 항목 중복 제거', value, ['확인 필요'], guard.validate_response(deepcopy(value))['missing_inputs'])
args = dict(options=['calculate', 'explain'], fallback='calculate', law_status='success', has_plan=False,
            reviewed=False, wants_amount=True, has_verified_refs=True)
actual = policy.gate_options(**args)
check('T07', '계산 계획 없는 금액 요청 제한', args, [['explain'], 'explain', 'calculation_requires_plan'], list(actual))
check('T08', '법령 근거 오류 분류', {'law_status': 'error', 'response': {}}, 'legal_evidence_unavailable',
      policy.escalation_reason(response={}, question='시험 질문', law_status='error'))
# Known scope limitation: items without refs are skipped by this guard.
no_refs = response('50000원을 지급합니다.')
no_refs['summary_items'][0]['law_refs'] = []
check('T09', '근거 목록 없는 항목의 검사 범위 관찰', no_refs, 'completed', guard.validate_response(deepcopy(no_refs))['status'])
result = {'executed_at_utc': datetime.now(timezone.utc).isoformat(), 'scope': 'offline component checks; synthetic inputs; no legal conclusions',
          'python': sys.version.split()[0], 'total': len(cases), 'passed': sum(c['passed'] for c in cases), 'cases': cases}
path = Path(__file__).with_name('offline_results.json')
path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'total': result['total'], 'passed': result['passed'], 'result_file': str(path)}, ensure_ascii=False))
sys.exit(0 if result['passed'] == result['total'] else 1)
