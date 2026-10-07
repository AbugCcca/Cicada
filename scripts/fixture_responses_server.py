"""TEST ONLY: simulated OpenAI Responses endpoint for local browser integration.

Run with uvicorn on a temporary loopback port. This is never an application
fallback and its output is not evidence of real model quality.
"""
from pathlib import Path
import sys
from fastapi import FastAPI

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'/'tests'))
from fixture_provider import FixtureProvider

app=FastAPI(title='Cicada test-only simulated model endpoint')
provider=FixtureProvider()
@app.post('/v1/responses')
def respond(payload:dict):return provider.generate(payload)
@app.get('/test/operations')
def operations():return {'simulated':True,'operations':[name for name,_ in provider.calls]}
