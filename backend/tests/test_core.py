import io
import json
import threading
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.storage import SQLiteStore,uid
from app.documents import run_one_job,parse_pdf,generate_content
from app.ai import AI,validate_citations,DOCUMENT_SCHEMA
from app.models import TurnCreate
from app.meetings import mostly_chinese

PDF=Path(__file__).resolve().parents[2]/'examples'/'market-research.pdf'

@pytest.fixture
def setup(tmp_path):
    cfg=Settings(_env_file=None,cicada_mode='demo',database_path=str(tmp_path/'db.sqlite'),storage_path=str(tmp_path/'files'))
    store=SQLiteStore(cfg);app=create_app(cfg,store);client=TestClient(app)
    session=client.post('/api/auth/demo').json();headers={'Authorization':'Bearer '+session['token']}
    assert client.get('/api/courses',headers=headers).json()==[]
    assert client.post('/api/examples/market-research',headers=headers).status_code==200
    course=client.get('/api/courses',headers=headers).json()[0]
    return cfg,store,client,session,headers,course

def meeting(client,headers,course):
    result=client.post('/api/meetings',headers=headers,json={'course_id':course['id'],'goal':'Design a campus café survey','shared_facts':'Deadline 2026-10-16; Maya analysis; Leo presentation.','responsibility':'survey design','progress':'Drafted six questions','task':'Check questions and agree next step','region':'US','level':'B1','roles':[{'id':'maya','name':'Maya','responsibility':'data analysis','style':'asks for evidence','voice_id':'','accent':'unavailable','known_info':''},{'id':'leo','name':'Leo','responsibility':'presentation','style':'summarises clearly','voice_id':'','accent':'unavailable','known_info':''}],'max_turns':6,'max_minutes':15})
    assert result.status_code==200,result.text
    return result.json()

def post_turn(client,headers,m,text,**extra):
    return client.post('/api/meetings/'+m['id']+'/turns',headers=headers,json={'text':text,**extra})

def test_private_auth_and_disk_persistence(setup):
    cfg,store,client,session,headers,course=setup
    assert client.get('/api/courses').status_code==401
    assert len(session['token'])>=50
    second=client.post('/api/auth/demo').json();other={'Authorization':'Bearer '+second['token']}
    doc=client.get(f'/api/courses/{course["id"]}/documents',headers=headers).json()[0]
    for path in [f'/api/courses/{course["id"]}',f'/api/courses/{course["id"]}/sources',f'/api/documents/{doc["id"]}',f'/api/documents/{doc["id"]}/file']:
        assert client.get(path,headers=other).status_code==404
    assert client.post(f'/api/courses/{course["id"]}/ask',headers=other,json={'question':'sampling'}).status_code==404
    assert SQLiteStore(cfg).authenticate(session['token'])==session['user']['id']
    with store.db() as con:
        token_hash=con.execute('SELECT token_hash FROM sessions LIMIT 1').fetchone()[0]
        assert token_hash!=session['token']


def test_reference_mapping_and_sample_grounding(setup):
    cfg,store,client,session,headers,course=setup
    doc=client.get(f'/api/courses/{course["id"]}/documents',headers=headers).json()[0]
    detail=client.get(f'/api/documents/{doc["id"]}',headers=headers).json()
    page_map={p['id']:p for p in detail['pages']}
    assert [p['page'] for p in detail['pages']]==[1,2,3,4]
    assert len({p['section'] for p in detail['pages']})==4
    for card in detail['cards']:
        assert card['source_ids'] and all(s in page_map for s in card['source_ids'])
    causal=next(c for c in detail['cards'] if 'Correlation' in c['title'])
    page=page_map[causal['source_ids'][0]]
    assert page['page']==3
    assert 'causation' in page['text'].lower() and '60' in page['text']
    phrases=client.post(f'/api/courses/{course["id"]}/phrases/generate',headers=headers,json={'scene':'progress','level':'B2','region':'US'}).json()
    assert page_map[phrases[0]['source_ids'][0]]['page']==1
    assert 'neutral' in page_map[phrases[0]['source_ids'][0]]['text'].lower()
    assert page_map[phrases[1]['source_ids'][0]]['page']==2
    assert 'selection bias' in page_map[phrases[1]['source_ids'][0]]['text'].lower()
    same=client.post(f'/api/courses/{course["id"]}/phrases/generate',headers=headers,json={'scene':'progress','level':'B2','region':'US'}).json()
    assert [p['id'] for p in same]==[p['id'] for p in phrases]
    assert client.get(f'/api/documents/{doc["id"]}/pages/3/image',headers=headers).headers['content-type']=='image/png'
    with pytest.raises(HTTPException):validate_citations({'source_ids':['invented']},set(page_map))
    answer=client.post(f'/api/courses/{course["id"]}/ask',headers=headers,json={'question':'What does causation mean?'}).json()
    assert answer['source_ids'] and page_map[answer['source_ids'][0]]['page']==3
    answer=client.post(f'/api/courses/{course["id"]}/ask',headers=headers,json={'question':'Explain quantum teleportation on Mars.'}).json()
    assert answer['source_ids']==[] and 'not enough' in answer['en']


