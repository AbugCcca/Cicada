"""Start/reuse local Ollama and install a configurable Qwen3 model, no API key."""
import argparse,json,os,shutil,subprocess,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def models():
 try:
  with urllib.request.urlopen('http://127.0.0.1:11434/api/tags',timeout=2) as response:return json.load(response)['models']
 except OSError:return None

def main():
 default_model='qwen3:4b'
 if (ROOT/'.env').is_file():
  for line in (ROOT/'.env').read_text().splitlines():
   if line.strip().startswith('OLLAMA_MODEL='):
    default_model=line.strip().split('=',1)[1].strip().strip('\"\'') or default_model
 parser=argparse.ArgumentParser();parser.add_argument('--model',default=os.environ.get('OLLAMA_MODEL',default_model));args=parser.parse_args()
 executable=shutil.which('ollama')
 if not executable:raise SystemExit('请先安装 Ollama：https://ollama.com/download ，再重新启动。')
 process=None;root=ROOT/'data'/'ollama-models';root.mkdir(parents=True,exist_ok=True)
 if models() is None:
  env={**os.environ,'OLLAMA_HOST':'127.0.0.1:11434','OLLAMA_MODELS':str(root),'OLLAMA_NO_CLOUD':'1'}
  process=subprocess.Popen([executable,'serve'],env=env)
  for _ in range(60):
   if process.poll() is not None:raise SystemExit('Ollama 启动失败，请查看上方错误。')
   if models() is not None:break
   time.sleep(.25)
  else:raise SystemExit('等待 Ollama 启动超时。')
 names={m['name'] for m in models() or []}
 if args.model not in names:subprocess.run([executable,'pull',args.model],check=True)
 print(f'本地模型已就绪：{args.model}，地址 http://127.0.0.1:11434。请在 Cicada 服务入口保存并测试。',flush=True)
 if process:
  print('保持此窗口打开；按 Ctrl+C 关闭本次启动的 Ollama。',flush=True)
  try:process.wait()
  except KeyboardInterrupt:process.terminate();process.wait()

if __name__=='__main__':main()
