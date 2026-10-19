"""Start API, independent worker, and frontend; stop their process groups on exit."""
import os
import errno
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
processes = []


def stop(signum=None, frame=None):
    for process in reversed(processes):
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    deadline = time.monotonic() + 5
    for process in reversed(processes):
        try:
            process.wait(timeout=max(0.1, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    if signum is not None:
        raise SystemExit(0)


def available(port):
    with socket.socket() as connection:
        try:
            connection.bind(("127.0.0.1", port))
        except OSError as error:
            if error.errno == errno.EADDRINUSE:
                raise SystemExit(f"Port {port} is in use. Stop the previous server or select another port.")
            raise SystemExit(f"Cannot bind local port {port}: {error.strerror}.")


def start(command, cwd, env):
    process = subprocess.Popen(command, cwd=cwd, env=env, start_new_session=True)
    processes.append(process)
    return process


def main():
    if sys.version_info < (3, 11):
        raise SystemExit("Python 3.11 or newer is required.")
    node = os.environ.get("CICADA_NODE") or shutil.which("node")
    if not node:
        raise SystemExit("Node.js 20.9 or newer is required.")
    version = subprocess.check_output([node, "--version"], text=True).strip().lstrip("v")
    if tuple(map(int, version.split(".")[:2])) < (20, 9):
        raise SystemExit("Node.js 20.9 or newer is required.")
    values = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v is not None}
    api_port = int(os.environ.get("CICADA_API_PORT", values.get("CICADA_API_PORT", "8000")))
    web_port = int(os.environ.get("CICADA_WEB_PORT", values.get("CICADA_WEB_PORT", "3000")))
    available(api_port)
    available(web_port)
    api_env = os.environ.copy()
    frontend_env = {key: value for key, value in os.environ.items()
                    if not key.startswith(("OPENAI_", "ELEVENLABS_", "SUPABASE_", "MODEL_CONFIG_"))}
    for key in ("API_INTERNAL_URL", "NEXT_PUBLIC_API_BASE_URL", "NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_ANON_KEY"):
        if key in values and key not in os.environ:
            frontend_env[key] = values[key]
    frontend_env.setdefault("API_INTERNAL_URL", f"http://127.0.0.1:{api_port}")
    # Each Python process reads root .env through the same Settings object.
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    try:
        start([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(api_port)], ROOT / "backend", api_env)
        start([sys.executable, "-m", "app.worker"], ROOT / "backend", api_env)
        start([node, str(ROOT / "frontend/node_modules/next/dist/bin/next"), "dev", "--hostname", "127.0.0.1", "--port", str(web_port)], ROOT / "frontend", frontend_env)
        print(f"Cicada: http://localhost:{web_port} | API docs: http://127.0.0.1:{api_port}/docs", flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(0.3)
        failed = next(process for process in processes if process.poll() is not None)
        return failed.returncode or 1
    finally:
        stop()


if __name__ == "__main__":
    raise SystemExit(main())
