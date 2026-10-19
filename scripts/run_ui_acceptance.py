"""Launch isolated test API/Worker; never reuse the user's study database.

The demo and simulated providers validate UI/integration only, not model quality.
An already running frontend is required (CICADA_TEST_WEB, default localhost:3000).
"""
import argparse,os,signal,socket,subprocess,sys,tempfile,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--provider',choices=['demo','simulated','unconfigured','local'],default='demo');parser.add_argument('--browser',default='browser-companions.mjs');args=parser.parse_args()
 for port in ([8028,9018] if args.provider=='simulated' else [8028]):
  with socket.socket() as check:
   check.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
   try:check.bind(('127.0.0.1',port))
   except OSError:raise SystemExit(f'Test port {port} is occupied; no test was started.')
 processes=[]
 with tempfile.TemporaryDirectory(prefix='cicada-ui-test-') as directory:
  env=os.environ.copy();env.update(AI_PROVIDER='ollama' if args.provider=='local' else 'responses',OLLAMA_MODEL='qwen3:4b' if args.provider=='local' else '',OPENAI_TIMEOUT_SECONDS='180',CICADA_STORAGE_BACKEND='local',CICADA_AI_MODE='demo' if args.provider=='demo' else 'real',DATABASE_PATH=str(Path(directory)/'records.sqlite3'),STORAGE_PATH=str(Path(directory)/'files'),WORKER_POLL_SECONDS='0.2',OPENAI_API_KEY='test-only-simulated-key' if args.provider=='simulated' else '',OPENAI_MODEL='fixture-model' if args.provider=='simulated' else '',OPENAI_STT_MODEL='',ELEVENLABS_API_KEY='',DOCUMENT_PARSER='pypdf',CICADA_BROWSER_API='http://127.0.0.1:8028',CICADA_TEST_API='http://127.0.0.1:8028/api')
  if args.provider=='simulated':env['OPENAI_BASE_URL']='http://127.0.0.1:9018/v1'
  def start(command,cwd):
   process=subprocess.Popen(command,cwd=cwd,env=env,start_new_session=True);processes.append(process);return process
  try:
   if args.provider=='simulated':start([sys.executable,'-m','uvicorn','scripts.fixture_responses_server:app','--host','127.0.0.1','--port','9018','--no-access-log'],ROOT)
   start([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8028','--no-access-log'],ROOT/'backend')
   start([sys.executable,'-m','app.worker'],ROOT/'backend')
   for attempt in range(60):
    if any(p.poll() is not None for p in processes):raise RuntimeError('Test service failed to start; check whether test ports are already in use.')
    try:
     with urllib.request.urlopen(env['CICADA_TEST_API']+'/health',timeout=.5):break
    except OSError:time.sleep(.2)
   else:raise RuntimeError('Test API startup timed out.')
   browser=start(['node','scripts/'+args.browser],ROOT);code=browser.wait()
   if code:raise SystemExit(code)
  finally:
   for p in reversed(processes):
    if p.poll() is None:os.killpg(p.pid,signal.SIGTERM)
   for p in reversed(processes):
    try:p.wait(timeout=5)
    except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()

if __name__=='__main__':main()
