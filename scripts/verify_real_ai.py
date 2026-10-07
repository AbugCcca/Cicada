"""Exercise two disciplines through the configured REAL AI mode.

An actual provider key is required on API/Worker, not in this script. With a test
endpoint this verifies only integration: use --simulated to label the report.
Run only after the user chooses to incur the relevant provider calls.
"""
import argparse
import json
import os
from pathlib import Path
import time
from verify_live import request,upload

ROOT=Path(__file__).resolve().parents[1]
CASES=[
 {'file':'mechanics','title':'Forces and Motion','topic':'net force mass acceleration','assignment':'Compare acceleration at two masses under controlled net force. Explain friction and assumptions.','answers':['I measured acceleration and accounted for the net force.','I changed the mass while controlling the net force.'],'incorrect':'If mass doubles acceleration doubles at the same net force.','correct':'At a fixed net force, doubling mass halves the acceleration.'},
 {'file':'cell-biology','title':'Membranes and Osmosis','topic':'osmosis isotonic water movement','assignment':'Compare potato mass changes across three solution concentrations. Control time and temperature.','answers':['I measured mass change to investigate osmosis.','I considered the membrane and the direction of water movement.'],'incorrect':'Water stops completely in isotonic conditions.','correct':'Water still moves both ways in isotonic conditions, with no net movement.'}
]

def run(simulated,output):
 health=request('/health')
 assert health['ai_mode']=='real','Use CICADA_AI_MODE=real.'
 assert health['ai_configured'],'Configure OPENAI_API_KEY and OPENAI_MODEL on API and Worker, then restart both.'
 token=os.environ.get('CICADA_TEST_TOKEN')
 if not token:
  assert health['auth_mode']=='local','Set CICADA_TEST_TOKEN to a test user JWT for Supabase.'
  token=request('/auth/local',data={},method='POST')['token']
 evidence=[]
 for case in CASES:
  course=request('/courses',token,{'title':case['title'],'code':'GENERAL TEST','assignment_requirements':case['assignment']},'POST');cid=course['id']
  doc=upload(f'/courses/{cid}/documents',token,case['file']+'.pdf',(ROOT/'examples'/'disciplines'/(case['file']+'.pdf')).read_bytes())
  deadline=time.monotonic()+300
  while True:
   detail=request('/documents/'+doc['id'],token)
   if detail['document']['status'] not in ['queued','processing']:break
   assert time.monotonic()<deadline,'Worker timed out.'
   time.sleep(1)
  assert detail['document']['status']=='ready',detail['document'].get('error')
  assert detail['document']['ai_status']=='ready' and detail['cards'],'Real document generation did not finish.'
  sources={p['id']:p for p in detail['pages']}
  assert all(c['source_ids'] and set(c['source_ids'])<=sources.keys() for c in detail['cards'] if not c.get('ai_supplement'))
  answer=request(f'/courses/{cid}/ask',token,{'question':case['topic']},'POST')
  phrases=request(f'/courses/{cid}/phrases/generate',token,{'scene':'progress','topic':case['topic'],'project_context':case['assignment'],'level':'B2','region':'UK'},'POST')
  assert phrases and any(p['source_ids'] for p in phrases),'Expected course-related phrase references.'
  meeting=request('/meetings',token,{'course_id':cid,'goal':'Explain '+case['topic'],'assignment_requirements':case['assignment'],'responsibility':'Evaluate assumptions and evidence','progress':'Reviewed the course notes','task':'Discuss results, identify an error and agree next steps','shared_facts':'Alex measures; Jordan interprets. No deadline has been agreed.','roles':[{'id':'alex','name':'Alex','responsibility':'measurement','style':'ask precise evidence questions'},{'id':'jordan','name':'Jordan','responsibility':'interpretation','style':'check alternatives'}],'max_turns':8,'max_minutes':15},'POST')
  mid=meeting['id'];followups=[]
  for statement in case['answers']:
   meeting=request(f'/meetings/{mid}/turns',token,{'text':statement},'POST');followups.append(meeting['turns'][-1]['en'])
  assert followups[0]!=followups[1],'Model repeated its follow-up despite different student input.'
  meeting=request(f'/meetings/{mid}/turns',token,{'text':case['incorrect']},'POST')
  ended=request(f'/meetings/{mid}/end',token,{},'POST');report=ended['feedback']
  assert report['knowledge_issues'],'Expected evidence-supported correction of the intentional conceptual error.'
  assert all(i['source_ids'] and set(i['source_ids'])<=sources.keys() for i in report['knowledge_issues'])
  issue=report['knowledge_issues'][0]
  retry=request(f'/reports/{report["id"]}/retry',token,{'issue_id':issue['id'],'text':case['correct'],'hint_used':False},'POST')
  material={'course':case['title'],'cards':detail['cards'],'sources':list(sources.values()),'answer':answer,'phrases':phrases,'followups':followups,'report':retry}
  serialized=json.dumps(material,ensure_ascii=False).lower()
  assert all(word not in serialized for word in ['café','cafe','survey','问卷','咖啡']),'Unrelated sample vocabulary leaked into the course.'
  evidence.append(material)
 result={'verification':'simulated-provider integration ONLY' if simulated else 'live-provider execution; semantic review still required','passed_automatic_checks':True,'requires_manual_review':'Check each citation against its page, follow-up relevance, and correction accuracy. Distinct wording alone is not proof of model quality.','courses':evidence}
 output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(result,ensure_ascii=False,indent=2))
 print(json.dumps({'status':'passed','provider':'simulated' if simulated else 'live','report':str(output),'manual_review_required':True}))

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--simulated',action='store_true');parser.add_argument('--output',type=Path,default=ROOT/'data'/'verification'/'real-ai.json');args=parser.parse_args();run(args.simulated,args.output)
