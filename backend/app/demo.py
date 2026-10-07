"""Authored, explicitly labelled fixtures tied to the four-page example PDF only."""
import re
from pathlib import Path
from .storage import uid,now
from .expression_profiles import choose

SCENE_EXPRESSIONS={
'classroom': [('Correlation does not establish causation. A third factor may explain the relationship.','相关性不等于因果性，第三个因素可能解释这种关系。','Two things change together, but one may not cause the other.','An association alone does not establish a causal relationship.',['[factor]']),('Our convenience sample can describe these respondents, but it may not represent all students.','便利样本可以描述受访者，但未必代表全体学生。','Our sample may not represent everyone.','We should be cautious about generalising beyond our sample.',['[sample]'])],
'kickoff':[('Could we first agree on the research question and who will handle each task?','先确认研究问题和分工。','Let’s agree on our question and tasks.','Shall we clarify the research question and allocate responsibilities?',['[research question]','[task]']),('I can draft the survey, while Maya reviews the data and Leo prepares the presentation.','明确自己负责问卷，Maya负责分析，Leo负责展示。','I can write the survey.','I would be happy to take responsibility for the survey design.',['[responsibility]'])],
'progress':[('I have drafted the survey questions. I am checking for leading wording, and my next step is a small pilot.','汇报已完成问卷草稿，正在检查诱导性措辞，下一步小规模试测。','I wrote the questions. Next, I will test them.','I have completed the first draft and am reviewing question neutrality before piloting the survey.',['[completed task]','[difficulty]','[next step]']),('One difficulty is selection bias: students near the café may be easier to recruit. Could we discuss how to reach other students?','说明招募困难并邀请讨论，关联选择偏差。','It is hard to reach students away from the café.','A concern is selection bias in recruitment; could we consider a broader recruitment strategy?',['[difficulty]','[recruitment strategy]'])],
'discussion':[('I suggest adding a pilot survey because it could reveal unclear or leading questions.','提出建议并解释依据。','Let’s test the questions first.','My suggestion would be to pilot the survey so that we can identify ambiguous wording.',['[suggestion]','[reason]']),('I see your point. However, our observational data cannot show that waiting time causes lower satisfaction.','先认可观点，再礼貌提醒观察性数据不能证明因果。','I understand, but we cannot prove a cause.','I agree that the pattern is useful, though I would be cautious about making a causal claim.',['[pattern]','[limitation]'])],
'clarification':[('Could you repeat the last point, please?','礼貌请求重复。','Please say that again.','Would you mind repeating the last point?',['[point]']),('When you say “selection bias”, do you mean that some students are more likely to enter our sample?','确认专业术语的具体含义。','Does selection bias mean some people are easier to include?','Could I check my understanding of selection bias in this context?',['[term]','[meaning]'])],
'closing':[('To summarise, I will revise the survey, Maya will review the analysis, and Leo will prepare the slides.','总结已确认分工，避免新增未经确认的事实。','I will revise the survey; Maya and Leo will handle their tasks.','Let me summarise the responsibilities we have agreed on.',['[owner]','[task]']),('Could we confirm the deadline and the next check-in before we finish?','结束前确认截止日期及下次沟通时间。','When is the deadline and our next check-in?','Before we wrap up, shall we confirm the deadline and our next meeting?',['[deadline]','[check-in]'])],
}


