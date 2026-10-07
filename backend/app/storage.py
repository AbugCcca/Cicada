"""User-scoped record persistence. Every read/filter has an owner predicate."""
import hashlib
import json
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import httpx
from fastapi import HTTPException
from .config import Settings


def uid():
    return str(uuid.uuid4())


def now():
    return datetime.now(timezone.utc).isoformat()


class SQLiteStore:
    def __init__(self, cfg: Settings):
        self.cfg = cfg
        Path(cfg.database_path).parent.mkdir(parents=True, exist_ok=True)
        Path(cfg.storage_path).mkdir(parents=True, exist_ok=True)
        with self.db() as con:
            con.executescript('''
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS records (id TEXT PRIMARY KEY, user_id TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS record_owner_kind ON records(user_id,kind);
            CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, expires REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, user_id TEXT NOT NULL, document_id TEXT NOT NULL UNIQUE, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, visible_at REAL NOT NULL, error TEXT);
            ''')

    @contextmanager
    def db(self):
        con = sqlite3.connect(self.cfg.database_path, timeout=30)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def create_session(self):
        token = secrets.token_urlsafe(48)
        user_id = uid()
        with self.db() as con:
            con.execute('INSERT INTO sessions VALUES (?,?,?)', (hashlib.sha256(token.encode()).hexdigest(), user_id, time.time()+60*60*24*30))
        return token, user_id

    def authenticate(self, token):
        with self.db() as con:
            row = con.execute('SELECT user_id FROM sessions WHERE token_hash=? AND expires>?', (hashlib.sha256(token.encode()).hexdigest(), time.time())).fetchone()
        if not row:
            raise HTTPException(401, '登录已失效，请重新进入本地账户。')
        return row['user_id']

    def put(self, user_id, kind, data):
        item = dict(data)
        item.setdefault('id', uid())
        item.setdefault('created_at', now())
        with self.db() as con:
            parent_map={'course_id':'course','document_id':'document','meeting_id':'meeting','lesson_id':'lesson'}
            for field,parent_kind in parent_map.items():
                parent_id=item.get(field)
                if parent_id and not con.execute('SELECT 1 FROM records WHERE id=? AND user_id=? AND kind=?',(parent_id,user_id,parent_kind)).fetchone():raise HTTPException(404,'关联资源不存在或您无权访问。')
            existing = con.execute('SELECT user_id,kind FROM records WHERE id=?', (item['id'],)).fetchone()
            if existing and (existing['user_id'] != user_id or existing['kind'] != kind):
                raise HTTPException(404, '资源不存在。')
            con.execute('INSERT INTO records VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload', (item['id'],user_id,kind,json.dumps(item,ensure_ascii=False),item['created_at']))
        return item

    def update_existing(self,user_id,kind,data):
        with self.db() as con:
            result=con.execute('UPDATE records SET payload=? WHERE id=? AND user_id=? AND kind=?',(json.dumps(data,ensure_ascii=False),data['id'],user_id,kind))
            if result.rowcount!=1:raise HTTPException(404,'资源已删除，任务停止。')
        return data

    def get(self, user_id, kind, item_id):
        with self.db() as con:
            row = con.execute('SELECT payload FROM records WHERE user_id=? AND kind=? AND id=?',(user_id,kind,item_id)).fetchone()
        if not row:
            raise HTTPException(404, '资源不存在或您无权访问。')
        return json.loads(row['payload'])

    def list(self, user_id, kind, **filters):
        with self.db() as con:
            rows = con.execute('SELECT payload FROM records WHERE user_id=? AND kind=? ORDER BY created_at',(user_id,kind)).fetchall()
        items = [json.loads(x['payload']) for x in rows]
        return [x for x in items if all(x.get(k) == v for k,v in filters.items())]

    def delete(self, user_id, kind, item_id):
        self.get(user_id, kind, item_id)
        with self.db() as con:
            con.execute('DELETE FROM records WHERE user_id=? AND kind=? AND id=?',(user_id,kind,item_id))

    def delete_related(self, user_id, document_id):
        for kind in ['page','content','phrase']:
            for item in self.list(user_id, kind):
                if item.get('document_id') == document_id or document_id in item.get('document_ids',[]):
                    self.delete(user_id,kind,item['id'])
        with self.db() as con:
            con.execute('DELETE FROM jobs WHERE user_id=? AND document_id=?',(user_id,document_id))

    def file_write(self, user_id, document_id, content):
        path = Path(self.cfg.storage_path)/user_id/f'{document_id}.pdf'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def file_read(self,user_id,document_id):
        self.get(user_id,'document',document_id)
        path=Path(self.cfg.storage_path)/user_id/f'{document_id}.pdf'
        if not path.exists():
            raise HTTPException(404,'原文件不可用。')
        return path.read_bytes()

    def file_delete(self,user_id,document_id):
        (Path(self.cfg.storage_path)/user_id/f'{document_id}.pdf').unlink(missing_ok=True)

    def enqueue(self,user_id,document_id):
        with self.db() as con:
            con.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?) ON CONFLICT(document_id) DO UPDATE SET status=\'queued\',visible_at=excluded.visible_at,error=NULL,attempts=0', (uid(),user_id,document_id,'queued',0,time.time(),None))

    def claim_job(self):
        with self.db() as con:
            con.execute('BEGIN IMMEDIATE')
            row=con.execute("SELECT * FROM jobs WHERE status IN ('queued','running') AND visible_at<=? ORDER BY visible_at LIMIT 1",(time.time(),)).fetchone()
            if not row:
                return None
            con.execute("UPDATE jobs SET status='running',attempts=attempts+1,visible_at=? WHERE id=?",(time.time()+self.cfg.worker_visibility_seconds,row['id']))
            result=dict(row)
            result['attempts']+=1
            return result

    def refresh_job(self,job):
        with self.db() as con:
            con.execute("UPDATE jobs SET visible_at=? WHERE id=? AND status='running'",(time.time()+self.cfg.worker_visibility_seconds,job['id']))

    def complete_job(self,job):
        with self.db() as con:
            con.execute("UPDATE jobs SET status='done' WHERE id=?",(job['id'],))

    def fail_job(self,job,error):
        with self.db() as con:
            con.execute("UPDATE jobs SET status='failed',error=? WHERE id=?",(error,job['id']))

    def chunks_write(self,user_id,course_id,document_id,pages,embeddings=None):
        pass  # Local lexical retrieval reads the same scoped page records.

    def chunks_delete(self,user_id,document_id):
        pass


