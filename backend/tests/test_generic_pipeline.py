"""Two real parsed disciplines through a SIMULATED model HTTP boundary.

Passing this suite proves integration constraints, not live provider quality.
"""
import json
from pathlib import Path
import httpx
import pytest
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.storage import SQLiteStore,uid
from app.documents import run_one_job
from fixture_provider import FixtureProvider

EXAMPLES=Path(__file__).resolve().parents[2]/'examples'/'disciplines'
SUBJECTS=[('mechanics','Forces and motion','net force acceleration','Compare acceleration at two masses under a controlled net force.'),('cell-biology','Membranes and osmosis','osmosis isotonic water','Compare potato mass change across concentrations; control immersion time and temperature.')]

@pytest.fixture
def local_real(tmp_path,monkeypatch):
    cfg=Settings(_env_file=None,cicada_ai_mode='real',cicada_storage_backend='local',openai_api_key='test-only-not-a-real-key',openai_model='fixture-model',database_path=str(tmp_path/'records.sqlite3'),storage_path=str(tmp_path/'files'))
    store=SQLiteStore(cfg);app=create_app(cfg,store);client=TestClient(app)
    provider=FixtureProvider();monkeypatch.setattr(httpx,'post',provider.post)
    auth=client.post('/api/auth/local').json();headers={'Authorization':'Bearer '+auth['token']}
    assert client.get('/api/courses',headers=headers).json()==[]
    return cfg,store,app,client,provider,auth,headers


def create_course(client,headers,title,assignment):
    response=client.post('/api/courses',headers=headers,json={'title':title,'code':'MRKT 201','assignment_requirements':assignment})
    assert response.status_code==200,response.text
    return response.json()


def start_meeting(client,headers,course,topic,assignment):
    response=client.post('/api/meetings',headers=headers,json={'course_id':course['id'],'goal':f'Explain {topic} using the experiment','assignment_requirements':assignment,'shared_facts':'Alex handles measurement. Jordan handles interpretation. No deadline has been agreed.','responsibility':'Evaluate assumptions and evidence','progress':f'Reviewed the lecture on {topic}','task':'Discuss evidence and next steps','region':'UK','level':'B2','roles':[{'id':'alex','name':'Alex','responsibility':'measurement','style':'asks precise evidence questions'},{'id':'jordan','name':'Jordan','responsibility':'interpretation','style':'checks alternatives'}],'max_turns':8,'max_minutes':15})
    assert response.status_code==200,response.text
    return response.json()


