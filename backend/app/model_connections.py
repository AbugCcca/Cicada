"""Per-user text providers. Keys are encrypted at rest and never returned to a browser."""
import fcntl
import ipaddress
import os
import uuid
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
from cryptography.fernet import Fernet,InvalidToken
from fastapi import HTTPException
from .storage import now


def normalise_url(value,provider):
    try:
        parsed=urlsplit(value.strip());host=parsed.hostname
        if not host or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError()
        local=host.lower() in ('localhost','127.0.0.1','::1')
        if parsed.scheme not in ('http','https') or (parsed.scheme=='http' and not local):raise ValueError()
        if provider=='ollama' and (not local or parsed.port not in (None,11434)):raise ValueError()
        if not local:
            try:
                address=ipaddress.ip_address(host)
            except ValueError:address=None
            if address and not address.is_global:raise ValueError()
        path=parsed.path.rstrip('/')
        tails=('/responses','/chat/completions','/api/chat','/api')
        for suffix in tails:
            if path.endswith(suffix):path=path[:-len(suffix)];break
        if provider=='ollama' and path:raise ValueError()
        return urlunsplit((parsed.scheme,parsed.netloc,path,'',''))
    except (ValueError,TypeError):
        raise HTTPException(422,'请填写 API 基础地址，不带密钥、用户名、查询参数或网页路径。云端使用 HTTPS；Ollama 使用本机 11434 端口。')


def allowed_host(cfg,address):
    if cfg.storage_backend=='supabase' and urlsplit(address).hostname not in {h.strip().lower() for h in cfg.model_api_allowed_hosts.split(',') if h.strip()}:
        raise HTTPException(403,'云端部署需管理员在 MODEL_API_ALLOWED_HOSTS 授权此供应商域名。')


def _cipher(cfg):
    if cfg.model_config_encryption_key:
        try:return Fernet(cfg.model_config_encryption_key.encode())
        except ValueError:raise HTTPException(503,'模型配置加密主密钥无效，请检查服务端配置。')
    # API and independent Worker share this private key on the same host.
    path=Path(cfg.database_path).parent/'service-config.key';path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_RDWR|os.O_CREAT,0o600)
    with os.fdopen(fd,'r+b') as file:
        fcntl.flock(file,fcntl.LOCK_EX);os.fchmod(file.fileno(),0o600)
        value=file.read()
        if not value:
            value=Fernet.generate_key();file.write(value);file.flush();os.fsync(file.fileno())
        try:return Fernet(value)
        except ValueError:raise HTTPException(503,'模型配置加密文件损坏，请恢复备份；没有使用默认或演示密钥。')


def connection_id(user_id):return str(uuid.uuid5(uuid.NAMESPACE_URL,'cicada/model-connection/'+user_id))


def saved_connection(store,user_id):
    try:return store.get(user_id,'model_connection',connection_id(user_id))
    except HTTPException as error:
        if error.status_code!=404:raise
        return None


def resolve(cfg,store,user_id):
    record=saved_connection(store,user_id)
    if not record:return cfg
    if record.get('provider') not in ('ollama','chat_completions','responses'):raise HTTPException(503,'已保存的模型协议无效，请重新配置。')
    normalise_url(record['base_url'],record['provider']);allowed_host(cfg,record['base_url'])
    try:key=_cipher(cfg).decrypt(record['encrypted_key'].encode()).decode() if record.get('encrypted_key') else ''
    except InvalidToken:raise HTTPException(503,'无法解密已保存的 API 密钥，请在模型入口重新填写。')
    return cfg.model_copy(update={'cicada_ai_mode':'real','ai_provider':record['provider'],
        'openai_base_url':record['base_url'],'openai_api_key':key,'openai_model':record['model'],
        'ollama_base_url':record['base_url'],'ollama_model':record['model'] if record['provider']=='ollama' else '',
        'ai_supports_vision':record['supports_vision'],'ai_json_mode':record['json_mode'],
        'openai_embedding_model':'','input_cost_per_million':0,'output_cost_per_million':0,'openai_timeout_seconds':max(cfg.openai_timeout_seconds,180) if record['provider']=='ollama' else cfg.openai_timeout_seconds})


def view(cfg,store,user_id):
    record=saved_connection(store,user_id)
    if record:return {'saved':True,'provider':record['provider'],'base_url':record['base_url'],'model':record['model'],'api_key_configured':bool(record.get('encrypted_key')),'supports_vision':record['supports_vision'],'json_mode':record['json_mode'],'configured':bool(record['model'] and (record['provider']=='ollama' or record.get('encrypted_key'))),'source':'personal','updated_at':record.get('updated_at')}
    effective=cfg
    local=effective.ai_provider=='ollama'
    return {'saved':bool(record),'provider':effective.ai_provider,
        'base_url':effective.ollama_base_url if local else effective.openai_base_url,
        'model':effective.ollama_model if local else effective.openai_model,
        'api_key_configured':bool(effective.openai_api_key) if not local else False,
        'supports_vision':effective.ai_supports_vision,'json_mode':effective.ai_json_mode,
        'configured':effective.ai_configured,'source':'personal' if record else 'server',
        'updated_at':record.get('updated_at') if record else None}


def save(cfg,store,user_id,request):
    address=normalise_url(request.base_url,request.provider);allowed_host(cfg,address);previous=saved_connection(store,user_id)
    key=request.api_key.strip() if request.api_key is not None else None
    if request.provider=='ollama':key=''
    elif not key:
        # Never forward an old secret to a newly pasted endpoint.
        if previous and previous['base_url']==address and previous['provider']==request.provider and previous.get('encrypted_key'):
            key=_cipher(cfg).decrypt(previous['encrypted_key'].encode()).decode()
        else:raise HTTPException(422,'首次接入或更换服务地址／协议时，请重新填写 API Key。')
    record={'id':connection_id(user_id),'provider':request.provider,'base_url':address,'model':request.model.strip(),
        'supports_vision':request.supports_vision,'json_mode':request.json_mode,
        'encrypted_key':_cipher(cfg).encrypt(key.encode()).decode() if key else '', 'updated_at':now()}
    if not record['model']:raise HTTPException(422,'请填写供应商实际提供的模型名称。')
    store.put(user_id,'model_connection',record)
    return view(cfg,store,user_id)