def example_content(document_id,pages):
    refs={p['page']:p['id'] for p in pages}
    def card(title,en,zh,page,kind='concept'):
        return {'id':uid(),'title':title,'en':en,'zh':zh,'kind':kind,'source_ids':[refs[page]],'ai_supplement':False}
    return {'id':uid(),'document_id':document_id,'generated_mode':'demo','overview':{'en':'Design a neutral campus café survey, evaluate sampling limits, and communicate observational findings cautiously. The project separates survey design, data analysis and presentation duties.','zh':'设计中立的校园咖啡馆调查，理解抽样局限，谨慎表达观察性结果；将问卷设计、数据分析和展示分工连接起来。'},'cards':[
        card('Research question · 研究问题','A focused research question guides the survey. Ask about waiting experience and satisfaction; avoid wording that implies the desired answer.','研究问题应具体并指导问卷；调查等候体验与满意度，避免暗示期望答案的诱导性措辞。',1),
        card('Sampling & selection bias · 抽样与选择偏差','Convenience sampling recruits people who are easy to reach. A probability sample gives each eligible person a known selection chance; it is different from allocating participants randomly to treatments.','便利抽样选择容易接触的人；概率抽样赋予符合条件者已知入样概率，与随机分配实验处理不同。',2),
        card('Correlation ≠ causation · 相关不等于因果','The café table shows lower mean satisfaction in longer waiting-time groups. It is observational and based on 60 convenience respondents. Group means do not establish causation or an individual-level correlation coefficient.','咖啡馆表格中等候较长组的平均满意度较低。60名便利样本的观察数据不能证明因果，也不能据组均值推算个体相关系数。',3,'confusion'),
        card('Project roles & deliverables · 项目分工','The student designs the survey, Maya analyses data, and Leo prepares the presentation. The shared deadline is 16 October 2026. Claims must acknowledge observational and sampling limits.','学生负责问卷设计，Maya分析数据，Leo制作展示；共同截止日期为2026年10月16日，结论需说明观察性研究和抽样局限。',4,'project')],
        'terms':[
            {'en':'leading question','zh':'诱导性问题','meaning':'Question wording suggests or favours an answer. 问题的措辞暗示或偏向某种答案。','source_ids':[refs[1]]},
            {'en':'convenience sample','zh':'便利样本','meaning':'People recruited because they are readily accessible. 因易于接触而被招募的受访者。','source_ids':[refs[2]]},
            {'en':'selection bias','zh':'选择偏差','meaning':'Recruitment may overrepresent some groups and underrepresent others. 招募导致一些群体过多、另一些群体不足。','source_ids':[refs[2]]},
            {'en':'correlation','zh':'相关性','meaning':'An association between variables; this alone does not prove a causal effect. 变量间的联系，单凭联系不能证明因果。','source_ids':[refs[3]]}],
        'questions':[
            {'en':'How would you rewrite a leading survey question?','zh':'你会如何改写一个诱导性问卷问题？','source_ids':[refs[1]]},
            {'en':'How might recruiting only outside the café bias the sample?','zh':'只在咖啡馆外招募会如何导致样本偏差？','source_ids':[refs[2]]},
            {'en':'Why can the café table not establish that waiting time causes lower satisfaction?','zh':'为什么咖啡馆表格不能证明等候时间导致满意度降低？','source_ids':[refs[3]]}]}


def seed_demo(store,user_id,cfg):
    for existing in store.list(user_id,'course'):
        if is_market_research_example(store,user_id,existing):return existing
    course=store.put(user_id,'course',{'id':uid(),'title':'Market Research Foundations · 市场研究基础','code':'MRKT 201','description':'校园咖啡馆项目：从问卷设计到谨慎表达研究发现。自建演示资料。','example_id':'market-research','assignment_requirements':'Campus Cafe Insights: the student designs the survey, Maya analyses data, and Leo prepares the presentation. Deliver five slides, survey questions, a summary table and limitations. Shared deadline: 2026-10-16. The illustrative observational convenience sample contains 60 respondents; do not claim causation.'})
    lesson=store.put(user_id,'lesson',{'id':uid(),'course_id':course['id'],'title':'Lesson 01 · Survey design & evidence'})
    path=Path(__file__).resolve().parents[2]/'examples'/'market-research.pdf'
    if not path.exists():
        raise RuntimeError('缺少自建演示 PDF：examples/market-research.pdf')
    doc=store.put(user_id,'document',{'id':uid(),'course_id':course['id'],'lesson_id':lesson['id'],'title':'Market Research: Campus Café Survey.pdf','status':'processing','error':None,'page_count':0,'is_demo':True,'example_id':'market-research','ai_status':'demo','warnings':[]})
    store.file_write(user_id,doc['id'],path.read_bytes())
    if cfg.ai_mode=='real':
        doc.update(status='queued',ai_status='pending');store.put(user_id,'document',doc);store.enqueue(user_id,doc['id'])
        return course
    from .documents import parse_pdf
    pages,warnings=parse_pdf(path.read_bytes(),doc['id'],course['id'],cfg)
    for p in pages:store.put(user_id,'page',p)
    content=example_content(doc['id'],pages);content['course_id']=course['id'];store.put(user_id,'content',content)
    doc.update(status='ready',page_count=len(pages),warnings=warnings);store.put(user_id,'document',doc)
    if not store.list(user_id,'profile'):
        store.put(user_id,'profile',{'id':user_id,'name':'演示学习者','native_language':'zh','target_language':'en','region':'US','level':'B1'})
    for scene in ['progress','classroom','clarification']:
        for p in demo_phrases(course['id'],pages,scene,'B1','US','neutral','familiar','',''):
            store.put(user_id,'phrase',p)
    return course


