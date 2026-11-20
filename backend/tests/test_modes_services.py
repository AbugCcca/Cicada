"""Mode isolation and service probes use simulated provider boundaries only.

These checks do not claim that a real provider or OCR installation was verified.
Every database, original file, voice configuration and log here is temporary.
"""
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app import services
from app.config import ROOT, Settings
from app.documents import run_one_job
from app.main import create_app
from app.storage import SQLiteStore, SupabaseStore, create_store, uid


def app_fixture(tmp_path, **overrides):
    values = dict(_env_file=None, cicada_ai_mode='real', cicada_storage_backend='local',
                  database_path=str(tmp_path / 'state.sqlite3'), storage_path=str(tmp_path / 'files'),
                  voice_config_path=str(tmp_path / 'voices.json'), openai_api_key='', openai_model='',
                  openai_stt_model='', elevenlabs_api_key='', elevenlabs_model_id='')
    values.update(overrides)
    cfg = Settings(**values)
    store = SQLiteStore(cfg)
    app = create_app(cfg, store)
    client = TestClient(app)
    session = client.post('/api/auth/local').json()
    headers = {'Authorization': 'Bearer ' + session['token']}
    return cfg, store, app, client, session, headers


@pytest.mark.parametrize('legacy,explicit_ai,explicit_store,expected_ai,expected_store', [
    (None, None, None, 'real', 'local'),
    ('demo', None, None, 'demo', 'local'),
    ('real', None, None, 'real', 'supabase'),
    ('local_real', None, None, 'real', 'local'),
    ('real', 'demo', 'local', 'demo', 'local'),
    ('demo', 'real', 'local', 'real', 'local'),
    (None, 'demo', 'supabase', 'demo', 'supabase'),
    (None, 'real', 'supabase', 'real', 'supabase'),
])
def test_storage_and_ai_are_independent(tmp_path, legacy, explicit_ai, explicit_store, expected_ai, expected_store):
    cfg = Settings(_env_file=None, cicada_mode=legacy, cicada_ai_mode=explicit_ai,
                   cicada_storage_backend=explicit_store, database_path=str(tmp_path / 'db'),
                   storage_path=str(tmp_path / 'files'), supabase_url='https://example.invalid',
                   supabase_anon_key='test-public-placeholder')
    assert (cfg.ai_mode, cfg.storage_backend) == (expected_ai, expected_store)
    assert isinstance(create_store(cfg), SQLiteStore if expected_store == 'local' else SupabaseStore)


def test_env_file_targets_project_root_and_overrides_are_explicit(tmp_path, monkeypatch):
    assert Path(Settings.model_config['env_file']) == ROOT / '.env'
    assert (ROOT / 'backend' / 'app').is_dir() and (ROOT / 'frontend').is_dir()
    for name in ('CICADA_MODE', 'CICADA_AI_MODE', 'CICADA_STORAGE_BACKEND', 'OPENAI_MODEL'):
        monkeypatch.delenv(name, raising=False)
    env = tmp_path / '.env'
    env.write_text('CICADA_MODE=real\nCICADA_STORAGE_BACKEND=local\nCICADA_AI_MODE=real\nOPENAI_MODEL=temporary-model\n')
    cfg = Settings(_env_file=env)
    assert cfg.storage_backend == 'local' and cfg.ai_mode == 'real'
    assert cfg.openai_model == 'temporary-model'


