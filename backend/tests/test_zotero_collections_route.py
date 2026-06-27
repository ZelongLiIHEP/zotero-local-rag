import unittest

from backend.app import main


class FakeZoteroClient:
    def __init__(self, settings):
        self.settings = settings

    async def collections(self):
        return [
            {"key": "ROOT", "data": {"key": "ROOT", "name": "Root", "parentCollection": False}},
            {"key": "CHILD", "data": {"key": "CHILD", "name": "Child", "parentCollection": "ROOT"}},
        ]


class ZoteroCollectionsRouteTests(unittest.IsolatedAsyncioTestCase):
    async def test_route_does_not_require_async_context_manager(self):
        original = main.ZoteroClient
        main.ZoteroClient = FakeZoteroClient
        try:
            result = await main.zotero_collections()
        finally:
            main.ZoteroClient = original

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].key, "ROOT")
        self.assertEqual(result[0].children[0].key, "CHILD")


if __name__ == "__main__":
    unittest.main()
