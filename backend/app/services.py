"""Explicit user-triggered capability probes and honest, per-configuration status.

GET never calls external providers. Probe audio is generated transiently and is
never saved. Persisted results contain protocol classifications and config hashes,
not keys, raw provider errors, prompts, microphone recordings or transcripts.
"""
import hashlib
import importlib.util
import io
import json
import math
import struct
import time
import wave
import httpx
from fastapi import HTTPException
from .ai import obj,STRING,provider_error
from .speech import voices
from .storage import uid,now

SERVICES=('text','stt','tts','ocr')
SETUP={
    'text':['在模型入口选择本地千问或已购买的 API，填写服务地址和模型名。','API Key 只在服务端加密保存，保存后隐藏。','保存即可生效，再主动执行连接测试。'],
    'stt':['设置 OPENAI_API_KEY 与 OPENAI_STT_MODEL。','主动测试接口后，再在会议中检查真实录音及转写确认流程。'],
    'tts':['设置 ELEVENLABS_API_KEY 与 ELEVENLABS_MODEL_ID。','在 voices.json 配置实际 voice ID；试听后记录正确口音、verified=true 与 verified_at。','主动测试一个已验证声音，再检查会议播放与重播。'],
    'ocr':['安装 backend/requirements-docling.txt（初次运行可能下载解析模型）。','设置 DOCUMENT_PARSER=docling 并重启 API 与 Worker。','主动测试一个自建扫描页；通用图表与公式视觉理解尚未实现。'],
}


def _installed():
    try:return importlib.util.find_spec('docling') is not None
    except (ImportError,ValueError):return False


def _credential_hash(value):return hashlib.sha256(value.encode()).hexdigest()


def fingerprint(cfg,service):
    if service=='text':fields=[cfg.ai_provider,cfg.ollama_base_url if cfg.ai_provider=='ollama' else cfg.openai_base_url,cfg.ollama_model if cfg.ai_provider=='ollama' else cfg.openai_model,_credential_hash(cfg.openai_api_key),cfg.ai_mode,cfg.ai_supports_vision,cfg.ai_json_mode]
    elif service=='stt':fields=[cfg.openai_base_url,cfg.openai_stt_model,_credential_hash(cfg.openai_api_key)]
    elif service=='tts':fields=[cfg.elevenlabs_model_id,_credential_hash(cfg.elevenlabs_api_key),voices(cfg)]
    else:fields=[cfg.document_parser,_installed()]
    return hashlib.sha256(json.dumps(fields,sort_keys=True).encode()).hexdigest()


def configuration(cfg,service):
    if service=='text':return cfg.ai_configured
    if service=='stt':return bool(cfg.openai_api_key and cfg.openai_stt_model)
    if service=='tts':return any(v['available'] for v in voices(cfg))
    return cfg.document_parser=='docling' and _installed()


def status(cfg,store,user_id,service):
    configured=configuration(cfg,service);fp=fingerprint(cfg,service)
    tests=[x for x in store.list(user_id,'log') if x.get('operation')=='service_test' and x.get('service')==service and x.get('config_fingerprint')==fp]
    last=tests[-1].get('result') if tests else None
    state='missing_configuration' if not configured else 'not_tested' if not last else 'verified' if last['success'] else 'failed'
    message='服务配置尚不完整。' if not configured else '已读取配置，尚未通过主动连接测试。'
    if last and configured:message=last['message']
    result={'configured':configured,'implemented':True,'state':state,'last_test':last,'setup_steps':SETUP[service],'message':message}
    if service=='text':result['message']+=' 当前学习 AI 模式：'+('真实模型。' if cfg.ai_mode=='real' else '演示固定回复；连接测试仍是明确触发的真实请求。')
    if service=='ocr':
        result['details']={'parser':cfg.document_parser,'docling_installed':_installed(),'vision_implemented':False,'vision_state':'not_implemented'}
        result['message']+=' OCR 仅指扫描文字识别；通用图表／公式视觉理解尚未实现。'
        if not _installed():result['message']+=' Docling 适配器已实现，但依赖尚未安装。'
    return result


def all_statuses(cfg,store,user_id):return {service:status(cfg,store,user_id,service) for service in SERVICES}


def _test_wav():
    # A quiet synthetic tone tests accepted audio/response format, not speech quality.
    output=io.BytesIO()
    with wave.open(output,'wb') as stream:
        stream.setnchannels(1);stream.setsampwidth(2);stream.setframerate(16000)
        stream.writeframes(b''.join(struct.pack('<h',int(1000*math.sin(2*math.pi*440*n/16000))) for n in range(8000)))
    return output.getvalue()


