import asyncio

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .chat_service import ChatService
from .config import (
    display_embedding_base_url,
    display_embedding_model,
    effective_chat_api_key,
    effective_chat_base_url,
    effective_chat_model,
    effective_embedding_api_key,
    embedding_signature,
    get_settings,
    looks_like_url,
)
from .database import Database, profile_public_dict
from .errors import sanitize_error
from .ingest import IngestService
from .jobs import JobManager
from .schemas import ChatRequest, ChatResponse, CollectionNode, IngestRequest, IngestResponse, JobStatus
from .zotero_client import ZoteroClient

settings = get_settings()
db = Database(settings.database_path)
jobs = JobManager(db)


class ModelApiRequest(BaseModel):
    profileId: int | None = None
    profileName: str = ""
    embeddingApiKey: str = ""
    embeddingBaseUrl: str = ""
    embeddingModel: str = ""
    embeddingProviderName: str = ""
    chatApiKey: str = ""
    chatBaseUrl: str = ""
    chatModel: str = ""
    chatProviderName: str = ""
    apiKey: str = ""
    apiBaseUrl: str = ""
    providerName: str = ""


def api_keys_cross_wired(embedding_key: str, chat_key: str, embedding_base_url: str, chat_base_url: str) -> bool:
    return bool(
        embedding_key
        and chat_key
        and embedding_key == chat_key
        and embedding_base_url
        and chat_base_url
        and embedding_base_url.rstrip("/") != chat_base_url.rstrip("/")
    )


def has_model_api_key() -> bool:
    embedding_key = effective_embedding_api_key(settings).strip()
    chat_key = effective_chat_api_key(settings).strip()
    embedding_model = display_embedding_model(settings).strip()
    chat_model = effective_chat_model(settings).strip()
    embedding_base_url = display_embedding_base_url(settings).strip()
    chat_base_url = effective_chat_base_url(settings).strip()
    return bool(
        embedding_key
        and chat_key
        and embedding_key != "replace-me"
        and chat_key != "replace-me"
        and embedding_model
        and chat_model
        and embedding_base_url
        and chat_base_url
        and not api_keys_cross_wired(embedding_key, chat_key, embedding_base_url, chat_base_url)
    )


def write_env_value(key: str, value: str) -> None:
    env_path = settings.database_path.parent.parent / ".env"
    if not env_path.exists():
        source = settings.database_path.parent.parent / ".env.example"
        if source.exists():
            env_path.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
        else:
            env_path.write_text("", encoding="utf-8")

    lines = env_path.read_text(encoding="utf-8").splitlines()
    prefix = f"{key}="
    replacement = f"{key}={value}"
    for index, line in enumerate(lines):
        if line.startswith(prefix):
            lines[index] = replacement
            break
    else:
        lines.append(replacement)
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def collection_tree(rows: list[dict]) -> list[CollectionNode]:
    nodes = {
        row["key"]: CollectionNode(
            key=row["key"],
            name=row.get("data", {}).get("name", row["key"]),
            parent_key=row.get("data", {}).get("parentCollection") or None,
        )
        for row in rows
    }
    roots: list[CollectionNode] = []
    for node in nodes.values():
        if node.parent_key and node.parent_key in nodes:
            nodes[node.parent_key].children.append(node)
        else:
            roots.append(node)

    def sort_children(node: CollectionNode) -> None:
        node.children.sort(key=lambda child: child.name.lower())
        for child in node.children:
            sort_children(child)

    roots.sort(key=lambda node: node.name.lower())
    for root in roots:
        sort_children(root)
    return roots



def profile_from_settings() -> dict:
    return {
        "name": f"{settings.embedding_provider_name or 'Embedding'} / {settings.chat_provider_name or 'Chat'}",
        "embedding_provider_name": settings.embedding_provider_name or settings.llm_provider_name or "Embedding",
        "embedding_base_url": display_embedding_base_url(settings),
        "embedding_api_key": settings.embedding_api_key or settings.openai_api_key,
        "embedding_model": display_embedding_model(settings),
        "chat_provider_name": settings.chat_provider_name or settings.llm_provider_name or "Chat",
        "chat_base_url": effective_chat_base_url(settings),
        "chat_api_key": settings.chat_api_key or settings.openai_api_key,
        "chat_model": effective_chat_model(settings),
    }


