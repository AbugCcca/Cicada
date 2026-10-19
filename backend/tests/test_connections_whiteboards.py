"""Secrets, protocol boundaries and whiteboard ownership; all providers here are simulated."""
import base64
import io
import json
from pathlib import Path
import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from app.ai import AI,obj,STRING
from app.config import Settings
from app.main import create_app
from app.storage import SQLiteStore
from fixture_provider import FixtureProvider

@pytest.fixture
def env(tmp_path):
 cfg=Settings(_env_file=None,cicada_ai_mode='demo',database_path=str(tmp_path/'db.sqlite3'),storage_path=str(tmp_path/'files'))
 app=create_app(cfg);c=TestClient(app);a=c.post('/api/auth/local').json();b=c.post('/api/auth/local').json()
 return cfg,app,c,{'Authorization':'Bearer '+a['token']},{'Authorization':'Bearer '+b['token']},a['user']['id']


def test_saved_key_encrypted_hidden_and_isolated(env):
 cfg,app,c,a,b,uid=env;secret='test-only-tenant-credential'
 r=c.put('/api/model-connection',headers=a,json={'provider':'chat_completions','base_url':'https://api.example.com/v1/chat/completions','model':'test-model','api_key':secret})
 assert r.status_code==200,r.text
 assert r.json()['api_key_configured'] and r.json()['base_url']=='https://api.example.com/v1'
 assert secret not in r.text and 'encrypted_key' not in r.text
 assert secret not in json.dumps(app.state.store.list(uid,'model_connection'))
 assert app.state.ai.config_for(uid).openai_api_key==secret
 assert (Path(cfg.database_path).parent/'service-config.key').stat().st_mode&0o777==0o600
 assert c.get('/api/model-connection',headers=b).json()['saved'] is False
 assert c.get('/api/health',headers=a).json()['ai_mode']=='real'
 assert c.get('/api/health',headers=b).json()['ai_mode']=='demo'
 reopened=TestClient(create_app(cfg));assert reopened.get('/api/model-connection',headers=a).json()['api_key_configured']
 kept=c.put('/api/model-connection',headers=a,json={'provider':'chat_completions','base_url':'https://api.example.com/v1','model':'another-model'})
 assert kept.status_code==200
 changed=c.put('/api/model-connection',headers=a,json={'provider':'chat_completions','base_url':'https://other.example.com/v1','model':'another-model'})
 assert changed.status_code==422
 assert c.delete('/api/model-connection',headers=a).status_code==200
 assert c.get('/api/health',headers=a).json()['ai_mode']=='demo'


@pytest.mark.parametrize('url',['http://api.example.com/v1','https://user:pass@api.example.com/v1','https://api.example.com/v1?key=secret','https://169.254.169.254/v1'])
def test_unsafe_or_key_bearing_endpoint_rejected(env,url):
 _,_,c,a,_,_=env
 r=c.put('/api/model-connection',headers=a,json={'provider':'chat_completions','base_url':url,'model':'model','api_key':'dummy'})
 assert r.status_code==422


@pytest.mark.parametrize('provider',['ollama','chat_completions','responses'])
def test_real_adapter_uses_selected_protocol_and_schema(env,monkeypatch,provider):
 cfg,app,c,a,_,uid=env
 body={'provider':provider,'base_url':'http://127.0.0.1:11434' if provider=='ollama' else 'https://api.example.com/v1','model':'qwen3:4b' if provider=='ollama' else 'model','api_key':'' if provider=='ollama' else 'test-key'}
 assert c.put('/api/model-connection',headers=a,json=body).status_code==200
 calls=[]
 def post(url,**kw):
  calls.append((url,kw));data={'message':'Cicada service test'}
  if provider=='ollama':
   assert kw['json']['think'] is False and kw['json']['format']['properties']['message']
   result={'done':True,'done_reason':'stop','message':{'content':json.dumps(data)},'prompt_eval_count':4,'eval_count':4}
  elif provider=='chat_completions':
   assert kw['json']['response_format']['json_schema']['strict']
   result={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(data)}}]}
  else:result={'status':'completed','output':[{'content':[{'type':'output_text','text':json.dumps(data)}]}]}
  return httpx.Response(200,json=result,request=httpx.Request('POST',url))
 monkeypatch.setattr(httpx,'post',post)
 response=c.post('/api/services/text/test',headers=a)
 assert response.status_code==200 and response.json()['last_test']['success'],response.text
 assert calls[0][0].endswith({'ollama':'/api/chat','chat_completions':'/chat/completions','responses':'/responses'}[provider])
 if provider=='ollama':assert 'headers' not in calls[0][1]