@pytest.mark.parametrize('ai_mode', ['demo', 'real'])
def test_new_local_users_start_empty_and_example_is_opt_in(tmp_path, ai_mode):
    cfg, store, app, client, session, headers = app_fixture(tmp_path, cicada_ai_mode=ai_mode)
    assert client.get('/api/courses', headers=headers).json() == []
    assert store.list(session['user']['id'], 'document') == []
    first = client.post('/api/examples/market-research', headers=headers)
    second = client.post('/api/examples/market-research', headers=headers)
    assert first.status_code == second.status_code == 200
    assert first.json()['id'] == second.json()['id']
    assert len(client.get('/api/courses', headers=headers).json()) == 1
    doc = store.list(session['user']['id'], 'document')[0]
    if ai_mode == 'real':
        assert doc['status'] == 'queued' and not doc.get('generated_mode')
        assert store.list(session['user']['id'], 'content') == []
        assert store.list(session['user']['id'], 'phrase') == []
        assert run_one_job(store, cfg, app.state.ai)
        detail = client.get('/api/documents/' + doc['id'], headers=headers).json()
        assert detail['pages'] and detail['cards'] == []
        assert detail['document']['ai_status'] == 'needs_configuration'
        retry = client.post('/api/documents/' + doc['id'] + '/retry', headers=headers)
        assert retry.status_code == 200 and retry.json()['status'] == 'queued'
    else:
        assert doc['status'] == 'ready'
        assert store.list(session['user']['id'], 'content')[0]['generated_mode'] == 'demo'


def test_mode_switch_preserves_session_files_favorites_and_meeting_history(tmp_path):
    cfg, store, app, client, session, headers = app_fixture(tmp_path, cicada_ai_mode='demo')
    course = client.post('/api/examples/market-research', headers=headers).json()
    owner = session['user']['id']
    phrase = store.list(owner, 'phrase')[0]
    saved = client.patch('/api/phrases/' + phrase['id'], headers=headers,
                         json={'en': 'My edited expression remains mine.', 'favorite': True}).json()
    doc = store.list(owner, 'document')[0]
    raw = store.file_read(owner, doc['id'])
    meeting = store.put(owner, 'meeting', {'id': uid(), 'course_id': course['id'], 'status': 'paused',
                                         'turns': [{'speaker': 'student', 'en': 'My saved progress.'}]})
    cfg.cicada_ai_mode = 'real'
    reopened = TestClient(create_app(cfg, SQLiteStore(cfg)))
    assert reopened.get('/api/courses', headers=headers).json()[0]['id'] == course['id']
    assert reopened.get('/api/meetings/' + meeting['id'], headers=headers).json() == meeting
    assert reopened.get('/api/courses/' + course['id'] + '/phrases', headers=headers).json()[0] == saved
    assert reopened.get('/api/documents/' + doc['id'] + '/file', headers=headers).content == raw
    assert reopened.get('/api/documents/' + doc['id'], headers=headers).json()['cards']


def test_real_regeneration_replaces_old_example_content_after_success(tmp_path, monkeypatch):
    cfg, store, app, client, session, headers = app_fixture(tmp_path, cicada_ai_mode='demo')
    course = client.post('/api/examples/market-research', headers=headers).json()
    owner = session['user']['id']
    doc = store.list(owner, 'document')[0]
    old_content = store.list(owner, 'content')[0]
    old_phrases = store.list(owner, 'phrase')
    cfg.cicada_ai_mode = 'real'
    cfg.openai_api_key = 'test-private-secret'
    cfg.openai_model = 'test-model'
    def failed(*args, **kwargs):
        raise httpx.ConnectError('test-private-secret must never appear in saved errors')
    monkeypatch.setattr(httpx, 'post', failed)
    assert client.post('/api/documents/' + doc['id'] + '/retry', headers=headers).json()['status'] == 'queued'
    run_one_job(store, cfg, app.state.ai)
    assert store.list(owner, 'content') == [old_content]
    assert store.get(owner, 'document', doc['id'])['status'] == 'failed'
    def generated(user_id, course_id, operation, prompt, schema, allowed):
        assert operation == 'document_section'
        return {'overview': {'en': 'A new model result.', 'zh': '新的模型结果。'},
                'cards': [{'title': 'Regenerated evidence', 'en': 'New supported explanation.', 'zh': '新解释。',
                           'kind': 'concept', 'source_ids': [allowed[0]], 'ai_supplement': False}],
                'terms': [], 'questions': []}
    monkeypatch.setattr(app.state.ai, 'structured', generated)
    assert client.post('/api/documents/' + doc['id'] + '/retry', headers=headers).status_code == 200
    run_one_job(store, cfg, app.state.ai)
    content = store.list(owner, 'content')
    assert len(content) == 1 and content[0]['generated_mode'] == 'real'
    detail = client.get('/api/documents/' + doc['id'], headers=headers).json()
    assert all(c['title'] == 'Regenerated evidence' for c in detail['cards'])
    assert detail['document']['generated_mode'] == 'real'
    assert client.get('/api/courses/' + course['id'], headers=headers).json()['knowledge_count'] == len(content[0]['cards'])
    assert store.list(owner, 'phrase') == old_phrases