def _probe_stt(cfg):
    response=httpx.post(cfg.openai_base_url.rstrip('/')+'/audio/transcriptions',headers={'Authorization':f'Bearer {cfg.openai_api_key}'},data={'model':cfg.openai_stt_model,'language':'en','response_format':'json'},files={'file':('cicada-probe.wav',_test_wav(),'audio/wav')},timeout=cfg.openai_timeout_seconds)
    response.raise_for_status()
    if not isinstance(response.json().get('text'),str):raise HTTPException(502,'转写接口未返回有效的 text 结构。')
    return '已实际发送短测试音频并验证转写返回结构；尚未验证真实英语录音识别准确率、麦克风链路或完整会议语音流程。','测试音频接受与转写结构'


def _probe_tts(cfg):
    voice=next(v for v in voices(cfg) if v['available'])
    response=httpx.post(f'https://api.elevenlabs.io/v1/text-to-speech/{voice["id"]}',params={'output_format':'mp3_44100_128'},headers={'xi-api-key':cfg.elevenlabs_api_key,'Accept':'audio/mpeg'},json={'text':'This is a Cicada connection test.','model_id':cfg.elevenlabs_model_id,'voice_settings':{'speed':1.0}},timeout=cfg.openai_timeout_seconds)
    response.raise_for_status();raw=response.content
    if not raw or not (raw.startswith(b'ID3') or (len(raw)>1 and raw[0]==255 and raw[1]&224==224)):raise HTTPException(502,'合成接口未返回有效的 MP3 音频。')
    return f'已实际生成测试音频：{voice["name"]}。本次仅验证此声音的合成接口；口音以人工试听记录为准，未验证全部角色播放链路。','一个已验证角色声音的 MP3 合成'


def _probe_ocr():
    from PIL import Image,ImageDraw,ImageFont
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    from docling.document_converter import DocumentConverter,PdfFormatOption
    from docling.datamodel.base_models import DocumentStream,InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    image=Image.new('RGB',(1200,500),'white');draw=ImageDraw.Draw(image);font=ImageFont.load_default(size=32)
    draw.text((60,100),'Cicada document check',fill='black',font=font)
    draw.text((60,180),'Read this scanned page carefully before summarising it.',fill='black',font=font)
    raw=io.BytesIO();pdf=canvas.Canvas(raw,pagesize=(600,250));pdf.drawImage(ImageReader(image),0,0,width=600,height=250);pdf.showPage();pdf.save()
    options=PdfPipelineOptions();options.do_ocr=True
    converter=DocumentConverter(format_options={InputFormat.PDF:PdfFormatOption(pipeline_options=options)})
    result=converter.convert(DocumentStream(name='cicada-scanned-probe.pdf',stream=io.BytesIO(raw.getvalue())))
    text=result.document.export_to_markdown().lower()
    if not all(word in text for word in ['document','scanned','carefully']):raise HTTPException(502,'扫描页测试未可靠识别预期文字，不能标为已验证。')
    return '已实际解析自建图片扫描页并核对关键文字；仅验证该扫描页文字识别，不代表任意扫描、图表、公式或视觉模型能力。','自建图片扫描页的 OCR 关键文字核对'


def test_service(cfg,store,ai,user_id,service):
    if service not in SERVICES:raise HTTPException(404,'服务不存在。')
    started=time.perf_counter();scope='配置检查';success=False
    if not configuration(cfg,service):message='配置或依赖尚不完整，未发出外部服务请求。'
    else:
        try:
            if service=='text':
                result=ai.structured(user_id,None,'service_text_test',{'task':'Return exactly the string Cicada service test in message.'},obj({'message':STRING}),[])
                if result['message']!='Cicada service test':raise HTTPException(502,'文本接口未按严格结构生成预期测试内容。')
                name={'responses':'Responses API','chat_completions':'兼容 Chat Completions API','ollama':'本地 Ollama / 千问'}[cfg.ai_provider]
                message=f'已实际调用 {name} 并验证结构化输出；不代表任意课程答案都正确。';scope=name+' 结构化生成'
            elif service=='stt':message,scope=_probe_stt(cfg)
            elif service=='tts':message,scope=_probe_tts(cfg)
            else:message,scope=_probe_ocr()
            success=True
        except httpx.HTTPError as error:message=provider_error({'stt':'语音转写','tts':'语音合成','ocr':'OCR','text':'文本 AI'}[service],error).detail
        except HTTPException as error:message=error.detail
        except Exception:message='能力测试未完成，请检查模型、依赖和服务配置。详细供应商错误与密钥不会保存。'
    result={'at':now(),'success':success,'scope':scope,'message':message}
    store.put(user_id,'log',{'id':uid(),'operation':'service_test','service':service,'config_fingerprint':fingerprint(cfg,service),'result':result,'latency_ms':round((time.perf_counter()-started)*1000),'status':'success' if success else 'failed'})
    return status(cfg,store,user_id,service)
