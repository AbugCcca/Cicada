"""Audio bytes are processed transiently; only editable confirmed text is persisted."""
import json
import time
from pathlib import Path
import httpx
from fastapi import HTTPException
from .storage import uid
from .ai import provider_error
from . import audio_cache

def voices(cfg):
    path=Path(cfg.voice_config_path)
    if not path.exists():return [{'id':'unconfigured-us','name':'US English · 未配置','accent':'US English','verified':False,'available':False},{'id':'unconfigured-uk','name':'UK English · 未配置','accent':'UK English','verified':False,'available':False}]
    try:
        rows=json.loads(path.read_text());result=[]
        if isinstance(rows,dict):rows=rows.get('voices',[])
        for v in rows:
            # Human listening validation is an explicit configuration prerequisite.
            verified=v.get('verified') is True and bool(v.get('verified_at'))
            result.append({'id':v['id'],'name':v['name'],'accent':v['accent'],'verified':verified,'available':verified and bool(cfg.elevenlabs_api_key and cfg.elevenlabs_model_id)})
        return result
    except (ValueError,KeyError,TypeError):return []


def transcribe(cfg,store,ai,user_id,meeting,raw,filename,content_type):
    if not cfg.openai_api_key or not cfg.openai_stt_model:raise HTTPException(503,'语音转写未配置。请使用文字会议，或配置 OPENAI_API_KEY 和 OPENAI_STT_MODEL。')
    started=time.perf_counter()
    try:
        r=httpx.post(cfg.openai_base_url.rstrip('/')+'/audio/transcriptions',headers={'Authorization':f'Bearer {cfg.openai_api_key}'},data={'model':cfg.openai_stt_model,'language':'en','response_format':'json'},files={'file':(filename,raw,content_type)},timeout=cfg.openai_timeout_seconds)
        r.raise_for_status();text=r.json()['text']
        if not isinstance(text,str) or not text.strip():raise ValueError('empty transcription')
        result=store.put(user_id,'transcript',{'id':uid(),'meeting_id':meeting['id'],'course_id':meeting['course_id'],'text':text,'confirmed':False,'needs_confirmation':True})
        ai.log(user_id,meeting['course_id'],'transcription',started)
        return {'id':result['id'],'text':text,'needs_confirmation':True}
    except httpx.HTTPError as error:
        ai.log(user_id,meeting['course_id'],'transcription',started,status='failed')
        raise provider_error('语音转写',error)
    except (KeyError,ValueError):
        ai.log(user_id,meeting['course_id'],'transcription',started,status='failed')
        raise HTTPException(502,'语音转写返回结构无效；录音未保存，请重试或输入文字。')


def synthesize(cfg,store,ai,user_id,request):
    voice=next((v for v in voices(cfg) if v['id']==request.voice_id),None)
    if not voice or not voice['available']:raise HTTPException(503,'该声音或口音未配置并试听验证，目前不可用。文字会议仍可使用。')
    if request.course_id:store.get(user_id,'course',request.course_id)
    started=time.perf_counter()
    cache_key=audio_cache.key(cfg,request)
    cached=audio_cache.load(cfg,store,user_id,cache_key)
    if cached is not None:
        ai.log(user_id,request.course_id,'speech_cache_hit',started)
        return cached
    try:
        r=httpx.post(f'https://api.elevenlabs.io/v1/text-to-speech/{request.voice_id}',headers={'xi-api-key':cfg.elevenlabs_api_key,'Accept':'audio/mpeg'},json={'text':request.text,'model_id':cfg.elevenlabs_model_id,'voice_settings':{'speed':request.speed}},timeout=cfg.openai_timeout_seconds)
        r.raise_for_status()
        if not r.content:raise ValueError('empty audio')
        audio_cache.save(cfg,store,user_id,cache_key,r.content)
        ai.log(user_id,request.course_id,'speech_synthesis',started)
        return r.content
    except httpx.HTTPError as error:
        ai.log(user_id,request.course_id,'speech_synthesis',started,status='failed')
        raise provider_error('角色语音',error)
    except ValueError:
        ai.log(user_id,request.course_id,'speech_synthesis',started,status='failed')
        raise HTTPException(502,'角色语音返回内容为空，请重试；文字会议仍可用。')