def meeting(c,a,course_id):
 r=c.post('/api/meetings',headers=a,json={'course_id':course_id,'goal':'Explain forces','responsibility':'Explain the diagram','task':'Explain Newton second law','practice_kind':'retell','roles':[{'id':'a','name':'Sprig','responsibility':'Listen','style':'Ask a question'},{'id':'b','name':'Pebble','responsibility':'Check evidence','style':'Clarify'}]})
 assert r.status_code==200,r.text
 return r.json()


def node(text='F = ma'):
 return {'id':'note1','type':'rect','x':60,'y':80,'width':300,'height':100,'text':text,'color':'#32644c','points':[]}


def test_board_versions_ownership_and_turn_snapshot(env):
 cfg,app,c,a,b,uid=env;course=c.post('/api/courses',headers=a,json={'title':'Mechanics'}).json();m=meeting(c,a,course['id']);path=f"/api/meetings/{m['id']}/whiteboard"
 assert c.get(path,headers=b).status_code==404
 assert c.put(path,headers=b,json={'nodes':[node()]}).status_code==404
 board=c.put(path,headers=a,json={'revision':0,'nodes':[node()]}).json();assert board['revision']==1
 assert c.put(path,headers=a,json={'revision':0,'nodes':[node('wrong')]}).status_code==409
 assert c.post(f"/api/meetings/{m['id']}/turns",headers=a,json={'text':'The diagram shows force and acceleration.','whiteboard_revision':2}).status_code==409
 reply=c.post(f"/api/meetings/{m['id']}/turns",headers=a,json={'text':'The diagram shows force and acceleration.','whiteboard_revision':1})
 assert reply.status_code==200,reply.text
 student=reply.json()['turns'][-2];assert student['whiteboard']['nodes'][0]['text']=='F = ma'
 c.put(path,headers=a,json={'revision':1,'nodes':[node('a = F/m')]})
 assert TestClient(create_app(cfg)).get(path,headers=a).json()['nodes'][0]['text']=='a = F/m'
 assert c.get(f"/api/meetings/{m['id']}",headers=a).json()['turns'][-2]['whiteboard']['nodes'][0]['text']=='F = ma'
 assert c.put(path,headers=a,json={'revision':2,'nodes':[node()],'snapshot_png':'data:image/png;base64,invalid'}).status_code==422
 bad=node();bad['x']=-5;assert c.put(path,headers=a,json={'revision':2,'nodes':[bad]}).status_code==422


def test_board_image_only_sent_when_model_declares_support(env,monkeypatch):
 _,app,c,a,_,uid=env;course=c.post('/api/courses',headers=a,json={'title':'Mechanics'}).json();m=meeting(c,a,course['id'])
 raw=io.BytesIO();Image.new('RGB',(1000,650),'white').save(raw,format='PNG');png='data:image/png;base64,'+base64.b64encode(raw.getvalue()).decode()
 board=c.put(f"/api/meetings/{m['id']}/whiteboard",headers=a,json={'revision':0,'nodes':[node()],'snapshot_png':png}).json()
 assert c.post(f"/api/meetings/{m['id']}/turns",headers=a,json={'text':'Look at this diagram.','whiteboard_revision':1,'whiteboard_use_image':True}).status_code==422
 c.put('/api/model-connection',headers=a,json={'provider':'chat_completions','base_url':'https://api.example.com/v1','model':'vision-model','api_key':'test-key','supports_vision':True})
 calls=[]
 def post(url,**kw):
  calls.append(kw['json'])
  return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':'{"message":"seen"}'}}]},request=httpx.Request('POST',url))
 monkeypatch.setattr(httpx,'post',post)
 result=app.state.ai.structured(uid,course['id'],'test_image',{'task':'Describe image','_whiteboard_image':png},obj({'message':STRING}),[])
 assert result['message']=='seen' and calls[0]['messages'][1]['content'][1]['image_url']['url'].startswith('data:image/png;')


def test_failed_provider_keeps_old_turns_and_whiteboard(env,monkeypatch):
 _,app,c,a,_,_=env;course=c.post('/api/courses',headers=a,json={'title':'Mechanics'}).json();m=meeting(c,a,course['id'])
 c.put('/api/model-connection',headers=a,json={'provider':'ollama','base_url':'http://127.0.0.1:11434','model':'qwen3:4b'})
 c.put(f"/api/meetings/{m['id']}/whiteboard",headers=a,json={'revision':0,'nodes':[node()]})
 def failing(*args,**kwargs):raise httpx.ConnectError('not a safe provider message')
 monkeypatch.setattr(httpx,'post',failing)
 response=c.post(f"/api/meetings/{m['id']}/turns",headers=a,json={'text':'The diagram shows forces.','whiteboard_revision':1})
 assert response.status_code==503 and 'not a safe' not in response.text
 assert len(c.get(f"/api/meetings/{m['id']}",headers=a).json()['turns'])==len(m['turns'])
 assert c.get(f"/api/meetings/{m['id']}/whiteboard",headers=a).json()['revision']==1


