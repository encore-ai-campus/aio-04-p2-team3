"""No-network regressions for contextual understanding, evidence and recovery."""
from copy import deepcopy
from importlib import import_module
import json
from types import SimpleNamespace
from urllib.error import HTTPError
from unittest.mock import Mock

import pytest

intent = import_module('1_agent_backend.agent.language_understanding')
answer = import_module('1_agent_backend.agent.conversation_answer')
workflow = import_module('1_agent_backend.agent.workflow')
graph = import_module('1_agent_backend.agent.graph')
case_store = import_module('1_agent_backend.agent.case_store')
document = import_module('3_analytics.openai_document')
extract = import_module('3_analytics.extract')
cache = import_module('1_agent_backend.api.extraction_cache')
law = import_module('modules.2_data_search.law_api')

REF = {'law': '근로기준법', 'article': '제56조', 'summary': '연장근로에 대한 가산임금 기준입니다.',
       'verified': 'verified', 'url': 'https://www.law.go.kr/example', 'effective_date': '2025-01-01'}


def fake_client(parsed):
    responses = SimpleNamespace(parse=Mock(return_value=SimpleNamespace(output_parsed=parsed)))
    return SimpleNamespace(responses=responses)


def intent_output(**changes):
    values = dict(skill='overtime', issues=['overtime_pay'], wants_amount=False, full_review=False,
                  new_topic=False, user_role='worker', case_specific=True, period=None, facts=[])
    return intent.Intent(**{**values, **changes})


@pytest.fixture(autouse=True)
def settings(monkeypatch, tmp_path):
    monkeypatch.setenv('M1_LANGUAGE_ENABLED', '1')
    monkeypatch.setenv('M3_OPENAI_ENABLED', '1')
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only')
    monkeypatch.setenv('M1_CASE_DB', str(tmp_path / 'cases.sqlite3'))
    monkeypatch.setenv('M1_UPLOAD_DIR', str(tmp_path / 'uploads'))
    monkeypatch.setenv('M1_SESSION_DIR', str(tmp_path / 'sessions'))
    monkeypatch.setenv('M1_TRACE_DIR', str(tmp_path / 'traces'))


def test_short_followup_receives_context_and_controls_law_query():
    case = case_store.new_case()
    case.summary = '쟁점: overtime_pay'
    case.last_focus = {'skill': 'overtime'}
    client = fake_client(intent_output())
    focus, understood = intent.understand('이것도 받을 수 있어요?', case, {}, client,
                                         dialogue='퇴근 이후 매일 더 일했는데 돈을 못 받았어요.')
    sent = json.loads(client.responses.parse.call_args.kwargs['input'])
    assert sent['previous_context'] == case.summary
    assert '퇴근 이후' in sent['dialogue']
    query = import_module('1_agent_backend.agent.law_query').build_law_query(
        case=case, current_issues=understood.issue_candidates, focus=focus,
        masked_question='이것도 받을 수 있어요?', document_context=[], documents={}, skill_context={})
    assert '연장근로수당' in query


def test_model_fact_needs_literal_evidence_and_is_never_confirmed():
    client = fake_client(intent_output(facts=[
        {'slot': 'hourly_wage', 'value': '12000', 'evidence': '시급 12,000원', 'correction': False},
        {'slot': 'regular_employee_count', 'value': '50', 'evidence': '직원 50명', 'correction': False},
        {'slot': 'tenure_months', 'value': '99', 'evidence': '시급 12,000원', 'correction': False}]))
    _, result = intent.understand('시급 12,000원이에요', case_store.new_case(), {}, client)
    assert [(f.slot, f.status) for f in result.fact_updates] == [('hourly_wage', 'uncertain')]


def test_new_topic_does_not_inherit_old_skill():
    client = fake_client(intent_output(skill='annual_leave', issues=['annual_leave'], new_topic=True))
    focus, _ = intent.understand('휴가를 못 썼어요', case_store.new_case(), {'skill': 'overtime'}, client)
    assert focus['skill'] == 'annual_leave' and not focus['inherited_topic']


def basic_document(text='근로계약서\n시간당 임금 12,000원'):
    return {'status': 'empty', 'data': {'kind': 'contract', 'masked': True, 'pages': 1,
        'facts': [], 'masked_pages': [text], 'warnings': [], 'source_format': 'docx',
        'location_basis': 'docx_block', 'privacy_review_required': True},
        'sources': [], 'missing_inputs': [], 'error': None}