def test_upload_parse_no_fixture_retry_and_idempotence(setup):
    cfg,store,client,session,headers,course=setup
    user_id=session['user']['id']
    response=client.post(f'/api/courses/{course["id"]}/documents',headers=headers,files={'file':('my.pdf',PDF.read_bytes(),'application/pdf')})
    assert response.status_code==200
    doc=response.json();assert not doc['is_demo'] and doc['status']=='queued'
    ai=AI(cfg,store);assert run_one_job(store,cfg,ai)
    detail=client.get(f'/api/documents/{doc["id"]}',headers=headers).json()
    assert detail['document']['status']=='ready' and detail['document']['ai_status']=='needs_configuration'
    assert detail['cards']==[] and len(detail['pages'])==4
    ids=[p['id'] for p in detail['pages']]
    assert client.post(f'/api/documents/{doc["id"]}/retry',headers=headers).status_code==200
    assert run_one_job(store,cfg,ai)
    assert [p['id'] for p in client.get(f'/api/documents/{doc["id"]}',headers=headers).json()['pages']]==ids
    store.enqueue(user_id,doc['id']);run_one_job(store,cfg,ai)
    assert len(store.list(user_id,'page',document_id=doc['id']))==4
    bad=client.post(f'/api/courses/{course["id"]}/documents',headers=headers,files={'file':('bad.pdf',b'%PDF-broken','application/pdf')}).json()
    run_one_job(store,cfg,ai)
    failed=store.get(user_id,'document',bad['id']);assert failed['status']=='failed' and failed['error']
    assert client.post(f'/api/documents/{bad["id"]}/retry',headers=headers).status_code==200
    run_one_job(store,cfg,ai);assert store.get(user_id,'document',bad['id'])['status']=='failed'


def test_meeting_alternation_clarification_pause_refresh_and_limits(setup):
    cfg,store,client,session,headers,course=setup
    m=meeting(client,headers,course)
    assert m['turns'][-1]['speaker']=='Maya'
    m=post_turn(client,headers,m,'I have drafted the survey questions.').json()
    assert m['turns'][-1]['speaker']=='Leo' and 'survey' in m['turns'][-1]['en'].lower()
    initial_count=m['turn_count'];stage=m['stage'];pending=m['turns'][-1]
    repeated=post_turn(client,headers,m,'',action='repeat').json()
    assert repeated['turn_count']==initial_count and repeated['stage']==stage and repeated['turns'][-1]['en']==pending['en']
    rephrased=post_turn(client,headers,m,'',action='rephrase').json()
    assert rephrased['turns'][-1]['en']!=pending['en'] and rephrased['turns'][-1]['speaker']=='Leo'
    m=post_turn(client,headers,m,'The wording is neutral and we will pilot it.').json()
    assert m['turns'][-1]['speaker']=='Maya'
    assert client.post(f'/api/meetings/{m["id"]}/pause',headers=headers).json()['status']=='paused'
    assert post_turn(client,headers,m,'Hello').status_code==409
    assert client.post(f'/api/meetings/{m["id"]}/resume',headers=headers).json()['status']=='active'
    refreshed=TestClient(create_app(cfg,SQLiteStore(cfg))).get(f'/api/meetings/{m["id"]}',headers=headers).json()
    assert refreshed['turn_count']==2 and refreshed['turns']==m['turns']
    for _ in range(4):m=post_turn(client,headers,m,'I will revise the survey by Friday.').json()
    assert m['turn_count']==6 and m['stage']=='closing'
    assert post_turn(client,headers,m,'One more turn.').status_code==409
    ended=client.post(f'/api/meetings/{m["id"]}/end',headers=headers).json()
    assert ended['status']=='ended' and ended['feedback']['next_steps']==['I will revise the survey by Friday']
    assert client.get(f'/api/reports/{ended["feedback"]["id"]}/markdown',headers=headers).status_code==200