def test_model_error_gate_avoids_forcing_correct_board_into_issue_array(env,monkeypatch):
 _,app,c,a,_,uid=env
 course=c.post('/api/courses',headers=a,json={'title':'Mechanics'}).json();m=meeting(c,a,course['id'])
 document=app.state.store.put(uid,'document',{'course_id':course['id'],'title':'Mechanics.pdf'})
 app.state.store.put(uid,'page',{'course_id':course['id'],'document_id':document['id'],'page':1,'section':'Net force','text':'At constant net force, acceleration equals force divided by mass. Doubling mass halves acceleration.'})
 c.put(f"/api/meetings/{m['id']}/whiteboard",headers=a,json={'revision':0,'nodes':[node('F = 8 N; m = 4 kg; a = 2 m/s2')]})
 c.put('/api/model-connection',headers=a,json={'provider':'responses','base_url':'https://api.example.com/v1','model':'fixture','api_key':'test-only'})
 provider=FixtureProvider();monkeypatch.setattr(httpx,'post',provider.post)
 result=c.post(f"/api/meetings/{m['id']}/turns",headers=a,json={'text':'I explained net force on my board.','whiteboard_revision':1})
 assert result.status_code==200,result.text
 assert result.json()['turns'][-1]['kind']=='response' and not result.json()['corrections']
 assert 'meeting_claim_check' in [op for op,_ in provider.calls]
 assert 'meeting_assessment' not in [op for op,_ in provider.calls]


def test_unconfirmed_report_error_not_added_to_learning_archive(env,monkeypatch):
 _,app,c,a,_,uid=env
 course=c.post('/api/courses',headers=a,json={'title':'Mechanics'}).json();m=meeting(c,a,course['id'])
 document=app.state.store.put(uid,'document',{'course_id':course['id'],'title':'Mechanics.pdf'})
 page=app.state.store.put(uid,'page',{'course_id':course['id'],'document_id':document['id'],'page':1,'section':'Net force','text':'Acceleration equals net force divided by mass.'})
 c.post(f"/api/meetings/{m['id']}/turns",headers=a,json={'text':'I reviewed net force and mass.'})
 c.put('/api/model-connection',headers=a,json={'provider':'responses','base_url':'https://api.example.com/v1','model':'fixture','api_key':'test-only'})
 provider=FixtureProvider()
 def post(url,**kwargs):
  data=provider.generate(kwargs['json'])
  if kwargs['json']['text']['format']['name']=='meeting_feedback':
   body=json.loads(data['output'][0]['content'][0]['text']);body['knowledge_issues']=[{'original':'I reviewed net force and mass.','suggestion':'I reviewed net force and mass.','explanation':'False candidate','source_ids':[page['id']],'important':True}];data['output'][0]['content'][0]['text']=json.dumps(body)
  return httpx.Response(200,json=data,request=httpx.Request('POST',url))
 monkeypatch.setattr(httpx,'post',post)
 result=c.post(f"/api/meetings/{m['id']}/end",headers=a)
 assert result.status_code==200,result.text
 assert not result.json()['feedback']['knowledge_issues']
 assert '未获依据确认' in result.json()['feedback']['completion']


def test_lost_encryption_key_does_not_block_configuration_recovery(env):
 from cryptography.fernet import Fernet
 cfg,_,c,a,_,_=env
 payload={'provider':'responses','base_url':'https://api.example.com/v1','model':'test','api_key':'test-credential'}
 assert c.put('/api/model-connection',headers=a,json=payload).status_code==200
 (Path(cfg.database_path).parent/'service-config.key').write_bytes(Fernet.generate_key())
 assert c.get('/api/model-connection',headers=a).status_code==200
 health=c.get('/api/health',headers=a);assert health.status_code==200 and health.json()['model_config_error'] and not health.json()['ai_configured']
 assert c.get('/api/services',headers=a).json()['text']['state']=='failed'
 assert c.put('/api/model-connection',headers=a,json={**payload,'api_key':'new-test-credential'}).status_code==200
 assert c.get('/api/health',headers=a).json()['ai_configured'] is True