def demo_phrases(course_id,pages,scene,level,region,formality,relationship,topic,project_context):
    page_no={'classroom':3,'kickoff':4,'progress':2,'discussion':3,'clarification':2,'closing':4}[scene]
    refs=[p['id'] for p in pages if p['page']==page_no]
    document_ids=list({p['document_id'] for p in pages})
    result=[]
    per_item_pages={'classroom':[3,2],'kickoff':[4,4],'progress':[1,2],'discussion':[1,3],'clarification':[None,2],'closing':[4,None]}
    for index,(en,zh,simple,natural,slots) in enumerate(SCENE_EXPRESSIONS[scene]):
        item_page=per_item_pages[scene][index]
        refs=[p['id'] for p in pages if p['page']==item_page]
        # A small reviewed register/region configuration; no universal national greeting claim.
        if region=='US':natural=natural.replace('generalising','generalizing')
        if formality=='formal' and scene=='progress':natural='For this progress update, '+natural[0].lower()+natural[1:]
        if scene=='progress' and project_context:
            zh+=' 此处为示例模板；请把项目进度替换为你的实际事实。'
        if relationship=='professor':
            formality='formal'
        selected=choose(simple,natural,region,level,formality,relationship,scene)
        result.append({'id':uid(),'course_id':course_id,'scene':scene,'en':selected,'zh':zh,'simple':simple,'natural':natural,'formality':formality,'slots':slots,'source_ids':refs,'document_ids':document_ids,'favorite':False,'region':region,'level':level,'generated_mode':'demo'})
    return result


# The following authored rules apply only to the explicit bundled example.
def causation_error(text):
    # A negation in an earlier clause does not excuse a later causal assertion.
    for clause in re.split(r'[.!?;]|\bbut\b|\bhowever\b',text.lower()):
        if any(x in clause for x in ['does not',"doesn't",'cannot',"can't",'not prove','not establish','no causal']):continue
        if re.search(r'(correlation|table|survey|data).{0,70}(proves?|establishes?|shows?).{0,50}(caus|causal)',clause) or re.search(r'(waiting|wait time).{0,30}(causes?|caused).{0,40}(satisfaction|dissatisf)',clause):return True
    return False

def retry_success(text):
    lowered=text.lower()
    return bool(re.search(r'(not|cannot|can\'t|doesn\'t|no).{0,35}(prove|establish|caus)',lowered) and any(x in lowered for x in ['correlation','association','observational','survey','table','random','confound']))