def test_phrase_cache_is_separated_by_mode_and_saved_citations_are_validated(tmp_path, monkeypatch):
    cfg, store, app, client, session, headers = app_fixture(tmp_path, cicada_ai_mode='demo')
    course = client.post('/api/examples/market-research', headers=headers).json()
    endpoint = '/api/courses/' + course['id'] + '/phrases/generate'
    request = {'scene': 'progress', 'topic': 'sampling'}
    demo = client.post(endpoint, headers=headers, json=request).json()
    cfg.cicada_ai_mode = 'real'; cfg.openai_api_key = 'temporary-test-key'; cfg.openai_model = 'temporary-model'
    calls = []
    def real_phrase(user_id, course_id, operation, prompt, schema, allowed):
        calls.append(operation)
        return {'phrases': [{'en': 'A new course expression.', 'zh': '新的课程表达。', 'simple': 'New expression.',
                             'natural': 'A new course expression.', 'slots': ['[term]'], 'source_ids': [allowed[0]]}]}
    monkeypatch.setattr(app.state.ai, 'structured', real_phrase)
    real = client.post(endpoint, headers=headers, json=request).json()
    assert len(calls) == 1 and real[0]['generation_mode'] == 'real'
    assert real[0]['id'] not in {p['id'] for p in demo}
    assert client.post(endpoint, headers=headers, json=request).json() == real
    assert len(calls) == 1
    content = store.list(session['user']['id'], 'content')[0]
    content['cards'][0]['source_ids'] = ['not-an-existing-page']
    store.put(session['user']['id'], 'content', content)
    assert client.get('/api/documents/' + content['document_id'], headers=headers).status_code == 502


def configured_services(tmp_path):
    result = app_fixture(tmp_path, openai_api_key='test-secret-key', openai_model='test-text-model',
                         openai_stt_model='test-stt-model', elevenlabs_api_key='test-eleven-secret',
                         elevenlabs_model_id='test-tts-model')
    cfg = result[0]
    Path(cfg.voice_config_path).write_text(json.dumps([{'id': 'test-voice', 'name': 'Test voice',
        'accent': 'US English', 'verified': True, 'verified_at': '2026-10-04'}]))
    return result


def text_response(message='Cicada service test'):
    return httpx.Response(200, request=httpx.Request('POST', 'https://provider.invalid/responses'),
        json={'status': 'completed', 'output': [{'content': [{'type': 'output_text',
              'text': json.dumps({'message': message})}]}]})


def test_service_status_never_probes_and_explicit_test_is_persisted_per_user(tmp_path, monkeypatch):
    cfg, store, app, client, session, headers = configured_services(tmp_path)
    calls = []
    monkeypatch.setattr(services, '_installed', lambda: False)
    def post(*args, **kwargs):
        calls.append((args, kwargs)); return text_response()
    monkeypatch.setattr(httpx, 'post', post)
    status = client.get('/api/services', headers=headers).json()
    assert not calls
    assert status['text']['configured'] and status['text']['state'] == 'not_tested'
    assert status['ocr']['state'] == 'missing_configuration'
    assert status['ocr']['details']['vision_state'] == 'not_implemented'
    assert client.get('/api/services').status_code == 401
    assert client.post('/api/services/text/test').status_code == 401
    assert not calls
    result = client.post('/api/services/text/test', headers=headers).json()
    assert len(calls) == 1 and result['state'] == 'verified' and result['last_test']['success']
    assert client.get('/api/services', headers=headers).json()['text']['state'] == 'verified'
    assert len(calls) == 1
    logs = store.list(session['user']['id'], 'log')
    assert len([r for r in logs if r.get('operation') == 'service_test']) == 1
    assert 'test-secret-key' not in json.dumps(logs)
    reopened = TestClient(create_app(cfg, SQLiteStore(cfg)))
    assert reopened.get('/api/services', headers=headers).json()['text']['state'] == 'verified'
    second = client.post('/api/auth/local').json()
    other = {'Authorization': 'Bearer ' + second['token']}
    assert client.get('/api/services', headers=other).json()['text']['state'] == 'not_tested'
    cfg.openai_model = 'changed-model'
    assert client.get('/api/services', headers=headers).json()['text']['state'] == 'not_tested'
    cfg.openai_model = 'test-text-model'; cfg.openai_api_key = 'changed-secret'
    assert client.get('/api/services', headers=headers).json()['text']['state'] == 'not_tested'


