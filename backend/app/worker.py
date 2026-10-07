"""Run separately: python -m app.worker. No PDF parsing blocks HTTP requests."""
import argparse
import time
from .config import settings
from .storage import create_store
from .ai import AI
from .documents import run_one_job

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--once',action='store_true');args=parser.parse_args()
    cfg=settings();store=create_store(cfg);ai=AI(cfg,store)
    while True:
        processed=run_one_job(store,cfg,ai)
        if args.once:return
        if not processed:time.sleep(cfg.worker_poll_seconds)

if __name__=='__main__':main()
