from pydantic import BaseModel, Field


class CollectionNode(BaseModel):
    key: str
    name: str
    parent_key: str | None = None
    children: list["CollectionNode"] = Field(default_factory=list)


class IngestRequest(BaseModel):
    collectionKey: str
    forceRebuild: bool = False


class IngestResponse(BaseModel):
    jobId: str


class JobStatus(BaseModel):
    jobId: str
    collectionKey: str
    stage: str
    status: str
    percent: float
    done: int
    total: int
    currentTitle: str | None = None
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None


class ChatRequest(BaseModel):
    collectionKey: str
    question: str
    conversationId: str | None = None


class Citation(BaseModel):
    itemKey: str
    attachmentKey: str | None = None
    title: str
    year: int | None = None
    page: int | None = None
    url: str
    snippet: str | None = None


class ChatResponse(BaseModel):
    answer: str
    mode: str
    citations: list[Citation] = Field(default_factory=list)

