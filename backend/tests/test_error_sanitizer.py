import unittest

from backend.app.errors import sanitize_error


class ErrorSanitizerTests(unittest.TestCase):
    def test_redacts_openai_style_key(self):
        text = sanitize_error("Incorrect API key provided: " + "s" + "k-1234567890abcdef")
        self.assertNotIn("1234567890abcdef", text)
        self.assertIn("sk-***", text)


if __name__ == "__main__":
    unittest.main()
