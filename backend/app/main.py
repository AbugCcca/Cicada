from collections import defaultdict
from datetime import datetime,timezone
import hashlib
import io
import json
import re
import threading
from fastapi import FastAPI,Depends,HTTPException,UploadFile,File,Form,Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response,JSONResponse
from fastapi.exceptions import RequestValidationError
from .config import settings,Settings
from .storage import create_store,uid,now
from .models import CourseCreate,CoursePatch,LessonCreate,Ask,PhraseGenerate,PhrasePatch,MeetingCreate,TurnCreate,RetryIssue,TranscriptPatch,Synthesize,ProfilePatch,ModelConnection,WhiteboardSave
from .ai import AI,ANSWER_SCHEMA,PHRASE_SCHEMA,validate_citations
from .demo import seed_demo,demo_phrases
from .documents import retrieve
from .meetings import initial_meeting,advance,create_feedback,retry_issue
from .speech import voices,transcribe,synthesize
from .audio_cache import invalidate_user
from .expression_profiles import PROFILES
from .services import all_statuses,test_service,status as service_status
from . import model_connections,whiteboards


def create_app(cfg=None,store=None):
    cfg=cfg or settings();store=store or create_store(cfg);ai=AI(cfg,store)
    app=FastAPI(title='Cicada 蝉语',version='0.1.0')
    app.add_middleware(CORSMiddleware,allow_origins=cfg.cors_origins.split(','),allow_methods=['*'],allow_headers=['Authorization','Content-Type'])
    app.state.store=store;app.state.cfg=cfg;app.state.ai=ai
    locks=defaultdict(threading.RLock)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request,exc):
        first=exc.errors()[0] if exc.errors() else {}
        field='.'.join(str(x) for x in first.get('loc',[])[1:])
        return JSONResponse(status_code=422,content={'detail':f'输入格式或长度不符合要求：{field}。'})

    def auth(authorization:str|None=Header(default=None)):
        if not authorization or not authorization.startswith('Bearer '):raise HTTPException(401,'请先登录或进入演示模式。')
        return store.authenticate(authorization[7:])

    def course_view(user_id,course):
        docs=store.list(user_id,'document',course_id=course['id'])
        return {**course,'assignment_requirements':course.get('assignment_requirements',''),'lessons':store.list(user_id,'lesson',course_id=course['id']),'document_count':len(docs),'knowledge_count':sum(len(c.get('cards',[])) for c in store.list(user_id,'content',course_id=course['id']))}

    def profile_view(user_id):
        try:p=store.get(user_id,'profile',user_id)
        except HTTPException:p=store.put(user_id,'profile',{'id':user_id,'name':'学习者','native_language':'zh','target_language':'en','region':'US','level':'B1'})
        return {'companion_id':None,'reduce_motion':False,**p,'stats':{'courses':len(store.list(user_id,'course')),'phrases':len(store.list(user_id,'phrase')),'meetings':len(store.list(user_id,'meeting'))},'logs':store.list(user_id,'log')[-50:]}

    @app.get('/api/health')
    def health(authorization:str|None=Header(default=None)):
        base_cfg=app.state.cfg
        user_id=None
        if authorization and authorization.startswith('Bearer '):
            try:user_id=store.authenticate(authorization[7:])
            except HTTPException:pass
        config_error=None
        try:cfg=ai.config_for(user_id) if user_id else base_cfg
        except HTTPException as error:
            config_error=error.detail
            cfg=base_cfg.model_copy(update={'openai_api_key':'','openai_model':'','ollama_model':''})
        available=voices(base_cfg)
        return {'mode':cfg.mode,'ai_mode':cfg.ai_mode,'storage_backend':cfg.storage_backend,'auth_mode':'supabase' if cfg.storage_backend=='supabase' else 'local','ai_configured':cfg.ai_configured,'model_config_error':config_error,'ai_provider':cfg.ai_provider,'ai_supports_vision':cfg.ai_supports_vision,'ai_model':cfg.ollama_model if cfg.ai_provider=='ollama' else cfg.openai_model,'stt_configured':bool(base_cfg.openai_api_key and base_cfg.openai_stt_model),'tts_configured':any(v['available'] for v in available),'voices':available,'parser':cfg.document_parser,'limits':{'upload_mb':cfg.max_upload_mb,'document_pages':cfg.max_document_pages,'audio_mb':cfg.max_audio_mb,'record_seconds':cfg.max_record_seconds},'embedding_configured':bool(cfg.openai_api_key and cfg.openai_embedding_model)}

    @app.post('/api/auth/local')
    @app.post('/api/auth/demo')
    def local_auth():
        if cfg.storage_backend=='supabase':raise HTTPException(403,'当前使用 Supabase 认证，请通过 Supabase 登录。')
        token,user_id=store.create_session()
        store.put(user_id,'profile',{'id':user_id,'name':'学习者','native_language':'zh','target_language':'en','region':'US','level':'B1'})
        return {'token':token,'user':{'id':user_id,'name':'学习者'},'mode':cfg.mode,'auth_mode':'local'}

    @app.post('/api/examples/market-research')
    def import_example(user_id=Depends(auth)):
        cfg=ai.config_for(user_id)
        with locks['example:'+user_id]:
            existing=next((c for c in store.list(user_id,'course') if c.get('example_id')=='market-research'),None)
            if existing:return course_view(user_id,existing)
            course=seed_demo(store,user_id,cfg)
            course['example_id']='market-research';store.put(user_id,'course',course)
            return course_view(user_id,course)

    @app.get('/api/services')
    def services(user_id=Depends(auth)):
        result={service:service_status(cfg,store,user_id,service) for service in ('stt','tts','ocr')}
        try:result['text']=service_status(ai.config_for(user_id),store,user_id,'text')
        except HTTPException as error:result['text']={'configured':False,'implemented':True,'state':'failed','last_test':None,'message':error.detail,'setup_steps':['重新填写模型密钥，或移除个人连接后重新配置。']}
        return result

    @app.post('/api/services/{service}/test')
    def service_test(service:str,user_id=Depends(auth)):
        with locks['service:'+user_id+':'+service]:return test_service(ai.config_for(user_id) if service=='text' else cfg,store,ai,user_id,service)

    @app.get('/api/courses')
    def courses(user_id=Depends(auth)):return [course_view(user_id,x) for x in store.list(user_id,'course')]

    @app.post('/api/courses')
    def course_create(req:CourseCreate,user_id=Depends(auth)):return course_view(user_id,store.put(user_id,'course',{'id':uid(),**req.model_dump()}))

    @app.get('/api/courses/{course_id}')
    def course_get(course_id:str,user_id=Depends(auth)):return course_view(user_id,store.get(user_id,'course',course_id))

    @app.patch('/api/courses/{course_id}')
    def course_patch(course_id:str,req:CoursePatch,user_id=Depends(auth)):
        course=store.get(user_id,'course',course_id);course.update(req.model_dump());return course_view(user_id,store.put(user_id,'course',course))

    @app.post('/api/courses/{course_id}/lessons')
    def lesson_create(course_id:str,req:LessonCreate,user_id=Depends(auth)):
        store.get(user_id,'course',course_id)
        return store.put(user_id,'lesson',{'id':uid(),'course_id':course_id,**req.model_dump()})

    @app.get('/api/courses/{course_id}/documents')
    def documents(course_id:str,user_id=Depends(auth)):
        store.get(user_id,'course',course_id);return store.list(user_id,'document',course_id=course_id)

    @app.post('/api/courses/{course_id}/documents')
    async def upload(course_id:str,file:UploadFile=File(...),lesson_id:str|None=Form(default=None),user_id=Depends(auth)):
        store.get(user_id,'course',course_id)
        if lesson_id:
            lesson=store.get(user_id,'lesson',lesson_id)
            if lesson['course_id']!=course_id:raise HTTPException(404,'课次不属于当前课程。')
        raw=await file.read(cfg.max_upload_mb*1024*1024+1)
        if len(raw)>cfg.max_upload_mb*1024*1024:raise HTTPException(413,f'文件超过 {cfg.max_upload_mb} MB。')
        if not raw.startswith(b'%PDF-'):raise HTTPException(422,'第一版仅支持有效的 PDF 文件。请先将课件转换为 PDF。')
        title=(file.filename or 'Uploaded.pdf').replace('/','_').replace('\\','_')[:200]
        doc={'id':uid(),'course_id':course_id,'lesson_id':lesson_id,'title':title,'status':'queued','error':None,'page_count':0,'is_demo':False,'ai_status':'pending','warnings':[]}
        doc=store.put(user_id,'document',doc)
        try:store.file_write(user_id,doc['id'],raw);store.enqueue(user_id,doc['id'])
        except HTTPException as e:
            doc.update(status='failed',error=e.detail);store.put(user_id,'document',doc);raise
        return doc

    @app.get('/api/documents/{document_id}')
    def document_get(document_id:str,user_id=Depends(auth)):
        doc=store.get(user_id,'document',document_id)
        contents=store.list(user_id,'content',document_id=document_id)
        # A successful regeneration supersedes an older authored example result.
        preferred=[item for item in contents if item.get('generated_mode')==doc.get('generated_mode')]
        content=(preferred or contents)[-1] if contents else {}
        pages=store.list(user_id,'page',document_id=document_id)
        # Validate persisted references too, so deleted/corrupted references never render as valid.
        if content:validate_citations(content,{p['id'] for p in pages})
        return {'document':doc,'pages':pages,'generated_mode':content.get('generated_mode'),'cards':content.get('cards',[]),'overview':content.get('overview',{'en':'','zh':''}),'terms':content.get('terms',[]),'questions':content.get('questions',[])}

    @app.get('/api/documents/{document_id}/file')
    def document_file(document_id:str,user_id=Depends(auth)):
        raw=store.file_read(user_id,document_id)
        return Response(raw,media_type='application/pdf',headers={'Content-Disposition':'inline; filename="course.pdf"','Cache-Control':'private, no-store'})

    @app.get('/api/documents/{document_id}/pages/{page}/image')
    def page_image(document_id:str,page:int,user_id=Depends(auth)):
        raw=store.file_read(user_id,document_id)
        try:
            import pymupdf
            pdf=pymupdf.open(stream=raw,filetype='pdf')
            if page<1 or page>len(pdf):raise HTTPException(404,'页码不存在。')
            image=pdf[page-1].get_pixmap(matrix=pymupdf.Matrix(1.3,1.3)).tobytes('png');pdf.close()
            return Response(image,media_type='image/png',headers={'Cache-Control':'private, no-store'})
        except ImportError:raise HTTPException(503,'页面图像渲染依赖 PyMuPDF 未安装。')
        except HTTPException:raise
        except Exception:raise HTTPException(422,'此 PDF 无法渲染，请下载原文件查看。')

    @app.post('/api/documents/{document_id}/retry')
    def document_retry(document_id:str,user_id=Depends(auth)):
        with locks[document_id]:
            doc=store.get(user_id,'document',document_id)
            if doc.get('is_demo') and cfg.ai_mode=='demo':return doc
            if doc['status'] in ['queued','processing']:raise HTTPException(409,'任务正在处理，请等待。')
            doc.update(status='queued',error=None,ai_status='pending');store.put(user_id,'document',doc);store.enqueue(user_id,document_id)
            return doc

    @app.delete('/api/documents/{document_id}')
    def document_delete(document_id:str,user_id=Depends(auth)):
        with locks[document_id]:
            deleting=store.get(user_id,'document',document_id)
            if deleting['status'] in ['queued','processing']:raise HTTPException(409,'文档任务正在处理，请等待任务完成后删除。')
            invalidate_user(cfg,store,user_id)
            source_ids={p['id'] for p in store.list(user_id,'page',document_id=document_id)}
            def clean(value):
                if isinstance(value,dict):
                    for k,v in value.items():
                        if k=='source_ids':value[k]=[s for s in v if s not in source_ids]
                        else:clean(v)
                elif isinstance(value,list):
                    for v in value:clean(v)
            for kind in ['meeting','report','phrase']:
                for item in store.list(user_id,kind):
                    clean(item);store.put(user_id,kind,item)
            store.delete_related(user_id,document_id);store.chunks_delete(user_id,document_id);store.file_delete(user_id,document_id);store.delete(user_id,'document',document_id)
            return {'deleted':True}

    @app.get('/api/courses/{course_id}/sources')
    def sources(course_id:str,user_id=Depends(auth)):
        store.get(user_id,'course',course_id);return store.list(user_id,'page',course_id=course_id)

    @app.post('/api/courses/{course_id}/ask')
    def ask(course_id:str,req:Ask,user_id=Depends(auth)):
        cfg=ai.config_for(user_id)
        store.get(user_id,'course',course_id)
        if cfg.ai_mode=='real' and not cfg.ai_configured:raise HTTPException(503,'文本 AI 需要配置 OPENAI_API_KEY 和 OPENAI_MODEL。当前可保存资料并使用本地解析。')
        query=req.question
        found=retrieve(store,cfg,ai,user_id,course_id,query)
        if not found:return {'en':'There is not enough relevant evidence in the accessible course documents to answer this question.','zh':'当前有权限访问的课程资料中没有足够相关依据。','source_ids':[],'ai_supplement':False}
        if cfg.ai_mode=='real':
            answer=ai.structured(user_id,course_id,'course_answer',{'question':req.question,'sources':found,'task':'Answer from retrieved evidence, citing provided source IDs. For source-supported factual content, source_ids must be nonempty. If insufficient evidence, say so explicitly.'},ANSWER_SCHEMA,[p['id'] for p in found])
            if not answer['source_ids'] and not answer['ai_supplement'] and 'not enough' not in answer['en'].lower() and 'insufficient' not in answer['en'].lower():raise HTTPException(502,'AI 未给出专业结论的有效来源，请重试。')
            return {**answer,'generated_mode':'real'}
        demo_documents={d['id'] for d in store.list(user_id,'document',course_id=course_id) if d['is_demo']}
        content=store.list(user_id,'content',course_id=course_id)
        cards=[c for o in content if o['document_id'] in demo_documents for c in o['cards']]
        refs={p['id'] for p in found if p['document_id'] in demo_documents}
        order={p['id']:i for i,p in enumerate(found)}
        matching=[c for c in cards if refs.intersection(c['source_ids'])]
        matching.sort(key=lambda c:min(order.get(s,999) for s in c['source_ids']))
        if not matching:raise HTTPException(503,'本文件已本地解析，专业回答需要配置 AI 模型。演示答案不会用于上传文件。')
        card=matching[0]
        return {'en':card['en'],'zh':card['zh'],'source_ids':card['source_ids'],'ai_supplement':False,'generated_mode':'demo'}

    @app.get('/api/courses/{course_id}/phrases')
    def phrases(course_id:str,user_id=Depends(auth)):
        store.get(user_id,'course',course_id);return store.list(user_id,'phrase',course_id=course_id)

    @app.post('/api/courses/{course_id}/phrases/generate')
    def phrase_generate(course_id:str,req:PhraseGenerate,user_id=Depends(auth)):
        cfg=ai.config_for(user_id)
        store.get(user_id,'course',course_id)
        pages=store.list(user_id,'page',course_id=course_id)
        evidence=[(p['id'],hashlib.sha256(p['text'].encode()).hexdigest()) for p in pages]
        key=hashlib.sha256(json.dumps({'request':req.model_dump(),'evidence':evidence,'ai_mode':cfg.ai_mode,'provider':cfg.ai_provider+':'+cfg.openai_base_url,'model':cfg.ollama_model if cfg.ai_provider=='ollama' else cfg.openai_model,'json_mode':cfg.ai_json_mode},sort_keys=True).encode()).hexdigest()
        cached=[p for p in store.list(user_id,'phrase',course_id=course_id) if p.get('generation_key')==key]
        if cached:return cached
        pages=store.list(user_id,'page',course_id=course_id)
        if cfg.ai_mode=='real':
            selected=retrieve(store,cfg,ai,user_id,course_id,req.topic+' '+req.scene+' '+req.project_context) or pages[:6]
            result=ai.structured(user_id,course_id,'phrases_generate',{'task':'Generate 3 bilingual expressions for the specified scene/level/register/context. Include simple and natural forms, replaceable slots. Source links only where course knowledge applies. Regional differences are modest reviewed wording choices, not claims that everyone in a region greets alike.','input':req.model_dump(),'reviewed_expression_profile':PROFILES[req.region],'sources':selected},PHRASE_SCHEMA,[p['id'] for p in selected])
            items=[{'id':uid(),'course_id':course_id,**req.model_dump(),**p,'favorite':False,'document_ids':list({s['document_id'] for s in selected})} for p in result['phrases']]
        else:
            demo_ids={d['id'] for d in store.list(user_id,'document',course_id=course_id) if d['is_demo']}
            demo_pages=[p for p in pages if p['document_id'] in demo_ids]
            if not demo_pages:raise HTTPException(503,'此课程没有演示资料，语料生成需要配置 AI。不会套用其他课程样例。')
            items=demo_phrases(course_id,demo_pages,req.scene,req.level,req.region,req.formality,req.relationship,req.topic,req.project_context)
        return [store.put(user_id,'phrase',{**p,'generation_key':key,'generation_mode':cfg.ai_mode}) for p in items]

    @app.patch('/api/phrases/{phrase_id}')
    def phrase_update(phrase_id:str,req:PhrasePatch,user_id=Depends(auth)):
        item=store.get(user_id,'phrase',phrase_id);item.update(req.model_dump(exclude_none=True));return store.put(user_id,'phrase',item)

    @app.post('/api/meetings')
    def meeting_create(req:MeetingCreate,user_id=Depends(auth)):
        cfg=ai.config_for(user_id)
        store.get(user_id,'course',req.course_id)
        if cfg.ai_mode=='real' and not cfg.ai_configured:raise HTTPException(503,'真实模式文字会议需要配置 AI 模型。')
        data=req.model_dump()
        course=store.get(user_id,'course',data['course_id'])
        if data['assignment_requirements'] is None:data['assignment_requirements']=course.get('assignment_requirements','')
        known_voices={v['id']:v for v in voices(cfg)}
        for role in data['roles']:
            if role['voice_id']:
                voice=known_voices.get(role['voice_id'])
                if not voice or not voice['available']:raise HTTPException(422,'所选角色声音未配置并试听验证。')
                if role['accent']!=voice['accent']:raise HTTPException(422,'角色口音必须与已验证声音绑定。')
            else:role['accent']='unavailable'
        return initial_meeting(data,store,user_id,cfg,ai)

    @app.get('/api/meetings')
    def meetings(user_id=Depends(auth)):return store.list(user_id,'meeting')

    @app.get('/api/meetings/{meeting_id}')
    def meeting_get(meeting_id:str,user_id=Depends(auth)):return store.get(user_id,'meeting',meeting_id)

    @app.post('/api/meetings/{meeting_id}/turns')
    def meeting_turn(meeting_id:str,req:TurnCreate,user_id=Depends(auth)):
        cfg=ai.config_for(user_id)
        with locks[meeting_id]:
            meeting=store.get(user_id,'meeting',meeting_id)
            board=whiteboards.for_turn(store,cfg,user_id,meeting,req)
            return advance(store,cfg,ai,user_id,meeting,req,board)

    @app.get('/api/meetings/{meeting_id}/whiteboard')
    def whiteboard_get(meeting_id:str,user_id=Depends(auth)):
        return whiteboards.load(store,user_id,store.get(user_id,'meeting',meeting_id))

    @app.put('/api/meetings/{meeting_id}/whiteboard')
    def whiteboard_save(meeting_id:str,req:WhiteboardSave,user_id=Depends(auth)):
        with locks[meeting_id]:
            meeting=store.get(user_id,'meeting',meeting_id)
            if meeting['status']=='ended':raise HTTPException(409,'已结束的会议白板只可查看。')
            return whiteboards.save(store,user_id,meeting,req)

    @app.post('/api/local-models/check')
    def local_models_check(user_id=Depends(auth)):
        import httpx
        try:
            response=httpx.get(cfg.ollama_base_url.rstrip('/')+'/api/tags',timeout=3)
            response.raise_for_status()
            return {'available':True,'models':[{'name':m['name'],'size':m.get('size',0)} for m in response.json().get('models',[])], 'default_model':'qwen3:4b'}
        except (httpx.HTTPError,ValueError,KeyError):
            return {'available':False,'models':[],'default_model':'qwen3:4b','message':'本地 Ollama 未连接。请先运行「启动本地千问.command」，再重试。'}

    @app.post('/api/meetings/{meeting_id}/pause')
    def meeting_pause(meeting_id:str,user_id=Depends(auth)):
        with locks[meeting_id]:
            m=store.get(user_id,'meeting',meeting_id)
            if m['status']=='ended':raise HTTPException(409,'会议已经结束。')
            if m['status']=='active':m.update(status='paused',pause_started_at=now());store.put(user_id,'meeting',m)
            return m

    @app.post('/api/meetings/{meeting_id}/resume')
    def meeting_resume(meeting_id:str,user_id=Depends(auth)):
        with locks[meeting_id]:
            m=store.get(user_id,'meeting',meeting_id)
            if m['status']=='ended':raise HTTPException(409,'会议已经结束。')
            if m['status']=='paused':
                m['paused_seconds']+=(datetime.now(timezone.utc)-datetime.fromisoformat(m['pause_started_at'])).total_seconds();m.update(status='active',pause_started_at=None);store.put(user_id,'meeting',m)
            return m

    @app.post('/api/meetings/{meeting_id}/end')
    def meeting_end(meeting_id:str,user_id=Depends(auth)):
        cfg=ai.config_for(user_id)
        with locks[meeting_id]:
            m=store.get(user_id,'meeting',meeting_id)
            report=create_feedback(store,cfg,ai,user_id,m)
            m.update(status='ended',feedback=report);return store.put(user_id,'meeting',m)

    @app.get('/api/reports')
    def reports(user_id=Depends(auth)):return store.list(user_id,'report')

    @app.get('/api/reports/{report_id}')
    def report_get(report_id:str,user_id=Depends(auth)):return store.get(user_id,'report',report_id)

    @app.get('/api/reports/{report_id}/markdown')
    def report_markdown(report_id:str,user_id=Depends(auth)):
        r=store.get(user_id,'report',report_id);lines=['# Cicada 蝉语 · 会议反馈','',f'任务：{r["task"]}',f'完成情况：{r["completion"]}','','## 表达清楚的部分',*[f'- {x}' for x in r['clear_points']],'','## 专业知识纠正']
        for issue in r['knowledge_issues']:lines.extend([f'- 原回答：{issue["original"]}',f'  建议：{issue["suggestion"]}',f'  解释：{issue["explanation"]}',f'  来源编号：{", ".join(issue["source_ids"])}',f'  重练结果：{issue.get("retry_success","未练习")}'])
        lines.extend(['','## 语言表达纠正'])
        for issue in r['language_issues']:lines.extend([f'- 原回答：{issue["original"]}',f'  建议：{issue["suggestion"]}',f'  解释：{issue["explanation"]}'])
        lines.extend(['','## 已确认下一步',*[f'- {x}' for x in r['next_steps']],'','单次练习结果不代表已经完全掌握。'])
        return Response('\n'.join(lines),media_type='text/markdown; charset=utf-8',headers={'Content-Disposition':'attachment; filename="cicada-feedback.md"'})

    @app.post('/api/reports/{report_id}/retry')
    def report_retry(report_id:str,req:RetryIssue,user_id=Depends(auth)):
        cfg=ai.config_for(user_id)
        with locks[report_id]:return retry_issue(store,cfg,ai,user_id,store.get(user_id,'report',report_id),req)

    @app.post('/api/speech/transcribe')
    async def speech_transcribe(audio:UploadFile=File(...),meeting_id:str=Form(...),user_id=Depends(auth)):
        meeting=store.get(user_id,'meeting',meeting_id)
        raw=await audio.read(cfg.max_audio_mb*1024*1024+1)
        if not raw or len(raw)>cfg.max_audio_mb*1024*1024:raise HTTPException(413,f'录音为空或超过 {cfg.max_audio_mb} MB。')
        supported={'audio/webm','audio/mp4','audio/mpeg','audio/wav','audio/x-wav','audio/ogg','video/webm','application/octet-stream'}
        if (audio.content_type or '').split(';')[0] not in supported:raise HTTPException(422,'录音格式不受支持。')
        return transcribe(cfg,store,ai,user_id,meeting,raw,audio.filename or 'recording.webm',audio.content_type or 'audio/webm')

    @app.patch('/api/transcripts/{transcript_id}')
    def transcript_confirm(transcript_id:str,req:TranscriptPatch,user_id=Depends(auth)):
        t=store.get(user_id,'transcript',transcript_id);t.update(text=req.text,confirmed=True,needs_confirmation=False);return store.put(user_id,'transcript',t)

    @app.post('/api/speech/synthesize')
    def speech_synthesize(req:Synthesize,user_id=Depends(auth)):
        return Response(synthesize(cfg,store,ai,user_id,req),media_type='audio/mpeg')


    @app.get('/api/model-connection')
    def model_connection(user_id=Depends(auth)):
        return model_connections.view(cfg,store,user_id)

    @app.put('/api/model-connection')
    def model_connection_save(req:ModelConnection,user_id=Depends(auth)):
        return model_connections.save(cfg,store,user_id,req)

    @app.delete('/api/model-connection')
    def model_connection_delete(user_id=Depends(auth)):
        if model_connections.saved_connection(store,user_id):store.delete(user_id,'model_connection',model_connections.connection_id(user_id))
        return model_connections.view(cfg,store,user_id)

    @app.get('/api/profile')
    def profile(user_id=Depends(auth)):return profile_view(user_id)

    @app.patch('/api/profile')
    def profile_update(req:ProfilePatch,user_id=Depends(auth)):
        p=profile_view(user_id);p.pop('stats');p.pop('logs');p.update(req.model_dump(exclude_none=True));store.put(user_id,'profile',p);return profile_view(user_id)

    return app

app=create_app()
