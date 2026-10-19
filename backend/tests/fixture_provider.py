"""Explicit test-only Responses double. Never imported by application code.

This verifies request routing, source scope and persistence; it is NOT a model
quality evaluation and must never be used as an application fallback.
"""
import json

class FixtureProvider:
    def __init__(self):self.calls=[]

    def generate(self,request):
        operation=request['text']['format']['name']
        prompt=json.loads(request['input'])
        self.calls.append((operation,prompt))
        raw=json.dumps(prompt,ensure_ascii=False).lower()
        biology=any(word in raw for word in ['osmosis','isotonic','potato','biology'])
        topic='osmosis' if biology else 'net force'
        fact=('In isotonic conditions, water still moves in both directions with no net movement.' if biology else 'For constant mass, acceleration equals net force divided by mass.')
        sources=prompt.get('sources',[])
        refs=[sources[0]['id']] if sources else []
        turns=prompt.get('turns',prompt.get('meeting',{}).get('turns',[]))
        students=[t['en'] for t in turns if not t.get('role_id')]
        answer=prompt.get('answer',prompt.get('student_answer',prompt.get('text',students[-1] if students else '')))
        if not isinstance(answer,str):answer=json.dumps(answer)
        bad='stops completely' in answer.lower() or 'mass doubles acceleration doubles' in answer.lower()
        def issue():
            return {'original':answer,'suggestion':fact,'explanation':'请依据本课程中的定义区分这些概念。','source_ids':refs,'important':True}
        if operation=='service_text_test':data={'message':'Cicada service test'}
        elif operation=='retrieval_query':data={'queries':['osmosis isotonic water movement' if biology else 'net force mass acceleration']}
        elif operation=='document_section':
            if sources and sources[0].get('page')==2:
                fact=('In a hypotonic solution, a plant cell takes up water and becomes turgid.' if biology else 'Subtract opposing friction from the applied pull to find the horizontal net force.')
            data={'overview':{'en':f'Understand {topic} using the supplied lecture.','zh':'根据本页课程资料理解核心概念。'},'cards':[{'title':topic.title(),'en':fact,'zh':'结合本页定义，区分容易混淆的概念。','kind':'concept','source_ids':refs,'ai_supplement':False}], 'terms':[{'en':topic,'zh':'渗透作用' if biology else '合力','meaning':'该术语在当前课程中的具体含义。','source_ids':refs}], 'questions':[{'en':f'How would you apply {topic} to the assignment?','zh':'如何将本概念应用于作业？','source_ids':refs}]}
        elif operation=='course_answer':data={'en':fact,'zh':'该结论来自检索到的本课程资料。','source_ids':refs,'ai_supplement':False}
        elif operation=='phrases_generate':
            en=f'I have reviewed {topic}, and I will check the assumptions in our experiment.'
            data={'phrases':[{'en':en,'zh':'汇报已完成的概念复习，并说明下一步检查实验假设。','simple':f'I studied {topic}. I will check our experiment.','natural':en,'slots':['[concept]','[assumptions]'],'source_ids':refs}]}
        elif operation in ('meeting_claim_check','meeting_issue_check'):data={'reason':'Contradicted by source' if bad else 'No contradicted claim','has_error':bad}
        elif operation=='meeting_assessment':data={'knowledge_issues':[issue()] if bad else []}
        elif operation in ('meeting_retry','correction_retry'):data={'success':not bad,'explanation':'本次重答解决了当前纠正点；单次回答不代表完全掌握。'}
        elif operation=='meeting_feedback':
            meeting=prompt.get('meeting',{})
            incorrect=next((t for t in students if 'stops completely' in t.lower() or 'mass doubles acceleration doubles' in t.lower()),None)
            if incorrect:answer=incorrect
            data={'completion':'已讨论本课实验、证据与一个概念纠正点。','clear_points':[f'You discussed {topic} in the current assignment.'],'knowledge_issues':[issue()] if incorrect else [],'language_issues':[],'next_steps':meeting.get('decisions',[])}
        elif operation.startswith('meeting_'):
            role=prompt.get('current_role',{})
            latest=students[-1] if students else ''
            if operation=='meeting_greeting':en=f"Hello. Let's discuss {topic}. What have you completed in your assigned part?"
            elif operation=='meeting_rephrase':en=f'Could you explain your latest result about {topic} in one example?'
            elif biology:
                en=('You described water movement. How would equal immersion time help your comparison?' if 'measured' in latest.lower() else 'You mentioned the membrane. What can your mass measurements show about net water movement?')
            else:
                en=('You measured acceleration. How would you separate friction from the applied pull?' if 'measured' in latest.lower() else 'You changed the mass. What must stay constant to compare the resulting acceleration?')
            data={'en':en,'zh':'请结合刚才的回答与课程资料进一步说明。','source_ids':refs,'decisions':[]}
        else:
            # Connection probes intentionally have their own tiny schema.
            properties=request['text']['format']['schema']['properties']
            data={key:True if prop.get('type')=='boolean' else 'connection verified' for key,prop in properties.items()}
        return {'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(data,ensure_ascii=False)}]}],'usage':{'input_tokens':120,'output_tokens':80}}

    def post(self,url,**kwargs):
        import httpx
        assert url.rstrip('/').endswith('/responses'),url
        return httpx.Response(200,json=self.generate(kwargs['json']),request=httpx.Request('POST',url))
