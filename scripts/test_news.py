import json
import unittest

import main
import scraper_news as news


class NewsTest(unittest.TestCase):
    def test_junk(self):
        patterns = json.load(open(news.export.CONFIG_PATH, encoding="utf-8"))["news"]["block_title"]
        self.assertTrue(news.is_junk("Node.js 27.0.0-alpha.1", patterns))
        self.assertFalse(news.is_junk("Node.js 26.15.1 (LTS)", patterns))

    def test_clean_and_dedupe(self):
        a = {"title": "A b", "url": "https://x.com/p?utm_source=1", "score": None}
        b = {"title": "A  B!", "url": "https://x.com/p", "score": 200}
        self.assertEqual(news.dedupe([a, b]), [b])
        self.assertEqual(news.clean_url(a["url"]), "https://x.com/p")

    def test_markdown(self):
        md = main.to_markdown({"generated_at": "x", "count": 1, "items": [
            {"title": "[t]", "url": "https://x.com", "source": "S", "published_at": "2026-12-23T00:00:00Z"}]})
        self.assertIn("## 23/12/2026", md)
        self.assertIn(r"\[t\]", md)


if __name__ == "__main__":
    unittest.main()
