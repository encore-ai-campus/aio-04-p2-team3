"""Run with --live to probe official laws and the API using a synthetic document.

Never prints environment values, API exception bodies or real uploaded documents.
"""
from pathlib import Path
import argparse
from importlib import import_module
import json
import os
import tempfile
from xml.sax.saxutils import escape
from zipfile import ZipFile

from modules.runtime_settings import load_settings, model_for


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--live', action='store_true', help='Call external APIs with synthetic data (billable)')
    args = parser.parse_args()
    load_settings()
    report = {'configured': {k: bool(os.getenv(k)) for k in ('OPENAI_API_KEY', 'LAW_API_OC')},
              'models': {k: model_for(k) for k in ('M1_UNDERSTANDING_MODEL', 'M3_OPENAI_MODEL', 'M3_OPENAI_VISION_MODEL', 'M1_ANSWER_MODEL')}}
    if args.live:
        search = import_module('modules.2_data_search.search')
        as_of = import_module('modules.2_data_search.law_api').today_in_korea().isoformat()
        law = search.search_law_articles('근로기준법 제56조 연장근로수당', as_of, include_cases=False)
        report['law'] = {'status': law['status'], 'error': law['error'],
                         'articles': [r.get('article') for r in law['sources']],
                         'warnings': law['data'].get('warnings', [])}
        from fastapi.testclient import TestClient
        from fastapi import FastAPI
        router = import_module('1_agent_backend.api.router')
        runtime = Path(__file__).parent / 'runtime'
        runtime.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='integration-', dir=runtime) as folder:
            for key, suffix in [('M1_UPLOAD_DIR', 'uploads'), ('M1_SESSION_DIR', 'sessions'),
                                ('M1_REVIEW_DIR', 'reviews'), ('M3_BASIC_WORK_DIR', 'locks')]:
                os.environ[key] = str(Path(folder) / suffix)
            os.environ['M1_CASE_DB'] = str(Path(folder) / 'cases.sqlite3')
            os.environ['M1_TRACE_DIR'] = str(Path(folder) / 'traces')
            path = Path(folder) / 'synthetic-contract.docx'
            lines = ['근로계약서', '시간당 임금은 12,000원으로 정한다.',
                         '소정근로시간 09:00~18:00', '휴게시간 12:00~13:00',
                         '연장근로수당은 실제 연장근로 내역을 확인하여 별도 지급한다.']
            with ZipFile(path, 'w') as doc:
                doc.writestr('[Content_Types].xml', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
                doc.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>' + ''.join('<w:p><w:r><w:t>' + escape(line) + '</w:t></w:r></w:p>' for line in lines) + '</w:body></w:document>')
            app = FastAPI()
            app.include_router(router.router)
            client = TestClient(app)
            upload = client.post('/v1/files', files={'file': (path.name, path.read_bytes())}).json()
            report['upload'] = {'status': upload['status'], 'kind': upload['kind']}
            if upload['status'] == 'success':
                request = {'question': '이 계약서에서 연장근로수당을 확인하려면 어떤 조건을 봐야 하나요?',
                    'file_ids': [upload['file_id']], 'file_access_tokens': {upload['file_id']: upload['access_token']}}
                first = client.post('/v1/analyze', json=request)
                data = first.json()
                report['analysis'] = {'http': first.status_code, 'status': data.get('status'),
                    'law_status': data.get('law_lookup_status'), 'answer': data.get('answer'),
                    'documents': [{'facts': len(d.get('facts', [])), 'api': d.get('openai_analysis')}
                                  for d in data.get('documents', [])], 'missing': data.get('missing_inputs')}
                if data.get('session_id'):
                    second = client.post('/v1/analyze/' + data['session_id'] + '/continue',
                                         json={'answer': '그럼 이것도 받을 수 있다는 말인가요?', 'mode': 'question'})
                    followup = second.json()
                    report['followup'] = {'http': second.status_code, 'status': followup.get('status'),
                        'focus': followup.get('question_focus'), 'answer': followup.get('answer'),
                        'law_status': followup.get('law_lookup_status')}
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