def test_document_fact_has_page_evidence_and_rejects_hallucination(tmp_path, monkeypatch):
    path = tmp_path / 'contract.docx'
    path.write_bytes(b'fixture')
    monkeypatch.setattr(extract, '_validate_file', lambda path: None)
    client = fake_client(document.DocumentRead(kind='contract', pages=[], facts=[
        dict(field='hourly_wage', value='12000', unit='원/시간', raw_text='시간당 임금 12,000원', page=1),
        dict(field='monthly_salary', value='9000000', unit='원', raw_text='월급 9000000원', page=1),
        dict(field='hourly_wage', value='12000', unit='원', raw_text='시간당 임금 12,000원', page=99)]))
    original = basic_document()
    result = document.enhance('sample', path, original, client)
    assert original['data']['facts'] == []
    fact, = result['data']['facts']
    assert fact['value'] == '12000' and fact['needs_review']
    assert result['data']['openai_analysis']['status'] == 'completed'
    assert client.responses.parse.call_args.kwargs['store'] is False


def test_document_failure_keeps_local_facts_and_hides_exception(tmp_path, monkeypatch):
    monkeypatch.setattr(extract, '_validate_file', lambda path: None)
    basic = basic_document()
    basic['data']['facts'] = [{'field': 'hourly_wage', 'value': '12000'}]
    client = fake_client(None)
    client.responses.parse.side_effect = RuntimeError('SECRET-credential')
    result = document.enhance('sample', tmp_path / 'contract.docx', basic, client)
    assert result['data']['facts'] == basic['data']['facts']
    assert result['data']['openai_analysis']['status'] == 'failed'
    assert 'SECRET' not in json.dumps(result)


def test_visual_input_recovers_empty_scan_without_shifting_pages(tmp_path, monkeypatch):
    path = tmp_path / 'scan.png'
    path.write_bytes(b'image-fixture')
    monkeypatch.setattr(extract, '_validate_file', lambda path: None)
    basic = basic_document('')
    basic['data'].update(source_format='image', location_basis='image')
    rebuilt = basic_document('근로계약서\n시급 12,000원')
    rebuilt['status'] = 'success'
    monkeypatch.setattr(extract, '_result', lambda *args: deepcopy(rebuilt))
    client = fake_client(document.DocumentRead(kind='contract',
        pages=[{'page': 1, 'text': '근로계약서\n시급 12,000원'}], facts=[
            dict(field='hourly_wage', value='12000', unit='원/시간', raw_text='시급 12,000원', page=1)]))
    result = document.enhance('scan', path, basic, client)
    assert result['data']['facts'][0]['page'] == 1
    assert result['data']['openai_analysis']['input_mode'] == 'visual'
    assert client.responses.parse.call_args.kwargs['input'][0]['content'][-1]['type'] == 'input_image'


def test_api_vision_works_even_when_local_worker_returns_no_data(tmp_path, monkeypatch):
    path = tmp_path / 'scan.png'
    path.write_bytes(b'fixture')
    monkeypatch.setattr(extract, '_validate_file', lambda path: None)
    rebuilt = basic_document('근로계약서\n시급 12,000원')
    rebuilt['status'] = 'success'
    monkeypatch.setattr(extract, '_result', lambda *args: deepcopy(rebuilt))
    candidate = document.DocumentRead(kind='contract', pages=[{'page': 1, 'text': '근로계약서\n시급 12,000원'}], facts=[
        dict(field='hourly_wage', value='12000', unit='원/시간', raw_text='시급 12,000원', page=1)])
    local = {'status': 'error', 'data': {}, 'sources': [], 'missing_inputs': [], 'error': 'worker unavailable'}
    result = document.enhance('sample', path, local, fake_client(candidate))
    assert result['status'] == 'success'
    assert result['data']['facts'][0]['value'] == '12000'


def test_visual_empty_transcription_does_not_claim_completed_analysis(tmp_path, monkeypatch):
    path = tmp_path / 'scan.png'
    path.write_bytes(b'fixture')
    monkeypatch.setattr(extract, '_validate_file', lambda path: None)
    result = document.enhance('sample', path, basic_document(''),
        fake_client(document.DocumentRead(kind='unknown', pages=[], facts=[])))
    assert result['data']['openai_analysis']['status'] == 'failed'
    assert 'OpenAI 문서 분석 재시도 필요' in result['missing_inputs']


def answer_state():
    return {'payload': {'question': '더 일한 돈을 받을 수 있나요?'}, 'question_purpose': '더 일한 돈을 받을 수 있나요?',
        'case': case_store.new_case(), 'question_focus': {'skill': 'overtime'},
        'response': {'status': 'completed', 'summary_items': [{'law_refs': [REF]}], 'answer': '기본 안내'}}