def example_meeting_reply(meeting,text,role,pages):
    lower=text.lower(); refs=[]
    pending=next((t['en'].lower() for t in reversed(meeting['turns']) if t.get('role_id')),'')
    def sources(page):return [p['id'] for p in pages if p['page']==page]
    if 'pilot' in lower:
        if any(w in lower for w in ['unclear','confus','misunderst','ambiguous']):
            en='You mentioned a wording problem in the pilot. How would you revise that item, and how could you check whether the revision is clearer?'
            zh='你指出了试测中的措辞问题。请说明如何改写，并验证修改后是否更清楚。'
        elif 'interpret' in pending or 'revise' in pending:
            en='Thanks for explaining the pilot. What change or next step will you take from that feedback, and what support do you need?'
            zh='根据你刚才描述的试测反馈，下一步准备做什么，需要什么支持？'
        else:
            en='You mentioned a pilot. How will you check that participants interpret the questions as intended, and what feedback would make you revise an item?'
            zh='你提出了试测。如何确认参与者理解题意？哪些反馈会促使你修改题目？'
        refs=sources(1)
    elif any(w in lower for w in ['neutral','leading','balanced wording']) or 'preferred answer' in pending:
        en='You have considered the wording. How would you pilot the question and use participant feedback before the main survey?'
        zh='你已经讨论了措辞。接下来如何试测，并根据参与者反馈调整正式问卷？';refs=sources(1)
    elif re.search(r'(?:survey )?question (?:is|asks)|we (?:ask|asked)|how satisfied',lower):
        en='Thanks for sharing the question. Which words could suggest a preferred answer, and how will you keep the wording and response options neutral?'
        zh='感谢你分享具体问题。哪些词可能暗示偏好的答案？如何让措辞和选项保持中立？';refs=sources(1)
    elif 'which students might be missed' in pending or 'who might be missing' in pending:
        en='Let’s follow up on that missing group. What is one recruitment channel you could use to reach those students, and how would you check whether it helps?'
        zh='沿着你刚才讨论的遗漏群体，提出一个招募渠道，并说明如何检查它是否有效。';refs=sources(2)
    elif 'recruitment channel' in pending:
        en='You have discussed a recruitment approach. Which groups could still be hard to reach, and how would you state that remaining limitation in the report?'
        zh='你已经讨论了招募办法。哪些群体可能仍难覆盖？报告中如何说明这一局限？';refs=sources(2)
    elif any(w in lower for w in ['sampling','sample','bias','recruit']):
        en='You mentioned recruitment. Which students might be missed by your current approach, and how could you reduce that selection bias?'
        zh='你提到了招募。当前方法可能遗漏哪些学生，你会如何减少选择偏差？';refs=sources(2)
    elif 'question' in lower or 'survey' in lower:
        if 'one question' in pending:
            en='Let’s move from the draft to its wording. How will you check that the question is clear and does not suggest an answer?'
            zh='从问卷草稿进一步讨论措辞：如何检查题意是否清晰，并避免暗示答案？'
        else:
            en='You mentioned the survey. Could you share one question you have drafted and explain how you will check that its wording is neutral?'
            zh='你提到了问卷。请分享一道草稿问题，并解释如何检查措辞是否中立。'
        refs=sources(1)
    elif any(w in lower for w in ['data','correlation','association','satisfaction','causation']):
        if 'observed association' in pending or 'what can it not prove' in pending:
            en='You have explained a limit of the evidence. What other explanation might account for the pattern, and how would you make that uncertainty clear?'
            zh='你已经说明了证据局限。还有什么可能的解释？如何表达这种不确定性？'
        elif 'other explanation' in pending:
            en='Thanks for discussing that uncertainty. How would you turn it into one cautious sentence for the presentation?'
            zh='请将你刚才讨论的不确定性整理成一句适合展示的谨慎结论。'
        else:
            en='You mentioned the evidence. How will you explain the observed association while making the sampling and causality limits clear?'
            zh='你提到了证据。你会如何表达观察到的联系，并说明抽样及因果推断的局限？'
        refs=sources(3)
    elif re.search(r'\bi will\b',lower):
        en='You have proposed a next step. What support or constraint should we account for so you can carry it out?'
        zh='你已经提出下一步。执行时需要什么支持，或需要考虑哪些限制？'
    else:
        topic=' '.join(text.strip().split()[:16])
        en=f'You said, “{topic}”. What is one concrete next step, and what support would help you complete it?'
        zh='请针对你刚才的内容，说明一个具体的下一步和需要的支持。'
    if meeting['stage']=='discussion':
        en='Thanks. '+en+' We can discuss one practical suggestion before deciding our next steps.'
        zh+=' 我们先讨论一个可行建议，再确认下一步。'
    if meeting['stage']=='closing':
        decisions=meeting['decisions']
        if re.search(r'\bi will\b',lower) and decisions:
            en='Thanks. We recorded your next step exactly as stated: '+decisions[-1]+'. Is that summary accurate, or should we amend anything before ending?'
            zh='已按你的原话记录下一步。请确认总结准确，或说明结束前需要修改的内容。'
        else:
            en='Before we finish, please confirm the owner and timing for your next step.'
            if decisions:en+=' We have recorded: '+'; '.join(decisions[-3:])
            zh='结束前请确认下一步的负责人和时间；仅总结你们已经明确说出的决定。'
    return en,zh,refs




def is_market_research_example(store,user_id,course):
    """Recognise explicit seed metadata, including the original is_demo fixture marker."""
    if course.get('example_id')=='market-research':return True
    if course.get('example_id'):return False
    return any(d.get('example_id')=='market-research' or (d.get('is_demo') is True and not d.get('example_id')) for d in store.list(user_id,'document',course_id=course['id']))


def example_rephrase(pending):
    pending=pending.lower()
    if any(w in pending for w in ['bias','recruit','sampling']):return 'Who might be missing from your sample? How could you include them?'
    if any(w in pending for w in ['survey','pilot','wording']):return 'What is one survey question? Is it neutral?'
    if any(w in pending for w in ['evidence','association','causality']):return 'What does the data show? What can it not prove?'
    if 'next step' in pending:return 'What will you do next, and when?'
    return 'What have you done? What will you do next?'


def example_correction(text,pages,hint_used=False):
    if not causation_error(text):return None
    refs=[p['id'] for p in pages if p['page']==3]
    if not refs:return None
    return {'id':uid(),'original':text,'suggestion':'The table shows an association, but the observational survey cannot establish causation.','explanation':'本课第3页是观察性便利样本数据，不能证明等候时间导致满意度降低。请立即重新回答。','source_ids':refs,'important':True,'hint_used':hint_used,'retry_success':None}