class SupabaseStore:
    """REST access uses a verified user's JWT; service role is confined to worker jobs."""
    def __init__(self,cfg: Settings):
        if not cfg.supabase_url or not cfg.supabase_anon_key:
            raise RuntimeError('真实模式需要 SUPABASE_URL 和 SUPABASE_ANON_KEY。')
        self.cfg=cfg
        self.tokens={}

    def request(self,method,path,user_id=None,json_body=None,content=None,headers=None,worker=False,params=None):
        key=self.cfg.supabase_service_role_key if worker else self.cfg.supabase_anon_key
        token=key if worker else self.tokens.get(user_id,'')
        h={'apikey':key,'Authorization':f'Bearer {token}'}
        h.update(headers or {})
        try:
            r=httpx.request(method,self.cfg.supabase_url.rstrip('/')+path,headers=h,json=json_body,content=content,params=params,timeout=60)
            r.raise_for_status()
            if not r.content:return None
            if 'application/json' in r.headers.get('content-type',''):return r.json()
            return r.content
        except httpx.HTTPStatusError as e:
            code=404 if e.response.status_code in [401,403,404] else 503
            raise HTTPException(code,'Supabase 请求失败，请检查权限策略和配置。')
        except httpx.RequestError:
            raise HTTPException(503,'Supabase 暂时无法连接。')

    def authenticate(self,token):
        try:
            r=httpx.get(self.cfg.supabase_url.rstrip('/')+'/auth/v1/user',headers={'apikey':self.cfg.supabase_anon_key,'Authorization':f'Bearer {token}'},timeout=15)
            if r.status_code!=200:raise HTTPException(401,'登录已失效。')
            user_id=r.json()['id']
            self.tokens[user_id]=token
            return user_id
        except httpx.RequestError:raise HTTPException(503,'无法验证登录状态。')

    def put(self,user_id,kind,data):
        item=dict(data);item.setdefault('id',uid());item.setdefault('created_at',now())
        rows=self.request('POST','/rest/v1/cicada_records',user_id,json_body={'id':item['id'],'user_id':user_id,'kind':kind,'payload':item},headers={'Prefer':'resolution=merge-duplicates,return=representation'})
        return rows[0]['payload']

    def update_existing(self,user_id,kind,data):
        rows=self.request('PATCH','/rest/v1/cicada_records',user_id,json_body={'payload':data},params={'id':f'eq.{data["id"]}','user_id':f'eq.{user_id}','kind':f'eq.{kind}'},headers={'Prefer':'return=representation'})
        if not rows:raise HTTPException(404,'资源已删除，任务停止。')
        return rows[0]['payload']

    def get(self,user_id,kind,item_id):
        rows=self.request('GET','/rest/v1/cicada_records',user_id,params={'id':f'eq.{item_id}','user_id':f'eq.{user_id}','kind':f'eq.{kind}','select':'payload'})
        if not rows:raise HTTPException(404,'资源不存在或您无权访问。')
        return rows[0]['payload']

    def list(self,user_id,kind,**filters):
        rows=[];offset=0
        while True:
            batch=self.request('GET','/rest/v1/cicada_records',user_id,params={'user_id':f'eq.{user_id}','kind':f'eq.{kind}','select':'payload','order':'created_at.asc'},headers={'Range':f'{offset}-{offset+999}'})
            rows.extend(batch)
            if len(batch)<1000:break
            offset+=1000
        return [x['payload'] for x in rows if all(x['payload'].get(k)==v for k,v in filters.items())]

    def delete(self,user_id,kind,item_id):
        self.get(user_id,kind,item_id)
        self.request('DELETE','/rest/v1/cicada_records',user_id,params={'id':f'eq.{item_id}','user_id':f'eq.{user_id}','kind':f'eq.{kind}'})

    def delete_related(self,user_id,document_id):
        for kind in ['page','content','phrase']:
            for item in self.list(user_id,kind):
                if item.get('document_id')==document_id or document_id in item.get('document_ids',[]):self.delete(user_id,kind,item['id'])

    def file_write(self,user_id,document_id,content):
        self.request('POST',f'/storage/v1/object/{self.cfg.supabase_storage_bucket}/{user_id}/{document_id}.pdf',user_id,content=content,headers={'Content-Type':'application/pdf','x-upsert':'true'})

    def file_read(self,user_id,document_id):
        self.get(user_id,'document',document_id)
        return self.request('GET',f'/storage/v1/object/authenticated/{self.cfg.supabase_storage_bucket}/{user_id}/{document_id}.pdf',user_id)

    def file_delete(self,user_id,document_id):
        self.request('DELETE',f'/storage/v1/object/{self.cfg.supabase_storage_bucket}',user_id,json_body={'prefixes':[f'{user_id}/{document_id}.pdf']})

    def enqueue(self,user_id,document_id):
        self.request('POST','/rest/v1/rpc/enqueue_cicada_document',user_id,json_body={'p_document_id':document_id})

    def claim_job(self):
        if not self.cfg.supabase_service_role_key:raise RuntimeError('Worker 需要 SUPABASE_SERVICE_ROLE_KEY。')
        rows=self.request('POST','/rest/v1/rpc/read_cicada_document',worker=True,json_body={'p_visibility_seconds':self.cfg.worker_visibility_seconds})
        if not rows:return None
        row=rows[0]; msg=row['message']; user_id=msg['user_id']
        self.tokens[user_id]=self.cfg.supabase_service_role_key
        return {'id':row['msg_id'],'user_id':user_id,'document_id':msg['document_id'],'attempts':row.get('read_ct',1)}

    def refresh_job(self,job):
        self.request('POST','/rest/v1/rpc/renew_cicada_document',worker=True,json_body={'p_message_id':job['id'],'p_visibility_seconds':self.cfg.worker_visibility_seconds})

    def complete_job(self,job):
        self.request('POST','/rest/v1/rpc/archive_cicada_document',worker=True,json_body={'p_message_id':job['id']})

    def fail_job(self,job,error):
        self.complete_job(job)

    def chunks_write(self,user_id,course_id,document_id,pages,embeddings=None):
        self.chunks_delete(user_id,document_id)
        if not embeddings:return
        rows=[{'id':p['id'],'user_id':user_id,'course_id':course_id,'document_id':document_id,'page':p['page'],'section':p['section'],'content':p['text'],'embedding':e} for p,e in zip(pages,embeddings)]
        if rows:self.request('POST','/rest/v1/cicada_chunks',user_id,json_body=rows,headers={'Prefer':'resolution=merge-duplicates'})

    def chunks_delete(self,user_id,document_id):
        self.request('DELETE','/rest/v1/cicada_chunks',user_id,params={'user_id':f'eq.{user_id}','document_id':f'eq.{document_id}'})

    def search_chunks(self,user_id,course_id,embedding):
        return self.request('POST','/rest/v1/rpc/match_cicada_chunks',user_id,json_body={'query_embedding':embedding,'p_course_id':course_id,'match_count':6})


def create_store(cfg):
    return SupabaseStore(cfg) if cfg.storage_backend == 'supabase' else SQLiteStore(cfg)