def test_answer_receives_document_and_verified_law_together():
    state = answer_state()
    state['response']['documents'] = [{'file_id': 'doc1', **basic_document()['data']}]
    state['response']['summary_items'][0]['law_refs'].append({'law': '가짜법', 'verified': 'unknown'})
    client = fake_client(answer.Answer(answer='근로기준법 제56조를 기준으로 실제 연장근로 여부를 확인해야 합니다.', source_ids=[0]))
    assert '제56조' in answer.generate(state, client)
    sent = json.loads(client.responses.parse.call_args.kwargs['input'])
    assert sent['documents'][0]['file_id'] == 'doc1'
    assert len(sent['sources']) == 1 and '가짜법' not in json.dumps(sent, ensure_ascii=False)


@pytest.mark.parametrize('text,ids', [('근로기준법 제999조가 적용됩니다.', [0]),
    ('1000000원을 받습니다.', [0]), ('확인하세요.', [99]), ('확인하세요.', [])])
def test_generated_answer_rejects_unknown_sources_and_invented_amounts(text, ids):
    with pytest.raises(ValueError):
        answer.generate(answer_state(), fake_client(answer.Answer(answer=text, source_ids=ids)))


def test_answer_repairs_grounding_error_once():
    client = fake_client(None)
    client.responses.parse.side_effect = [
        SimpleNamespace(output_parsed=answer.Answer(answer='1000000원을 받습니다.', source_ids=[0])),
        SimpleNamespace(output_parsed=answer.Answer(answer='실제 연장근로와 지급 내역을 대조해야 합니다.', source_ids=[0]))]
    assert '대조' in answer.generate(answer_state(), client)
    assert client.responses.parse.call_count == 2
    assert 'unsupported_quantity' in client.responses.parse.call_args.kwargs['instructions']


def test_language_error_preserves_keyword_focus(monkeypatch):
    monkeypatch.setattr(intent, 'understand', Mock(side_effect=TimeoutError()))
    state = {'payload': {'question': '연장근로수당을 확인해 주세요'},
             'case': case_store.new_case(), 'tools': {}, 'registered_tools': None, 'response': {}}
    result = workflow._understand(state)
    assert result['question_focus']['skill'] == 'overtime'
    assert result['semantic_understanding'] is None


def test_database_handle_is_closed_after_each_operation(tmp_path):
    path = tmp_path / 'case.sqlite3'
    repository = case_store.SQLiteCaseRepository(path)
    case = case_store.new_case()
    repository.save(case)
    assert repository.load(case.thread_id).case_id == case.case_id
    # Windows rejects this operation while a sqlite connection remains open.
    renamed = path.with_suffix('.moved')
    path.rename(renamed)
    renamed.rename(path)
    assert repository.delete(case.case_id)


def test_explanation_request_does_not_start_unrequested_payroll_calculation():
    state = {'last_action': 'assemble', 'law': SimpleNamespace(status='success',
        data={'analytics_plan': {'calculations': [{'calc_type': 'overtime'}]}}),
        'law_attempts': 1, 'observations': [], 'response': {'summary_items': []},
        'question_focus': {'wants_amount': False}, 'semantic_understanding': intent_output(),
        'registered_tools': {}, 'tools': {'search_law_articles': Mock()}}
    assert workflow._decide(state)['next_action'] == 'explain'


def test_law_failure_can_still_explain_document_without_inventing_citation():
    state = answer_state()
    state['response']['summary_items'] = []
    client = fake_client(answer.Answer(answer='법령 조회를 완료하지 못했습니다. 문서 원본을 확인해 주세요.', source_ids=[]))
    assert answer.generate(state, client)
    assert json.loads(client.responses.parse.call_args.kwargs['input'])['law_lookup_status'] == 'unavailable'


def test_recent_assistant_answer_reaches_context():
    state = answer_state()
    state['payload']['_dialogue'] = [{'role': 'assistant', 'content': '앞서 확인한 쟁점은 연장근로수당입니다.'}]
    client = fake_client(answer.Answer(answer='실제 추가 근로 내역을 대조해야 합니다.', source_ids=[0]))
    answer.generate(state, client)
    sent = json.loads(client.responses.parse.call_args.kwargs['input'])
    assert sent['recent_messages'][0]['role'] == 'assistant'


