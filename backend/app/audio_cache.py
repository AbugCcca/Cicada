"""Private durable cache for generated speech; never stores microphone recordings."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
from fastapi import HTTPException


def key(cfg, request):
    values = {"text": request.text, "voice": request.voice_id,
              "speed": request.speed, "model": cfg.elevenlabs_model_id}
    return hashlib.sha256(json.dumps(values, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _local_directory(cfg, user_id):
    return Path(cfg.storage_path) / user_id / "speech-cache"


def load(cfg, store, user_id, cache_key):
    ttl = cfg.tts_cache_ttl_seconds
    if ttl <= 0:
        return None
    if cfg.storage_backend == 'supabase':
        path = f"{user_id}/speech-cache/{cache_key}"
        try:
            metadata = store.request("GET", f"/storage/v1/object/authenticated/{cfg.supabase_storage_bucket}/{path}.json", user_id)
            if isinstance(metadata, bytes):
                metadata = json.loads(metadata)
            if time.time() - metadata["created_at"] >= ttl:
                _delete_remote(cfg, store, user_id, [f"{path}.mp3", f"{path}.json"])
                return None
            return store.request("GET", f"/storage/v1/object/authenticated/{cfg.supabase_storage_bucket}/{path}.mp3", user_id)
        except HTTPException as error:
            if error.status_code == 404:
                return None
            raise
        except (ValueError, KeyError, TypeError):
            return None
    directory = _local_directory(cfg, user_id)
    if not directory.exists():
        return None
    # Remove expired synthetic outputs when this user next uses playback.
    for path in directory.glob("*.mp3"):
        try:
            if time.time() - path.stat().st_mtime >= ttl:
                path.unlink(missing_ok=True)
        except FileNotFoundError:
            pass  # Another playback or material deletion may have pruned it.
    path = directory / f"{cache_key}.mp3"
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def save(cfg, store, user_id, cache_key, audio):
    if cfg.tts_cache_ttl_seconds <= 0:
        return
    if cfg.storage_backend == 'supabase':
        path = f"{user_id}/speech-cache/{cache_key}"
        store.request("POST", f"/storage/v1/object/{cfg.supabase_storage_bucket}/{path}.mp3", user_id,
                      content=audio, headers={"Content-Type": "audio/mpeg", "x-upsert": "true"})
        store.request("POST", f"/storage/v1/object/{cfg.supabase_storage_bucket}/{path}.json", user_id,
                      content=json.dumps({"created_at": time.time()}).encode(),
                      headers={"Content-Type": "application/json", "x-upsert": "true"})
        return
    directory = _local_directory(cfg, user_id)
    directory.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as output:
            temporary = Path(output.name)
            output.write(audio)
        os.replace(temporary, directory / f"{cache_key}.mp3")
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def _delete_remote(cfg, store, user_id, paths):
    store.request("DELETE", f"/storage/v1/object/{cfg.supabase_storage_bucket}", user_id,
                  json_body={"prefixes": paths})


def invalidate_user(cfg, store, user_id):
    """Deleting course material also removes that user's reusable synthetic audio.

    The cache does not retain document IDs or raw learning text, so clearing this
    disposable cache avoids retaining speech derived from deleted material.
    """
    if cfg.storage_backend == 'supabase':
        prefix = f"{user_id}/speech-cache/"
        while True:
            objects = store.request("POST", f"/storage/v1/object/list/{cfg.supabase_storage_bucket}", user_id,
                                    json_body={"prefix": prefix, "limit": 1000, "offset": 0})
            paths = [prefix + item["name"] for item in objects if item.get("id")]
            if not paths:
                break
            _delete_remote(cfg, store, user_id, paths)
        return
    directory = _local_directory(cfg, user_id)
    if directory.exists():
        for path in directory.iterdir():
            if path.is_file():
                path.unlink(missing_ok=True)