def apply_profile(profile: dict) -> None:
    settings.embedding_provider_name = profile["embedding_provider_name"]
    settings.embedding_base_url = profile["embedding_base_url"]
    settings.embedding_api_key = profile["embedding_api_key"]
    settings.embedding_model = profile["embedding_model"]
    settings.chat_provider_name = profile["chat_provider_name"]
    settings.chat_base_url = profile["chat_base_url"]
    settings.chat_api_key = profile["chat_api_key"]
    settings.chat_model = profile["chat_model"]
    settings.llm_provider_name = profile["chat_provider_name"]
    settings.openai_base_url = profile["chat_base_url"]
    settings.openai_api_key = profile["chat_api_key"]
    settings.openai_embedding_model = profile["embedding_model"]
    settings.openai_chat_model = profile["chat_model"]
    write_env_value("EMBEDDING_PROVIDER_NAME", profile["embedding_provider_name"])
    write_env_value("EMBEDDING_BASE_URL", profile["embedding_base_url"])
    write_env_value("EMBEDDING_API_KEY", profile["embedding_api_key"])
    write_env_value("EMBEDDING_MODEL", profile["embedding_model"])
    write_env_value("CHAT_PROVIDER_NAME", profile["chat_provider_name"])
    write_env_value("CHAT_BASE_URL", profile["chat_base_url"])
    write_env_value("CHAT_API_KEY", profile["chat_api_key"])
    write_env_value("CHAT_MODEL", profile["chat_model"])
    write_env_value("LLM_PROVIDER_NAME", profile["chat_provider_name"])
    write_env_value("OPENAI_BASE_URL", profile["chat_base_url"])
    write_env_value("OPENAI_API_KEY", profile["chat_api_key"])
    write_env_value("OPENAI_EMBEDDING_MODEL", profile["embedding_model"])
    write_env_value("OPENAI_CHAT_MODEL", profile["chat_model"])


def clear_model_settings() -> None:
    for key in [
        "EMBEDDING_PROVIDER_NAME",
        "EMBEDDING_BASE_URL",
        "EMBEDDING_API_KEY",
        "EMBEDDING_MODEL",
        "CHAT_PROVIDER_NAME",
        "CHAT_BASE_URL",
        "CHAT_API_KEY",
        "CHAT_MODEL",
        "LLM_PROVIDER_NAME",
        "OPENAI_BASE_URL",
        "OPENAI_API_KEY",
        "OPENAI_EMBEDDING_MODEL",
        "OPENAI_CHAT_MODEL",
    ]:
        write_env_value(key, "")
    settings.embedding_provider_name = "Embedding"
    settings.embedding_base_url = ""
    settings.embedding_api_key = ""
    settings.embedding_model = ""
    settings.chat_provider_name = "Chat"
    settings.chat_base_url = ""
    settings.chat_api_key = ""
    settings.chat_model = ""
    settings.llm_provider_name = ""
    settings.openai_base_url = ""
    settings.openai_api_key = ""
    settings.openai_embedding_model = ""
    settings.openai_chat_model = ""


def ensure_default_profile_loaded() -> int | None:
    db.ensure_api_profile(profile_from_settings())
    profiles = db.list_api_profiles_with_keys()
    if not profiles:
        return None
    default = profiles[0]
    current_sig = (settings.embedding_api_key, settings.chat_api_key, settings.embedding_model, settings.chat_model)
    profile_sig = (default["embedding_api_key"], default["chat_api_key"], default["embedding_model"], default["chat_model"])
    if current_sig != profile_sig:
        apply_profile(default)
    return default["id"]