@pytest.mark.parametrize('service', ['text', 'stt', 'tts', 'ocr'])
def test_missing_service_configuration_is_recorded_without_provider_call(tmp_path, monkeypatch, service):
    cfg, store, app, client, session, headers = app_fixture(tmp_path)
    monkeypatch.setattr(services, '_installed', lambda: False)
    monkeypatch.setattr(httpx, 'post', lambda *a, **kw: pytest.fail('A missing configuration must not call a provider.'))
    result = client.post('/api/services/' + service + '/test', headers=headers).json()
    assert result['state'] == 'missing_configuration' and not result['last_test']['success']
    assert result['setup_steps']
    assert store.list(session['user']['id'], 'log')[0]['result'] == result['last_test']


@pytest.mark.parametrize('service', ['text', 'stt', 'tts'])
@pytest.mark.parametrize('failure,expected', [('unauthorized', '401'), ('rate_limit', '429'), ('timeout', '超时')])
def test_failed_provider_probes_are_classified_and_secrets_redacted(tmp_path, monkeypatch, service, failure, expected):
    cfg, store, app, client, session, headers = configured_services(tmp_path)
    def fail(*args, **kwargs):
        request = httpx.Request('POST', 'https://provider.invalid/api', headers={'Authorization': 'Bearer test-secret-key'})
        if failure == 'timeout':raise httpx.ReadTimeout('private test-secret-key test-eleven-secret', request=request)
        response = httpx.Response(401 if failure == 'unauthorized' else 429, request=request,
                                  json={'error': 'private test-secret-key test-eleven-secret'})
        raise httpx.HTTPStatusError('private test-secret-key test-eleven-secret', request=request, response=response)
    monkeypatch.setattr(httpx, 'post', fail)
    response = client.post('/api/services/' + service + '/test', headers=headers)
    assert response.status_code == 200
    result = response.json()
    assert result['configured'] and result['state'] == 'failed' and not result['last_test']['success']
    assert expected in result['last_test']['message']
    saved = json.dumps(store.list(session['user']['id'], 'log')) + response.text
    assert 'test-secret-key' not in saved and 'test-eleven-secret' not in saved
    assert client.get('/api/services', headers=headers).json()[service]['state'] == 'failed'


def test_malformed_probe_output_does_not_mark_connection_verified(tmp_path, monkeypatch):
    cfg, store, app, client, session, headers = configured_services(tmp_path)
    monkeypatch.setattr(httpx, 'post', lambda *a, **kw: text_response('Wrong response'))
    assert client.post('/api/services/text/test', headers=headers).json()['state'] == 'failed'
    monkeypatch.setattr(httpx, 'post', lambda *a, **kw: httpx.Response(200,
        request=httpx.Request('POST', 'https://provider.invalid/tts'), content=b'{"error":"not audio"}'))
    assert client.post('/api/services/tts/test', headers=headers).json()['state'] == 'failed'
    cfg.document_parser = 'docling'
    monkeypatch.setattr(services, '_installed', lambda: True)
    def failed_ocr():raise RuntimeError('untrusted details private test-secret-key')
    monkeypatch.setattr(services, '_probe_ocr', failed_ocr)
    result = client.post('/api/services/ocr/test', headers=headers)
    assert result.json()['state'] == 'failed' and 'test-secret-key' not in result.text