def test_transcript_confirmation_and_owner(setup):
    cfg,store,client,session,headers,course=setup;m=meeting(client,headers,course)
    t=store.put(session['user']['id'],'transcript',{'id':uid(),'course_id':course['id'],'meeting_id':m['id'],'text':'I have questions.','confirmed':False})
    assert post_turn(client,headers,m,t['text'],transcript_id=t['id']).status_code==409
    assert client.patch(f'/api/transcripts/{t["id"]}',headers=headers,json={'text':'I have drafted the questions.','confirmed':True}).status_code==200
    assert post_turn(client,headers,m,'Different words',transcript_id=t['id']).status_code==409
    assert post_turn(client,headers,m,'I have drafted the questions.',transcript_id=t['id']).status_code==200
    second=client.post('/api/auth/demo').json();other={'Authorization':'Bearer '+second['token']}
    assert client.patch(f'/api/transcripts/{t["id"]}',headers=other,json={'text':'test','confirmed':True}).status_code==404
    assert client.get(f'/api/meetings/{m["id"]}',headers=other).status_code==404


def test_correction_retry_and_language_handling(setup):
    cfg,store,client,session,headers,course=setup;m=meeting(client,headers,course)
    m=post_turn(client,headers,m,'The survey proves that waiting causes low satisfaction.').json()
    assert m['turn_count']==0 and m['turns'][-1]['kind']=='correction'
    assert m['pending_correction']
    m=post_turn(client,headers,m,'The observational survey shows an association, but it cannot establish causation.',hint_used=True).json()
    assert m['corrections'][0]['retry_success'] is True
    m=post_turn(client,headers,m,'我已经完成了所有问卷题目，接下来需要检查并且重新设计。').json()
    assert m['turn_count']==1 and m['turns'][-1]['kind']=='language_guidance'
    assert not mostly_chinese('I discussed selection bias with 王小明 in our survey.')
    m=client.post(f'/api/meetings/{m["id"]}/end',headers=headers).json();report=m['feedback']
    issue=report['knowledge_issues'][0]
    failed=client.post(f'/api/reports/{report["id"]}/retry',headers=headers,json={'issue_id':issue['id'],'text':'The survey establishes causation.','hint_used':False}).json()
    assert failed['knowledge_issues'][0]['retry_success'] is False
    succeeded=client.post(f'/api/reports/{report["id"]}/retry',headers=headers,json={'issue_id':issue['id'],'text':'Correlation cannot prove causation in this observational survey.','hint_used':True}).json()
    assert succeeded['knowledge_issues'][0]['retry_success'] is True


def test_delete_sanitizes_linked_sources(setup):
    cfg,store,client,session,headers,course=setup;m=meeting(client,headers,course)
    m=post_turn(client,headers,m,'The survey proves that waiting causes low satisfaction.').json()
    report=client.post(f'/api/meetings/{m["id"]}/end',headers=headers).json()['feedback']
    doc=client.get(f'/api/courses/{course["id"]}/documents',headers=headers).json()[0]
    assert report['knowledge_issues'][0]['source_ids']
    assert client.delete(f'/api/documents/{doc["id"]}',headers=headers).status_code==200
    after=client.get(f'/api/reports/{report["id"]}',headers=headers).json()
    assert after['knowledge_issues'][0]['source_ids']==[]
    assert client.get(f'/api/documents/{doc["id"]}/file',headers=headers).status_code==404
    assert store.list(session['user']['id'],'content')==[]
    assert client.get(f'/api/courses/{course["id"]}/phrases',headers=headers).json()==[]


def test_single_claim_and_limits(setup):
    cfg,store,client,session,headers,course=setup
    user_id=session['user']['id'];doc=uid();store.enqueue(user_id,doc)
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda _:store.claim_job(),range(2)))
    assert sum(r is not None for r in results)==1
    assert client.post('/api/meetings',headers=headers,json={'course_id':course['id'],'max_turns':999}).status_code==422
    assert client.post('/api/speech/synthesize',headers=headers,json={'text':'hello','voice_id':'unconfigured-us','speed':1}).status_code==503