app = FastAPI(title="Zotero Local RAG", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict:
    return {"ok": True, "zoteroApiBase": settings.zotero_api_base}


@app.get("/api/config")
async def config_status() -> dict:
    active_profile_id = ensure_default_profile_loaded()
    profiles = db.list_api_profiles()
    embedding_key = effective_embedding_api_key(settings).strip()
    chat_key = effective_chat_api_key(settings).strip()
    embedding_base_url = display_embedding_base_url(settings).strip()
    chat_base_url = effective_chat_base_url(settings).strip()
    cross_wired = api_keys_cross_wired(embedding_key, chat_key, embedding_base_url, chat_base_url)
    return {
        "hasApiKey": has_model_api_key(),
        "hasOpenaiKey": has_model_api_key(),
        "warning": "Embedding and Chat use different Base URLs but currently have the same saved API key. Please save each provider key separately." if cross_wired else "",
        "activeProfileId": active_profile_id,
        "profiles": profiles,
        "providerName": settings.llm_provider_name,
        "apiBaseUrl": settings.openai_base_url,
        "embeddingModel": display_embedding_model(settings),
        "chatModel": effective_chat_model(settings),
        "embedding": {
            "providerName": settings.embedding_provider_name or settings.llm_provider_name,
            "baseUrl": embedding_base_url,
            "model": display_embedding_model(settings),
            "hasApiKey": bool(embedding_key and not cross_wired),
        },
        "chat": {
            "providerName": settings.chat_provider_name or settings.llm_provider_name,
            "baseUrl": chat_base_url,
            "model": effective_chat_model(settings),
            "hasApiKey": bool(chat_key and not cross_wired),
        },
    }


def build_profile_from_request(request: ModelApiRequest, existing: dict | None = None) -> dict:
    legacy_key = request.apiKey.strip()
    legacy_base_url = request.apiBaseUrl.strip()
    legacy_provider = request.providerName.strip()
    embedding_key = request.embeddingApiKey.strip() or legacy_key or (existing or {}).get("embedding_api_key") or effective_embedding_api_key(settings)
    chat_key = request.chatApiKey.strip() or legacy_key or (existing or {}).get("chat_api_key") or effective_chat_api_key(settings)
    embedding_provider = request.embeddingProviderName.strip() or legacy_provider or (existing or {}).get("embedding_provider_name") or settings.embedding_provider_name or "Embedding"
    chat_provider = request.chatProviderName.strip() or legacy_provider or (existing or {}).get("chat_provider_name") or settings.chat_provider_name or "Chat"
    embedding_base_url = request.embeddingBaseUrl.strip() or legacy_base_url or (existing or {}).get("embedding_base_url") or display_embedding_base_url(settings)
    chat_base_url = request.chatBaseUrl.strip() or legacy_base_url or (existing or {}).get("chat_base_url") or effective_chat_base_url(settings)
    embedding_model = request.embeddingModel.strip() or (existing or {}).get("embedding_model") or display_embedding_model(settings)
    chat_model = request.chatModel.strip() or (existing or {}).get("chat_model") or effective_chat_model(settings)
    profile_name = request.profileName.strip() or (existing or {}).get("name") or f"{embedding_provider} / {chat_provider}"

    if not embedding_key:
        raise HTTPException(status_code=400, detail="Embedding API Key cannot be empty.")
    if not chat_key:
        raise HTTPException(status_code=400, detail="Chat API Key cannot be empty.")
    if not embedding_base_url:
        raise HTTPException(status_code=400, detail="Embedding Base URL cannot be empty.")
    if not embedding_model:
        raise HTTPException(status_code=400, detail="Embedding model cannot be empty.")
    if looks_like_url(embedding_model):
        raise HTTPException(status_code=400, detail="Embedding model looks like a URL. Put URLs in Base URL fields, not model fields.")
    if not chat_base_url:
        raise HTTPException(status_code=400, detail="Chat Base URL cannot be empty.")
    if not chat_model:
        raise HTTPException(status_code=400, detail="Chat model cannot be empty.")
    if looks_like_url(chat_model):
        raise HTTPException(status_code=400, detail="Chat model looks like a URL. Put URLs in Base URL fields, not model fields.")
    if api_keys_cross_wired(embedding_key, chat_key, embedding_base_url, chat_base_url):
        raise HTTPException(status_code=400, detail="Embedding and Chat use different Base URLs but have the same API key. Fill each provider key separately.")

    return {
        "name": profile_name,
        "embedding_provider_name": embedding_provider,
        "embedding_base_url": embedding_base_url,
        "embedding_api_key": embedding_key,
        "embedding_model": embedding_model,
        "chat_provider_name": chat_provider,
        "chat_base_url": chat_base_url,
        "chat_api_key": chat_key,
        "chat_model": chat_model,
    }


def save_model_api_config(request: ModelApiRequest) -> dict:
    existing = db.get_api_profile(request.profileId) if request.profileId else None
    if request.profileId and existing is None:
        raise HTTPException(status_code=404, detail="API profile not found.")
    profile = build_profile_from_request(request, existing)
    profile_id = db.save_api_profile(profile, request.profileId, make_default=True)
    profile["id"] = profile_id
    apply_profile(profile)
    return {"hasApiKey": True, "hasOpenaiKey": True, "activeProfileId": profile_id}


@app.post("/api/config/model-api")
async def save_model_api(request: ModelApiRequest) -> dict:
    return save_model_api_config(request)


@app.post("/api/config/openai-key")
async def save_openai_key(request: ModelApiRequest) -> dict:
    return save_model_api_config(request)


@app.get("/api/model-profiles")
async def model_profiles() -> dict:
    active_profile_id = ensure_default_profile_loaded()
    return {"activeProfileId": active_profile_id, "profiles": db.list_api_profiles()}


@app.post("/api/model-profiles")
async def create_model_profile(request: ModelApiRequest) -> dict:
    profile = build_profile_from_request(request)
    profile_id = db.save_api_profile(profile, make_default=True)
    profile["id"] = profile_id
    apply_profile(profile)
    return {"activeProfileId": profile_id, "profiles": db.list_api_profiles()}


@app.put("/api/model-profiles/{profile_id}")
async def update_model_profile(profile_id: int, request: ModelApiRequest) -> dict:
    existing = db.get_api_profile(profile_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="API profile not found.")
    profile = build_profile_from_request(request, existing)
    db.save_api_profile(profile, profile_id, make_default=True)
    profile["id"] = profile_id
    apply_profile(profile)
    return {"activeProfileId": profile_id, "profiles": db.list_api_profiles()}


@app.post("/api/model-profiles/{profile_id}/apply")
async def apply_model_profile(profile_id: int) -> dict:
    profile = db.get_api_profile(profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="API profile not found.")
    db.save_api_profile(profile, profile_id, make_default=True)
    apply_profile(profile)
    return {"activeProfileId": profile_id, "profiles": db.list_api_profiles()}


@app.delete("/api/model-profiles/{profile_id}")
async def delete_model_profile(profile_id: int) -> dict:
    db.delete_api_profile(profile_id)
    profiles = db.list_api_profiles_with_keys()
    active_profile_id = profiles[0]["id"] if profiles else None
    if profiles:
        apply_profile(profiles[0])
    else:
        clear_model_settings()
    return {"activeProfileId": active_profile_id, "profiles": db.list_api_profiles()}


@app.get("/api/zotero/collections", response_model=list[CollectionNode])
async def zotero_collections() -> list[CollectionNode]:
    try:
        zotero = ZoteroClient(settings)
        return collection_tree(await zotero.collections())
    except Exception as exc:
        raise HTTPException(status_code=502, detail=sanitize_error(exc)) from exc


@app.get("/api/index-status/{collection_key}")
async def index_status(collection_key: str) -> dict:
    status = db.index_status(collection_key, embedding_signature(settings))
    status["embeddingModel"] = status.get("embeddingModel") or display_embedding_model(settings)
    status["embeddingProviderName"] = status.get("embeddingProviderName") or settings.embedding_provider_name
    return status


@app.post("/api/ingest", response_model=IngestResponse)
async def ingest(request: IngestRequest) -> IngestResponse:
    if not has_model_api_key():
        raise HTTPException(status_code=400, detail="Configure both Embedding API and Chat API before ingesting.")
    job = jobs.create(request.collectionKey)
    current_status = db.index_status(request.collectionKey, embedding_signature(settings))
    if current_status.get("built") and not request.forceRebuild:
        await jobs.update(
            job.jobId,
            request.collectionKey,
            stage="complete",
            status="complete",
            percent=100,
            done=current_status.get("itemCount", 0),
            total=current_status.get("itemCount", 0),
            current_title="Already built for the current embedding model.",
        )
        return IngestResponse(jobId=job.jobId)
    service = IngestService(settings, db, jobs)
    asyncio.create_task(service.ingest_collection(job.jobId, request.collectionKey, request.forceRebuild))
    return IngestResponse(jobId=job.jobId)


@app.get("/api/jobs/{job_id}", response_model=JobStatus)
async def job_status(job_id: str) -> JobStatus:
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@app.websocket("/api/jobs/{job_id}/events")
async def job_events(websocket: WebSocket, job_id: str) -> None:
    await websocket.accept()
    queue = jobs.subscribe(job_id)
    try:
        while True:
            job = await queue.get()
            await websocket.send_json(job.model_dump())
            if job.status in {"complete", "failed"}:
                break
    except WebSocketDisconnect:
        pass
    finally:
        jobs.unsubscribe(job_id, queue)


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    if not has_model_api_key():
        raise HTTPException(status_code=400, detail="Configure both Embedding API and Chat API before chatting.")
    try:
        return await asyncio.to_thread(ChatService(settings, db).answer, request.collectionKey, request.question)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=sanitize_error(exc)) from exc


@app.get("/api/items/{item_key}")
async def item_details(item_key: str) -> dict:
    details = db.item_details(item_key)
    if details is None:
        raise HTTPException(status_code=404, detail="Item not found.")
    return details


if settings.frontend_dist_dir.exists():
    app.mount("/", StaticFiles(directory=settings.frontend_dist_dir, html=True), name="frontend")