def test_api_continuation_preserves_bounded_masked_dialogue(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    router = import_module('1_agent_backend.api.router')
    sessions = import_module('1_agent_backend.api.session_store')
    seen = []
    def run(payload, **kwargs):
        seen.append(deepcopy(payload))
        return {'status': 'completed', 'answer': '연장근로수당의 적용 조건을 확인했습니다.'}
    monkeypatch.setattr(router.graph, 'run_agent', run)
    app = FastAPI()
    app.include_router(router.router)
    client = TestClient(app)
    first = client.post('/v1/analyze', json={'question': '추가로 일한 돈이 궁금해요.'}).json()
    second = client.post('/v1/analyze/' + first['session_id'] + '/continue',
        json={'answer': '그것도 받을 수 있나요?', 'mode': 'question'})
    assert second.status_code == 200
    assert seen[1]['_dialogue'][-1]['role'] == 'assistant'
    assert '연장근로수당' in seen[1]['_dialogue'][-1]['content']
    payload = sessions.load_session(first['session_id'])['request']
    for _ in range(6):
        sessions.remember_dialogue(payload, {'answer': '연락처 010-1234-5678'}, '후속 질문')
    assert len(payload['_dialogue']) == 8
    assert '010-1234-5678' not in json.dumps(payload['_dialogue'])


def test_failed_openai_cache_is_retried_and_model_change_invalidates_cache(tmp_path, monkeypatch):
    monkeypatch.setenv('M3_OPENAI_MODEL', 'model-a')
    path = tmp_path / 'source.docx'
    path.write_bytes(b'fixture')
    result = basic_document()
    file_id = 'a' * 32
    result['data']['openai_analysis'] = {'status': 'failed'}
    cache.save_extraction(file_id, path, result)
    assert cache.load_extraction(file_id, path) is None
    result['data']['openai_analysis']['status'] = 'completed'
    cache.save_extraction(file_id, path, result)
    assert cache.load_extraction(file_id, path)
    monkeypatch.setenv('M3_OPENAI_MODEL', 'model-b')
    assert cache.load_extraction(file_id, path) is None


@pytest.mark.parametrize('status,expected', [(403, '인증'), (429, '한도')])
def test_law_http_errors_are_classified_without_leaking_key(status, expected, monkeypatch):
    monkeypatch.setenv('LAW_API_OC', 'test-only')
    api = law.LawAPI()
    api._opener.open = Mock(side_effect=HTTPError('https://example.invalid?OC=SECRET', status, 'denied', {}, None))
    with pytest.raises(law.LawAPIError) as error:
        api._download('https://example.invalid', 'law', 1)
    assert expected in str(error.value) and 'SECRET' not in str(error.value)
    assert api._opener.open.call_count == 1


def test_fetch_and_search_share_official_client():
    search = import_module('modules.2_data_search.search')
    fetch = import_module('modules.2_data_search.fetch')
    assert search.drf is fetch.drf


def test_app_uses_same_router_instance_as_agent_and_tests():
    app = import_module('modules.app').app
    route = next(r for r in app.routes if r.path == '/v1/analyze')
    assert route.endpoint.__module__ == '1_agent_backend.api.router'


def test_absent_date_uses_korean_today_and_existing_case_keeps_its_date(monkeypatch):
    from datetime import date
    monkeypatch.setattr(law, 'today_in_korea', lambda: date(2026, 12, 14))
    first = workflow._load_case({'payload': {}, 'response': {}})
    assert first['payload']['reference_date'] == '2026-12-14'
    first['case'].reference_date = '2025-12-01'
    case_store.SQLiteCaseRepository().save(first['case'])
    second = workflow._load_case({'payload': {'thread_id': first['case'].thread_id}, 'response': {}})
    assert second['payload']['reference_date'] == '2025-12-01'


def test_langgraph_connects_semantic_followup_to_law_and_final_answer(monkeypatch):
    seen = []
    def lookup(**kwargs):
        seen.append(kwargs['issue'])
        return {'status': 'success', 'data': {'issue_links': [
            {'issue_id': 7, 'label': '연장근로수당', 'law_refs': [REF], 'highlights': []}]},
            'sources': [REF], 'missing_inputs': [], 'error': None}
    monkeypatch.setattr(workflow, 'get_registered_tools', lambda: {'search_law_articles': lookup})
    monkeypatch.setattr(intent, 'client_for', lambda timeout: fake_client(intent_output()))
    monkeypatch.setattr(answer, 'client_for', lambda timeout: fake_client(answer.Answer(
        answer='근로기준법 제56조에 따라 추가 근로와 지급 내역을 대조해야 합니다.', source_ids=[0])))
    first = graph.run_agent({'question': '퇴근한 뒤에도 계속 일해야 했어요'}, explanation_generator=lambda items: {})
    second = graph.run_agent({'question': '이것도 받을 수 있어요?', 'thread_id': first['thread_id'],
        'case_id': first['case_id']}, explanation_generator=lambda items: {})
    assert all('연장근로수당' in q for q in seen)
    assert second['question_focus']['skill'] == 'overtime'
    assert second['law_lookup_status'] == 'verified'
    assert '제56조' in second['answer']
    saved = case_store.SQLiteCaseRepository().load(first['thread_id'])
    assert saved.last_focus['skill'] == 'overtime'