def test_two_disciplines_local_real_end_to_end(local_real):
    cfg,store,app,client,provider,auth,headers=local_real
    assert cfg.storage_backend=='local' and cfg.ai_mode=='real'
    assert not cfg.supabase_url
    course_ids=[]
    for filename,title,topic,assignment in SUBJECTS:
        course=create_course(client,headers,title,assignment);cid=course['id'];course_ids.append(cid)
        assert not course.get('example_id'), 'Course code must never select a demo scenario.'
        upload=client.post(f'/api/courses/{cid}/documents',headers=headers,files={'file':(filename+'.pdf',(EXAMPLES/(filename+'.pdf')).read_bytes(),'application/pdf')})
        assert upload.status_code==200
        assert run_one_job(store,cfg,app.state.ai)
        detail=client.get('/api/documents/'+upload.json()['id'],headers=headers).json()
        assert detail['document']['status']=='ready' and detail['document']['ai_status']=='ready'
        assert len(detail['pages'])==2 and detail['cards']
        allowed={p['id'] for p in detail['pages']}
        for card in detail['cards']:assert card['source_ids'] and set(card['source_ids'])<=allowed
        # Irrelevant pages must not be sent merely because they are in the course.
        for n in range(20):
            store.put(auth['user']['id'],'page',{'id':uid(),'document_id':upload.json()['id'],'course_id':cid,'page':100+n,'section':'Unrelated appendix','text':'Medieval poetry manuscript catalogue and historical printing conventions. '*20})
        answer=client.post(f'/api/courses/{cid}/ask',headers=headers,json={'question':topic}).json()
        assert answer['source_ids'] and set(answer['source_ids'])<=allowed
        phrase_response=client.post(f'/api/courses/{cid}/phrases/generate',headers=headers,json={'scene':'progress','topic':topic,'project_context':assignment})
        assert phrase_response.status_code==200,phrase_response.text
        phrase=phrase_response.json()[0]
        assert phrase['source_ids'] and set(phrase['source_ids'])<=allowed
        assert client.patch('/api/phrases/'+phrase['id'],headers=headers,json={'favorite':True}).json()['favorite']
        meeting=start_meeting(client,headers,course,topic,assignment);mid=meeting['id']
        statements=(['I measured acceleration and accounted for the net force.','I changed the mass while controlling the net force.'] if filename=='mechanics' else ['I measured mass change to investigate osmosis.','I considered the membrane and the direction of water movement.'])
        replies=[]
        for statement in statements:
            response=client.post(f'/api/meetings/{mid}/turns',headers=headers,json={'text':statement})
            assert response.status_code==200,response.text
            meeting=response.json();replies.append(meeting['turns'][-1])
        assert replies[0]['en']!=replies[1]['en']
        assert replies[0]['role_id']!=replies[1]['role_id']
        bad='If mass doubles acceleration doubles at the same net force.' if filename=='mechanics' else 'Water stops completely in isotonic conditions.'
        response=client.post(f'/api/meetings/{mid}/turns',headers=headers,json={'text':bad});assert response.status_code==200,response.text
        corrected=response.json();assert corrected.get('pending_correction')
        assert corrected['turns'][-1]['source_ids'] and set(corrected['turns'][-1]['source_ids'])<=allowed
        good='At fixed net force, doubling mass halves acceleration.' if filename=='mechanics' else 'Water still moves both ways in isotonic conditions, with no net movement.'
        response=client.post(f'/api/meetings/{mid}/turns',headers=headers,json={'text':good,'hint_used':True});assert response.status_code==200,response.text
        assert any(i.get('retry_success') is True for i in response.json()['corrections'])
        ended=client.post(f'/api/meetings/{mid}/end',headers=headers);assert ended.status_code==200,ended.text
        report=ended.json()['feedback'];assert report['knowledge_issues']
        assert all(i['source_ids'] and set(i['source_ids'])<=allowed for i in report['knowledge_issues'])
        retried=client.post(f'/api/reports/{report["id"]}/retry',headers=headers,json={'issue_id':report['knowledge_issues'][0]['id'],'text':good,'hint_used':False})
        assert retried.status_code==200,retried.text
        assert retried.json()['knowledge_issues'][0]['retry_success'] is True
        blob=json.dumps([detail,answer,phrase,ended.json()],ensure_ascii=False).lower()
        assert all(word not in blob for word in ('café','cafe','survey','market research','问卷','咖啡'))
        for operation,prompt in provider.calls:
            if not operation.startswith('meeting_'):continue
            sources=prompt.get('sources',[])
            assert len(sources)<=6
            assert sum(len(p['text']) for p in sources)<=12000
            assert all('Medieval poetry' not in p['text'] for p in sources)
        # Reopen the local store without re-generating saved history.
        reopened=TestClient(create_app(cfg,SQLiteStore(cfg)))
        assert reopened.get(f'/api/reports/{report["id"]}',headers=headers).json()['id']==report['id']
        assert reopened.get(f'/api/courses/{cid}/phrases',headers=headers).json()[0]['favorite']
    operations={op for op,_ in provider.calls}
    assert {'document_section','course_answer','phrases_generate','meeting_greeting','meeting_assessment','meeting_reply','meeting_feedback','meeting_retry','correction_retry'}<=operations
    assert len(course_ids)==2
