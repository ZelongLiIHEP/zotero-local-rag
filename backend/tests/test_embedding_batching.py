import unittest
from types import SimpleNamespace

from backend.app.openai_service import OpenAIService


class FakeEmbeddings:
    def __init__(self):
        self.calls = []

    def create(self, *, model, input):
        self.calls.append(list(input))
        data = [SimpleNamespace(embedding=[float(text.replace("text-", ""))]) for text in input]
        return SimpleNamespace(data=data)


class EmbeddingBatchingTests(unittest.TestCase):
    def test_embed_texts_batches_by_configured_limit(self):
        service = OpenAIService.__new__(OpenAIService)
        service.embedding_model = "text-embedding-v4"
        service.settings = SimpleNamespace(embedding_batch_size=20)
        fake_embeddings = FakeEmbeddings()
        service.embedding_client = SimpleNamespace(embeddings=fake_embeddings)

        embeddings = service.embed_texts([f"text-{index}" for index in range(45)])

        self.assertEqual([len(call) for call in fake_embeddings.calls], [20, 20, 5])
        self.assertEqual(embeddings[0], [0.0])
        self.assertEqual(embeddings[-1], [44.0])


if __name__ == "__main__":
    unittest.main()
