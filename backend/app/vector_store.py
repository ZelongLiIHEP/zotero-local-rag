from .config import Settings


class VectorStore:
    def __init__(self, settings: Settings):
        import chromadb

        self.client = chromadb.PersistentClient(path=str(settings.chroma_dir))
        self.collection = self.client.get_or_create_collection(name="zotero_rag_chunks")

    def upsert(self, rows: list[dict], embeddings: list[list[float]]) -> None:
        if not rows:
            return
        self.collection.upsert(
            ids=[row["id"] for row in rows],
            documents=[row["text"] for row in rows],
            embeddings=embeddings,
            metadatas=[
                {
                    "collection_key": row["collection_key"],
                    "item_key": row["item_key"],
                    "attachment_key": row["attachment_key"],
                    "page": row["page"],
                    "chunk_index": row["chunk_index"],
                    "title": row["title"],
                    "year": row.get("year") or 0,
                    "authors": row.get("authors") or "",
                }
                for row in rows
            ],
        )

    def query(self, embedding: list[float], collection_key: str, n_results: int) -> list[dict]:
        result = self.collection.query(
            query_embeddings=[embedding],
            n_results=n_results,
            where={"collection_key": collection_key},
            include=["documents", "metadatas", "distances"],
        )
        rows: list[dict] = []
        for index, metadata in enumerate(result.get("metadatas", [[]])[0]):
            rows.append(
                {
                    "id": result.get("ids", [[]])[0][index],
                    "text": result.get("documents", [[]])[0][index],
                    "metadata": metadata,
                    "distance": result.get("distances", [[]])[0][index],
                }
            )
        return rows

