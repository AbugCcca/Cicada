"""Replay, ownership and retention checks using a fake provider, never real keys."""
import json
import os
from pathlib import Path
import httpx
import pytest
from fastapi import HTTPException
from app import audio_cache, speech
from app.ai import AI
from app.config import Settings
from app.models import Synthesize
from app.storage import SQLiteStore, uid


def test_synthetic_audio_is_private_durable_and_reused(tmp_path, monkeypatch):
    voice_file = tmp_path / "voices.json"
    voice_file.write_text(json.dumps([{"id": "test-voice", "name": "Test voice", "accent": "American",
                                       "verified": True, "verified_at": "2026-10-03"}]))
    cfg = Settings(_env_file=None, database_path=str(tmp_path / "app.sqlite3"), storage_path=str(tmp_path / "files"),
                   voice_config_path=str(voice_file), elevenlabs_api_key="fake-test-key", elevenlabs_model_id="test-model")
    store = SQLiteStore(cfg)
    alice, bob = uid(), uid()
    ai = AI(cfg, store)
    calls = []

    def provider(url, **kwargs):
        calls.append(kwargs["json"])
        return httpx.Response(200, content=b"ID3-synthetic-test-audio", request=httpx.Request("POST", url))

    monkeypatch.setattr(speech.httpx, "post", provider)
    req = Synthesize(text="Could you clarify the sampling plan?", voice_id="test-voice")
    assert speech.synthesize(cfg, store, ai, alice, req) == b"ID3-synthetic-test-audio"
    reopened = SQLiteStore(cfg)
    assert speech.synthesize(cfg, reopened, AI(cfg, reopened), alice, req) == b"ID3-synthetic-test-audio"
    assert len(calls) == 1, "Replay after reopening must reuse durable audio."
    assert audio_cache.load(cfg, store, bob, audio_cache.key(cfg, req)) is None
    speech.synthesize(cfg, store, ai, bob, req)
    assert len(calls) == 2
    slow = req.model_copy(update={"speed": 0.8})
    speech.synthesize(cfg, store, ai, alice, slow)
    assert len(calls) == 3 and calls[-1]["voice_settings"]["speed"] == 0.8
    cached_path = Path(cfg.storage_path) / alice / "speech-cache" / f"{audio_cache.key(cfg, req)}.mp3"
    os.utime(cached_path, (0, 0))
    speech.synthesize(cfg, store, ai, alice, req)
    assert len(calls) == 4, "Expired audio must be regenerated."
    audio_cache.invalidate_user(cfg, store, alice)
    assert audio_cache.load(cfg, store, alice, audio_cache.key(cfg, req)) is None
    assert audio_cache.load(cfg, store, bob, audio_cache.key(cfg, req)) == b"ID3-synthetic-test-audio"
    voice_file.write_text(json.dumps([{"id": "test-voice", "name": "Test voice", "accent": "American", "verified": False}]))
    with pytest.raises(HTTPException) as error:
        speech.synthesize(cfg, store, ai, bob, req)
    assert error.value.status_code == 503
    assert len(calls) == 4, "An unverified voice must neither read a cache nor call the provider."


def test_remote_cache_paths_are_owner_scoped_and_expire(tmp_path):
    cfg = Settings(_env_file=None, cicada_mode="real", storage_path=str(tmp_path), tts_cache_ttl_seconds=10)

    class FakePrivateStorage:
        def __init__(self):
            self.objects = {}

        def request(self, method, path, user_id, **kwargs):
            bucket = cfg.supabase_storage_bucket
            if method == "POST" and "/object/list/" in path:
                prefix = kwargs["json_body"]["prefix"]
                assert prefix.startswith(user_id + "/")
                return [{"id": key, "name": key.removeprefix(prefix)} for key in self.objects if key.startswith(prefix)]
            if method == "DELETE":
                for name in kwargs["json_body"]["prefixes"]:
                    assert name.startswith(user_id + "/")
                    self.objects.pop(name, None)
                return None
            name = path.split(f"/{bucket}/", 1)[1]
            assert name.startswith(user_id + "/")
            if method == "POST":
                self.objects[name] = kwargs["content"]
                return None
            if name not in self.objects:
                raise HTTPException(404, "missing private cache")
            return self.objects[name]

    store = FakePrivateStorage()
    alice, bob = uid(), uid()
    req = Synthesize(text="One next step.", voice_id="test-voice")
    cache_key = audio_cache.key(cfg, req)
    audio_cache.save(cfg, store, alice, cache_key, b"generated")
    assert audio_cache.load(cfg, store, alice, cache_key) == b"generated"
    assert audio_cache.load(cfg, store, bob, cache_key) is None
    store.objects[f"{alice}/speech-cache/{cache_key}.json"] = b'{"created_at":0}'
    assert audio_cache.load(cfg, store, alice, cache_key) is None
    assert not store.objects
    audio_cache.save(cfg, store, alice, cache_key, b"generated")
    audio_cache.invalidate_user(cfg, store, alice)
    assert not store.objects
