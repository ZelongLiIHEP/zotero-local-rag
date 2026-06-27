from collections.abc import Iterable

from .config import (
    Settings,
    effective_chat_api_key,
    effective_chat_base_url,
    effective_chat_model,
    effective_embedding_api_key,
    effective_embedding_base_url,
    effective_embedding_model,
)


class OpenAIService:
    def __init__(self, settings: Settings):
        from openai import OpenAI

        self.settings = settings
        self.embedding_model = effective_embedding_model(settings)
        self.chat_model = effective_chat_model(settings)

        embedding_api_key = effective_embedding_api_key(settings)
        chat_api_key = effective_chat_api_key(settings)
        if not embedding_api_key:
            raise RuntimeError("Embedding API key is missing. Configure EMBEDDING_API_KEY or OPENAI_API_KEY.")
        if not chat_api_key:
            raise RuntimeError("Chat API key is missing. Configure CHAT_API_KEY or OPENAI_API_KEY.")
        if not self.embedding_model:
            raise RuntimeError("Embedding model is missing. Configure EMBEDDING_MODEL or OPENAI_EMBEDDING_MODEL.")
        if not self.chat_model:
            raise RuntimeError("Chat model is missing. Configure CHAT_MODEL or OPENAI_CHAT_MODEL.")

        embedding_kwargs = {"api_key": embedding_api_key}
        embedding_base_url = effective_embedding_base_url(settings).strip()
        if embedding_base_url:
            embedding_kwargs["base_url"] = embedding_base_url

        chat_kwargs = {"api_key": chat_api_key}
        chat_base_url = effective_chat_base_url(settings).strip()
        if chat_base_url:
            chat_kwargs["base_url"] = chat_base_url

        self.embedding_client = OpenAI(**embedding_kwargs)
        self.chat_client = OpenAI(**chat_kwargs)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        embeddings: list[list[float]] = []
        batch_size = max(1, int(self.settings.embedding_batch_size))
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            response = self.embedding_client.embeddings.create(model=self.embedding_model, input=batch)
            embeddings.extend(item.embedding for item in response.data)
        return embeddings

    def answer(self, question: str, context_blocks: Iterable[str]) -> str:
        context = "\n\n".join(context_blocks)
        system = (
            "You answer questions about a small Zotero literature collection. "
            "Use only the supplied context. Cite sources using the provided source labels like [S1]. "
            "If the answer is not in the context, say so clearly."
        )
        user = f"Question:\n{question}\n\nContext:\n{context}"
        response = self.chat_client.chat.completions.create(
            model=self.chat_model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return (response.choices[0].message.content or "").strip()
