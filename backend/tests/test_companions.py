"""Persistent companion choice and role visuals must not reset learning data."""
import httpx
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app
from app.storage import SQLiteStore
from fixture_provider import FixtureProvider

def environment(tmp_path,real=False):
 cfg=Settings(_env_file=None,cicada_storage_backend='local',cicada_ai_mode='real' if real else 'demo',database_path=str(tmp_path/'db.sqlite3'),storage_path=str(tmp_path/'files'),openai_api_key='test-only' if real else '',openai_model='fixture' if real else '')
 client=TestClient(create_app(cfg));alice=client.post('/api/auth/local').json();bob=client.post('/api/auth/local').json()
 return cfg,client,{'Authorization':'Bearer '+alice['token']},{'Authorization':'Bearer '+bob['token']}

def test_companion_persists_and_stays_user_scoped(tmp_path):
 cfg,client,alice,bob=environment(tmp_path)
 course=client.post('/api/courses',headers=alice,json={'title':'My original course'}).json()
 changed=client.patch('/api/profile',headers=alice,json={'companion_id':'star','reduce_motion':True})
 assert changed.status_code==200
 reopened=TestClient(create_app(cfg,SQLiteStore(cfg)))
 assert reopened.get('/api/profile',headers=alice).json()['companion_id']=='star'
 assert reopened.get('/api/profile',headers=alice).json()['reduce_motion'] is True
 assert reopened.get('/api/profile',headers=bob).json()['companion_id'] is None
 assert reopened.get('/api/courses',headers=alice).json()[0]['id']==course['id']
 assert client.patch('/api/profile',headers=alice,json={'companion_id':'unknown-pet'}).status_code==422

def test_role_avatars_and_retelling_restore_without_overwriting_roles(tmp_path):
 cfg,client,alice,bob=environment(tmp_path)
 course=client.post('/api/courses',headers=alice,json={'title':'Biology'}).json()
 payload={'course_id':course['id'],'practice_kind':'retell','goal':'osmosis','responsibility':'Explain the concept','task':'Explain osmosis with an example','roles':[{'id':'a','name':'Sprig','avatar_id':'leaf','responsibility':'Listen','style':'Ask one question'},{'id':'b','name':'Coral','avatar_id':'star','responsibility':'Check evidence','style':'Ask for an example'}]}
 m=client.post('/api/meetings',headers=alice,json=payload)
 assert m.status_code==200,m.text
 m=m.json();assert 'explain' in m['turns'][0]['en'].lower()
 assert m['roles'][0]['avatar_id']=='leaf' and m['roles'][1]['avatar_id']=='star'
 restored=TestClient(create_app(cfg)).get('/api/meetings/'+m['id'],headers=alice).json()
 assert restored['practice_kind']=='retell' and restored['roles']==m['roles']
 assert client.get('/api/meetings/'+m['id'],headers=bob).status_code==404
 clarified=client.post('/api/meetings/'+m['id']+'/turns',headers=alice,json={'action':'rephrase'}).json()
 assert 'explain the concept' in clarified['turns'][-1]['en'].lower()
 guided=client.post('/api/meetings/'+m['id']+'/turns',headers=alice,json={'text':'这个概念的意思我暂时只能用中文表达，请帮助我'}).json()
 assert 'This concept means' in guided['turns'][-1]['en']
 ended=client.post('/api/meetings/'+m['id']+'/end',headers=alice).json()
 assert '专业知识与开放式语言评估需启用真实 AI' in ended['feedback']['completion']
 payload['roles'][0]['avatar_id']='human';assert client.post('/api/meetings',headers=alice,json=payload).status_code==422

def test_real_retelling_uses_concept_prompt_not_project_update(tmp_path,monkeypatch):
 cfg,client,alice,_=environment(tmp_path,real=True);provider=FixtureProvider();monkeypatch.setattr(httpx,'post',provider.post)
 course=client.post('/api/courses',headers=alice,json={'title':'Biology'}).json()
 response=client.post('/api/meetings',headers=alice,json={'course_id':course['id'],'practice_kind':'retell','goal':'osmosis','responsibility':'Explain the concept','task':'Retell the concept','roles':[{'id':'a','name':'Sprig','avatar_id':'leaf','responsibility':'Listen','style':'Ask one question'},{'id':'b','name':'Coral','avatar_id':'star','responsibility':'Check evidence','style':'Ask for an example'}]})
 assert response.status_code==200,response.text
 prompt=next(prompt for operation,prompt in provider.calls if operation=='meeting_greeting')
 assert prompt['shared_project']['practice_kind']=='retell'
 assert 'own English words' in prompt['task'] and 'Do not turn it into project progress reporting' in prompt['task']
