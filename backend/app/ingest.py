import asyncio
from pathlib import Path

from .chunking import chunk_pages
from .config import Settings, effective_embedding_base_url, effective_embedding_model, embedding_signature
from .errors import sanitize_error
from .database import Database, creator_full_name, parse_year
from .jobs import JobManager
from .openai_service import OpenAIService
from .pdf_text import extract_pdf_pages
from .vector_store import VectorStore
from .zotero_client import ZoteroClient, zotero_pdf_url


class IngestService:
    def __init__(self, settings: Settings, db: Database, jobs: JobManager):
        self.settings = settings
        self.db = db
        self.jobs = jobs

    async def ingest_collection(self, job_id: str, collection_key: str, force_rebuild: bool) -> None:
        warnings: list[str] = []
        try:
            zotero = ZoteroClient(self.settings)
            await zotero.check()
            openai = OpenAIService(self.settings)
            vectors = VectorStore(self.settings)

            await self.jobs.update(job_id, collection_key, stage="zotero", percent=2, warnings=warnings)
            await self._sync_collections(zotero)
            items = await zotero.collection_items_recursive(collection_key)
            if not items:
                await self.jobs.update(
                    job_id,
                    collection_key,
                    stage="zotero",
                    status="failed",
                    percent=100,
                    warnings=warnings,
                    error="The selected Zotero collection has no regular items.",
                )
                return

            total = len(items)
            for item_index, item in enumerate(items, start=1):
                data = item.get("data", {})
                title = data.get("title") or "Untitled"
                self.db.upsert_item(collection_key, item)
                await self.jobs.update(
                    job_id,
                    collection_key,
                    stage="pdf",
                    percent=5 + (item_index - 1) / total * 30,
                    done=item_index - 1,
                    total=total,
                    current_title=title,
                    warnings=warnings,
                )

                attachments = await zotero.pdf_attachments(data["key"])
                if not attachments:
                    warnings.append(f"No PDF attachment found for: {title}")
                    continue

                for attachment in attachments:
                    attachment_info = await asyncio.to_thread(
                        zotero.copy_attachment, attachment, self.settings.upload_dir / collection_key
                    )
                    self.db.upsert_attachment(attachment_info)
                    pages = await asyncio.to_thread(extract_pdf_pages, Path(attachment_info["stored_path"]))
                    raw_chunks = chunk_pages(pages, self.settings.chunk_target_chars, self.settings.chunk_overlap_chars)
                    rows = self._chunk_rows(collection_key, data, attachment_info["attachment_key"], raw_chunks)
                    if not rows:
                        warnings.append(f"No extractable text found in: {title}")
                        continue
                    texts = [row["text"] for row in rows]
                    embeddings = await asyncio.to_thread(openai.embed_texts, texts)
                    self.db.replace_chunks(collection_key, attachment_info["attachment_key"], rows)
                    await asyncio.to_thread(vectors.upsert, rows, embeddings)

                await self.jobs.update(
                    job_id,
                    collection_key,
                    stage="index",
                    percent=35 + item_index / total * 60,
                    done=item_index,
                    total=total,
                    current_title=title,
                    warnings=warnings,
                )

            index_status = self.db.index_status(collection_key, embedding_signature(self.settings))
            self.db.mark_index_built(
                collection_key,
                embedding_signature(self.settings),
                self.settings.embedding_provider_name,
                effective_embedding_base_url(self.settings),
                effective_embedding_model(self.settings),
                total,
                int(index_status.get("chunkCount", 0)),
            )
            await self.jobs.update(
                job_id,
                collection_key,
                stage="complete",
                status="complete",
                percent=100,
                done=total,
                total=total,
                warnings=warnings,
            )
        except Exception as exc:
            await self.jobs.update(
                job_id,
                collection_key,
                stage="failed",
                status="failed",
                percent=100,
                warnings=warnings,
                error=sanitize_error(exc),
            )

    async def _sync_collections(self, zotero: ZoteroClient) -> None:
        for collection in await zotero.collections():
            data = collection.get("data", {})
            self.db.upsert_collection(data["key"], data.get("name") or "Untitled", data.get("parentCollection") if isinstance(data.get("parentCollection"), str) else None)

    def _chunk_rows(self, collection_key: str, item_data: dict, attachment_key: str, chunks: list[dict]) -> list[dict]:
        authors = "; ".join(creator_full_name(creator) for creator in item_data.get("creators", []) if creator_full_name(creator))
        year = parse_year(item_data.get("date"))
        rows = []
        for chunk in chunks:
            chunk_id = f"{collection_key}:{attachment_key}:{chunk['page']}:{chunk['chunk_index']}"
            rows.append(
                {
                    "id": chunk_id,
                    "collection_key": collection_key,
                    "item_key": item_data["key"],
                    "attachment_key": attachment_key,
                    "page": chunk["page"],
                    "chunk_index": chunk["chunk_index"],
                    "text": chunk["text"],
                    "title": item_data.get("title") or "Untitled",
                    "year": year,
                    "authors": authors,
                    "zotero_url": zotero_pdf_url(attachment_key, chunk["page"]),
                }
            )
        return rows

