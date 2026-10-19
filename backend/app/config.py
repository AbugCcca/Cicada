from typing import Literal
from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

ROOT = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ROOT / '.env'), extra='ignore')
    cicada_mode: Literal['demo','real','local_real'] | None = None
    cicada_ai_mode: Literal['demo','real'] | None = None
    cicada_storage_backend: Literal['local','supabase'] | None = None
    database_path: str = str(ROOT / 'data' / 'cicada.sqlite3')
    storage_path: str = str(ROOT / 'data' / 'files')
    cors_origins: str = 'http://localhost:3000,http://127.0.0.1:3000'
    document_parser: Literal['pypdf','docling'] = 'pypdf'
    max_upload_mb: int = Field(default=25,ge=1,le=100)
    max_audio_mb: int = Field(default=20,ge=1,le=25)
    max_record_seconds: int = Field(default=60,ge=10,le=180)
    max_document_pages: int = 200
    openai_api_key: str = ''
    openai_model: str = ''
    openai_embedding_model: str = ''
    openai_embedding_dimensions: int = 1536
    openai_stt_model: str = ''
    openai_base_url: str = 'https://api.openai.com/v1'
    openai_timeout_seconds: float = 60
    ai_provider: Literal['responses','chat_completions','ollama'] = 'responses'
    ai_supports_vision: bool = False
    ai_json_mode: Literal['json_schema','json_object'] = 'json_schema'
    ollama_base_url: str = 'http://127.0.0.1:11434'
    ollama_model: str = ''
    ollama_context_length: int = Field(default=16384,ge=4096,le=131072)
    model_config_encryption_key: str = ''
    model_api_allowed_hosts: str = ''
    ai_max_output_tokens: int = 4500
    meeting_max_output_tokens: int = 1000
    max_reply_characters: int = 1200
    retrieval_source_characters: int = Field(default=12000,ge=2000,le=60000)
    retrieval_max_sources: int = Field(default=6,ge=1,le=12)
    retrieval_query_characters: int = Field(default=1500,ge=200,le=6000)
    tts_cache_ttl_seconds: int = Field(default=604800,ge=0)
    elevenlabs_api_key: str = ''
    elevenlabs_model_id: str = ''
    voice_config_path: str = str(ROOT / 'voices.json')
    supabase_url: str = ''
    supabase_anon_key: str = ''
    supabase_service_role_key: str = ''
    supabase_storage_bucket: str = 'cicada-private'
    worker_poll_seconds: float = 2
    worker_visibility_seconds: int = 300
    max_document_attempts: int = Field(default=3,ge=1,le=10)
    input_cost_per_million: float = 0
    output_cost_per_million: float = 0

    @property
    def ai_configured(self):
        if self.ai_provider=='ollama':return bool(self.ollama_model)
        return bool(self.openai_api_key and self.openai_model)

    @property
    def ai_mode(self):
        return self.cicada_ai_mode or ('demo' if self.cicada_mode == 'demo' else 'real')

    @property
    def storage_backend(self):
        return self.cicada_storage_backend or ('supabase' if self.cicada_mode == 'real' else 'local')

    @property
    def mode(self):
        if self.ai_mode == 'demo':return 'demo'
        return 'real' if self.storage_backend == 'supabase' else 'local_real'

    @property
    def real(self):
        """Deprecated compatibility alias for remote persistence only."""
        return self.storage_backend == 'supabase'

@lru_cache
def settings():
    return Settings()