def test_provider_failure_no_demo_fallback_and_invalid_citation(setup,monkeypatch):
    cfg,store,client,session,headers,course=setup
    cfg.cicada_ai_mode='real';cfg.openai_api_key='test-never-real';cfg.openai_model='configured-test-model'
    def fail(*a,**kw):raise httpx.ConnectError('offline')
    monkeypatch.setattr(httpx,'post',fail)
    before={p['id'] for p in store.list(session['user']['id'],'phrase')}
    result=client.post(f'/api/courses/{course["id"]}/phrases/generate',headers=headers,json={'scene':'discussion'})
    assert result.status_code==503 and '网络连接失败' in result.json()['detail']
    assert {p['id'] for p in store.list(session['user']['id'],'phrase')}==before
    class Response:
        def raise_for_status(self):pass
        def json(self):return {'status':'completed','output':[{'content':[{'type':'output_text','text':json.dumps({'en':'fabrication','zh':'虚构','source_ids':['not-allowed'],'ai_supplement':False})}]}]}
    monkeypatch.setattr(httpx,'post',lambda *a,**kw:Response())
    result=client.post(f'/api/courses/{course["id"]}/ask',headers=headers,json={'question':'sampling'})
    assert result.status_code==502 and '来源' in result.json()['detail']
    assert len(store.list(session['user']['id'],'log'))==2


def test_delete_active_task_and_update_cannot_resurrect(setup):
    cfg,store,client,session,headers,course=setup
    doc=client.post(f'/api/courses/{course["id"]}/documents',headers=headers,files={'file':('active.pdf',PDF.read_bytes(),'application/pdf')}).json()
    assert client.delete(f'/api/documents/{doc["id"]}',headers=headers).status_code==409
    assert store.get(session['user']['id'],'document',doc['id'])['status']=='queued'
    run_one_job(store,cfg,AI(cfg,store));saved=store.get(session['user']['id'],'document',doc['id'])
    assert client.delete(f'/api/documents/{doc["id"]}',headers=headers).status_code==200
    with pytest.raises(HTTPException):store.update_existing(session['user']['id'],'document',saved)
    with pytest.raises(HTTPException):store.put(session['user']['id'],'content',{'id':uid(),'document_id':doc['id'],'course_id':course['id']})


def test_queue_lease_renew_and_redelivery_attempt_limit(setup):
    cfg,store,client,session,headers,course=setup
    doc=client.post(f'/api/courses/{course["id"]}/documents',headers=headers,files={'file':('test.pdf',PDF.read_bytes(),'application/pdf')}).json()
    job=store.claim_job()
    with store.db() as con:con.execute('UPDATE jobs SET visible_at=0 WHERE id=?',(job['id'],))
    store.refresh_job(job);assert store.claim_job() is None
    with store.db() as con:con.execute("UPDATE jobs SET visible_at=0,attempts=? WHERE id=?",(cfg.max_document_attempts,job['id']))
    run_one_job(store,cfg,AI(cfg,store))
    assert store.get(session['user']['id'],'document',doc['id'])['status']=='failed'
    assert store.claim_job() is None


def test_concurrent_turns_preserve_alternation(setup):
    cfg,store,client,session,headers,course=setup;m=meeting(client,headers,course)
    with ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(lambda text:post_turn(client,headers,m,text),['I drafted the survey.','I will pilot it.']))
    assert all(r.status_code==200 for r in responses)
    saved=client.get(f'/api/meetings/{m["id"]}',headers=headers).json()
    assert saved['turn_count']==2
    assert [t['speaker'] for t in saved['turns'] if t.get('role_id')]==['Maya','Leo','Maya']


def test_real_hallucinated_date_and_uncited_feedback_rejected(setup,monkeypatch):
    cfg,store,client,session,headers,course=setup;m=meeting(client,headers,course)
    cfg.cicada_mode='real';cfg.openai_api_key='test-key';cfg.openai_model='test-model'
    ai=client.app.state.ai
    monkeypatch.setattr(ai,'structured',lambda *a,**kw: {'knowledge_issues':[]} if a[2]=='meeting_assessment' else {'en':'The deadline is 2027-02-04. What next?','zh':'','source_ids':[],'decisions':[]})
    result=post_turn(client,headers,m,'I drafted the survey.');assert result.status_code==502
    assert client.get(f'/api/meetings/{m["id"]}',headers=headers).json()['turn_count']==0
    monkeypatch.setattr(ai,'structured',lambda *a,**kw:{'completion':'done','clear_points':[],'knowledge_issues':[{'original':'sample','suggestion':'correct','explanation':'Unsupported knowledge allegation','source_ids':[],'important':True}],'language_issues':[],'next_steps':[]})
    assert client.post(f'/api/meetings/{m["id"]}/end',headers=headers).status_code==502
    assert store.list(session['user']['id'],'report')==[]


