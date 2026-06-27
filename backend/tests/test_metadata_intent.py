import unittest

from backend.app.metadata_intent import detect_metadata_intent


class MetadataIntentTests(unittest.TestCase):
    def test_chinese_author_after_year(self):
        intent = detect_metadata_intent("\u5f20\u4e092015\u5e74\u4e4b\u540e\u53c2\u4e0e\u53d1\u8868\u7684\u6587\u7ae0\u6709\u54ea\u4e9b\uff1f")
        self.assertTrue(intent.is_metadata)
        self.assertEqual(intent.author, "\u5f20\u4e09")
        self.assertEqual(intent.year, 2015)
        self.assertEqual(intent.year_op, ">")

    def test_chinese_since_year_is_inclusive(self):
        intent = detect_metadata_intent("\u5217\u51fa\u4f5c\u8005 Li 2015\u5e74\u4ee5\u6765\u53d1\u8868\u7684\u8bba\u6587")
        self.assertTrue(intent.is_metadata)
        self.assertEqual(intent.author, "Li")
        self.assertEqual(intent.year, 2015)
        self.assertEqual(intent.year_op, ">=")

    def test_english_author_after_year(self):
        intent = detect_metadata_intent("Which papers did author Li publish after 2015?")
        self.assertTrue(intent.is_metadata)
        self.assertEqual(intent.author, "Li")
        self.assertEqual(intent.year, 2015)
        self.assertEqual(intent.year_op, ">")

    def test_content_question_is_not_metadata(self):
        intent = detect_metadata_intent("\u8fd9\u4e9b\u8bba\u6587\u5982\u4f55\u89e3\u91ca\u5177\u8eab\u8ba4\u77e5\u4e2d\u7684\u52a8\u4f5c\u8868\u5f81\uff1f")
        self.assertFalse(intent.is_metadata)


if __name__ == "__main__":
    unittest.main()
