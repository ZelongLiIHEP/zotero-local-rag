import hashlib
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_host: str = Field(default="127.0.0.1", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    database_path: Path = Field(default=Path("data/app.db"), alias="DATABASE_PATH")
    upload_dir: Path = Field(default=Path("data/uploads"), alias="UPLOAD_DIR")
    chroma_dir: Path = Field(default=Path("data/chroma"), alias="CHROMA_DIR")
    frontend_dist_dir: Path = Field(default=Path("frontend/dist"), alias="FRONTEND_DIST_DIR")

    zotero_api_base: str = Field(default="http://localhost:23119/api", alias="ZOTERO_API_BASE")
    zotero_user_path: str = Field(default="users/0", alias="ZOTERO_USER_PATH")
    zotero_storage_dir: Path | None = Field(default=None, alias="ZOTERO_STORAGE_DIR")

    llm_provider_name: str = Field(default="OpenAI-compatible", alias="LLM_PROVIDER_NAME")
    openai_base_url: str = Field(default="", alias="OPENAI_BASE_URL")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_embedding_model: str = Field(default="", alias="OPENAI_EMBEDDING_MODEL")
    openai_chat_model: str = Field(default="", alias="OPENAI_CHAT_MODEL")

    embedding_provider_name: str = Field(default="Embedding", alias="EMBEDDING_PROVIDER_NAME")
    embedding_base_url: str = Field(default="", alias="EMBEDDING_BASE_URL")
    embedding_api_key: str = Field(default="", alias="EMBEDDING_API_KEY")
    embedding_model: str = Field(default="", alias="EMBEDDING_MODEL")
    chat_provider_name: str = Field(default="Chat", alias="CHAT_PROVIDER_NAME")
    chat_base_url: str = Field(default="", alias="CHAT_BASE_URL")
    chat_api_key: str = Field(default="", alias="CHAT_API_KEY")
    chat_model: str = Field(default="", alias="CHAT_MODEL")

    rag_top_k: int = Field(default=8, alias="RAG_TOP_K")
    chunk_target_chars: int = Field(default=1600, alias="CHUNK_TARGET_CHARS")
    chunk_overlap_chars: int = Field(default=180, alias="CHUNK_OVERLAP_CHARS")
    embedding_batch_size: int = Field(default=20, alias="EMBEDDING_BATCH_SIZE")

    @property
    def zotero_headers(self) -> dict[str, str]:
        return {"Zotero-API-Version": "3"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.chroma_dir.mkdir(parents=True, exist_ok=True)
    return settings



def effective_embedding_api_key(settings: Settings) -> str:
    if settings.embedding_api_key:
        return settings.embedding_api_key
    if settings.embedding_base_url or settings.embedding_model:
        return ""
    return settings.openai_api_key


def effective_embedding_base_url(settings: Settings) -> str:
    return settings.embedding_base_url or settings.openai_base_url


def effective_embedding_model(settings: Settings) -> str:
    model = settings.embedding_model or settings.openai_embedding_model
    return "" if looks_like_url(model) else model


def effective_chat_api_key(settings: Settings) -> str:
    if settings.chat_api_key:
        return settings.chat_api_key
    if settings.chat_base_url or settings.chat_model:
        return ""
    return settings.openai_api_key


def effective_chat_base_url(settings: Settings) -> str:
    return settings.chat_base_url or settings.openai_base_url


def effective_chat_model(settings: Settings) -> str:
    return settings.chat_model or settings.openai_chat_model


def looks_like_url(value: str) -> bool:
    return value.startswith("http://") or value.startswith("https://")


def display_embedding_base_url(settings: Settings) -> str:
    if settings.embedding_base_url:
        return settings.embedding_base_url
    if looks_like_url(settings.openai_embedding_model):
        return settings.openai_embedding_model
    return settings.openai_base_url


def display_embedding_model(settings: Settings) -> str:
    model = effective_embedding_model(settings)
    return "" if looks_like_url(model) else model


def embedding_signature(settings: Settings) -> str:
    raw = "|".join(
        [
            settings.embedding_provider_name.strip().lower(),
            effective_embedding_base_url(settings).strip().rstrip("/").lower(),
            effective_embedding_model(settings).strip(),
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