def test_voice_binding_and_request_error_shape(setup):
    cfg,store,client,session,headers,course=setup
    response=client.post('/api/meetings',headers=headers,json={'course_id':course['id'],'max_turns':999})
    assert isinstance(response.json()['detail'],str)
    m=meeting(client,headers,course)
    assert all(r['accent']=='unavailable' for r in m['roles'])


def test_all_document_sections_are_generated_without_prefix_loss(setup):
    cfg,store,client,session,headers,course=setup
    doc={'id':uid(),'course_id':course['id']}
    pages=[{'id':uid(),'document_id':doc['id'],'course_id':course['id'],'page':1,'section':'Long chapter','text':'first-half '*1000+'TAIL_EVIDENCE'}, {'id':uid(),'document_id':doc['id'],'course_id':course['id'],'page':2,'section':'Another chapter','text':'another section '*10}]
    seen=[]
    class FakeAI:
        def structured(self,user_id,course_id,operation,prompt,schema,allowed):
            excerpt=prompt['sources'][0];seen.append(excerpt['text'])
            return {'overview':{'en':excerpt['section'],'zh':'章节'},'cards':[{'title':'concept','en':'source content','zh':'源内容','kind':'concept','source_ids':[excerpt['id']],'ai_supplement':False}],'terms':[],'questions':[]}
    result=generate_content(FakeAI(),session['user']['id'],doc,pages)
    assert len(seen)==3 and any('TAIL_EVIDENCE' in chunk for chunk in seen)
    assert ''.join(seen)==''.join(p['text'] for p in pages)
    assert len(result['cards'])==3


def test_clarification_has_separate_bounded_reply_budget(setup):
    cfg,store,client,session,headers,course=setup;m=meeting(client,headers,course)
    m['max_turns']=4;store.put(session['user']['id'],'meeting',m)
    for _ in range(12):
        response=post_turn(client,headers,m,'',action='repeat')
        assert response.status_code==200
    saved=client.get(f'/api/meetings/{m["id"]}',headers=headers).json()
    assert saved['turn_count']==0 and saved['reply_count']==12
    assert post_turn(client,headers,m,'',action='repeat').status_code==409


def test_phrase_cache_changes_with_new_course_sources(setup):
    cfg,store,client,session,headers,course=setup
    first=client.post(f'/api/courses/{course["id"]}/phrases/generate',headers=headers,json={'scene':'kickoff'}).json()
    doc=client.post(f'/api/courses/{course["id"]}/documents',headers=headers,files={'file':('new.pdf',PDF.read_bytes(),'application/pdf')}).json()
    run_one_job(store,cfg,AI(cfg,store))
    second=client.post(f'/api/courses/{course["id"]}/phrases/generate',headers=headers,json={'scene':'kickoff'}).json()
    assert first[0]['id']!=second[0]['id']


def test_demo_followups_progress_from_supplied_question_to_pilot(setup):
    cfg,store,client,session,headers,course=setup;m=meeting(client,headers,course)
    first=post_turn(client,headers,m,'I have drafted our survey questions.').json()
    assert 'share one question' in first['turns'][-1]['en']
    second=post_turn(client,headers,m,'My survey question is: How satisfied were you with the café?').json()
    assert second['turns'][-1]['en']!=first['turns'][-1]['en']
    assert 'preferred answer' in second['turns'][-1]['en'] and second['turns'][-1]['speaker']=='Maya'
    third=post_turn(client,headers,m,'I will use neutral wording and balanced response options.').json()
    assert 'pilot the question' in third['turns'][-1]['en']
    fourth=post_turn(client,headers,m,'I will pilot it with five volunteers.').json()
    assert 'interpret the questions' in fourth['turns'][-1]['en']
    assert 'five volunteers' not in fourth['turns'][-1]['en']  # No new sample fact is fabricated.
    fifth=post_turn(client,headers,m,'The pilot volunteers found one question confusing.').json()
    assert 'revise that item' in fifth['turns'][-1]['en']
    assert first['turns'][-1]['source_ids']==fourth['turns'][-1]['source_ids']
