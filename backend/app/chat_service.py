from .config import Settings
from .database import Database
from .errors import sanitize_error
from .metadata_intent import MetadataIntent, detect_metadata_intent
from .openai_service import OpenAIService
from .schemas import ChatResponse, Citation
from .vector_store import VectorStore
from .zotero_client import zotero_pdf_url


class ChatService:
    def __init__(self, settings: Settings, db: Database):
        self.settings = settings
        self.db = db

    def answer(self, collection_key: str, question: str) -> ChatResponse:
        intent = detect_metadata_intent(question)
        if intent.is_metadata:
            return self._metadata_answer(collection_key, intent)
        return self._rag_answer(collection_key, question)

    def _metadata_answer(self, collection_key: str, intent: MetadataIntent) -> ChatResponse:
        where = ["ic.collection_key = ?"]
        params: list[object] = [collection_key]
        joins = ["JOIN item_collections ic ON ic.item_key = i.item_key"]
        if intent.author:
            joins.append("JOIN creators c ON c.item_key = i.item_key")
            where.append("LOWER(c.full_name) LIKE ?")
            params.append(f"%{intent.author.lower()}%")
        if intent.year and intent.year_op:
            where.append(f"i.year {intent.year_op} ?")
            params.append(intent.year)
        if intent.journal:
            where.append("LOWER(COALESCE(i.publication_title, '')) LIKE ?")
            params.append(f"%{intent.journal.lower()}%")
        sql = f"""
            SELECT DISTINCT i.item_key, i.title, i.year, i.publication_title, i.doi, a.attachment_key
            FROM items i
            {' '.join(joins)}
            LEFT JOIN attachments a ON a.item_key = i.item_key
            WHERE {' AND '.join(where)}
            ORDER BY i.year DESC, i.title ASC
            LIMIT 50
        """
        with self.db.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        if not rows:
            return ChatResponse(answer="没有在已索引的 Zotero 元数据中找到匹配结果。", mode="metadata", citations=[])
        lines = []
        citations = []
        for index, row in enumerate(rows, start=1):
            year = row["year"] or "n.d."
            journal = f" - {row['publication_title']}" if row["publication_title"] else ""
            doi = f" DOI: {row['doi']}" if row["doi"] else ""
            lines.append(f"{index}. {row['title']} ({year}){journal}{doi}")
            url = zotero_pdf_url(row["attachment_key"], None) if row["attachment_key"] else f"zotero://select/library/items/{row['item_key']}"
            citations.append(
                Citation(
                    itemKey=row["item_key"],
                    attachmentKey=row["attachment_key"],
                    title=row["title"],
                    year=row["year"],
                    page=None,
                    url=url,
                )
            )
        return ChatResponse(answer="\n".join(lines), mode="metadata", citations=citations)

    def _rag_answer(self, collection_key: str, question: str) -> ChatResponse:
        openai = OpenAIService(self.settings)
        vectors = VectorStore(self.settings)
        query_embedding = openai.embed_texts([question])[0]
        hits = vectors.query(query_embedding, collection_key, self.settings.rag_top_k)
        if not hits:
            return ChatResponse(answer="这个 collection 还没有可检索的 PDF 文本索引。请先完成构建。", mode="rag", citations=[])

        context_blocks = []
        citations: list[Citation] = []
        seen: set[tuple[str, int]] = set()
        for index, hit in enumerate(hits, start=1):
            metadata = hit["metadata"]
            page = int(metadata["page"])
            context_blocks.append(
                f"[S{index}] {metadata['title']} ({metadata.get('year') or 'n.d.'}), page {page}\n{hit['text']}"
            )
            key = (metadata["attachment_key"], page)
            if key in seen:
                continue
            seen.add(key)
            citations.append(
                Citation(
                    itemKey=metadata["item_key"],
                    attachmentKey=metadata["attachment_key"],
                    title=metadata["title"],
                    year=int(metadata["year"]) if metadata.get("year") else None,
                    page=page,
                    url=zotero_pdf_url(metadata["attachment_key"], page),
                    snippet=hit["text"][:240],
                )
            )
        answer = openai.answer(question, context_blocks)
        return ChatResponse(answer=answer, mode="rag", citations=citations)

