"""Offline tests: NewsAPI and Groq are replaced with fakes, so no keys are needed.

Run:  python -m unittest discover -s tests -t .
"""
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from newsapi.newsapi_exception import NewsAPIException  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

import langchain_config as lc  # noqa: E402
import utils  # noqa: E402

ARTICLES = [
    {"title": "Chip demand rises", "description": "Orders grew.", "source": {"name": "A News"},
     "publishedAt": "2026-12-16T10:00:00Z", "url": "https://example.com/1"},
    {"title": "Supply risk", "description": None, "source": {"name": "B News"},
     "publishedAt": "2026-12-15T10:00:00Z", "url": "https://example.com/2"},
]
KEYS = {"GROQ_API_KEY": "test-key", "NEWS_API_KEY": "test-key", "APP_USERS": ""}


class RateLimitError(Exception):
    pass


class LogicTests(unittest.TestCase):
    def test_article_formatting_handles_missing_fields(self):
        text = lc.summarize_articles([{}])
        self.assertIn("Description unavailable", text)
        self.assertIn("Unknown source", text)

    def test_prompt_has_query_and_articles(self):
        text = lc.prompt.format(query="EV", summaries="Article 1")
        self.assertIn("EV", text)
        self.assertIn("Article 1", text)

    def test_missing_key(self):
        with mock.patch.dict(os.environ, {"NEWS_API_KEY": "your-newsapi-key"}):
            with self.assertRaises(lc.ConfigurationError):
                lc.get_news_articles("chips")

    def test_invalid_key_and_network_failure(self):
        bad = NewsAPIException({"status": "error", "code": "apiKeyInvalid", "message": "x"})
        for failure, expected in ((bad, "Invalid NewsAPI key"), (OSError(), "internet")):
            with mock.patch.dict(os.environ, KEYS), mock.patch.object(lc, "newsapi_client") as client:
                client.return_value.get_everything.side_effect = failure
                with self.assertRaisesRegex(lc.NewsAPIError, expected):
                    lc.get_news_articles("chips")

    def test_error_messages(self):
        self.assertIn("rate limit", lc.friendly_error(RateLimitError()))

    def test_periods_cover_range_without_gaps(self):
        periods = lc.split_periods(date(2026, 12, 1), date(2026, 12, 10), 4)
        self.assertEqual(sum((b - a).days + 1 for a, b in periods), 10)
        self.assertEqual(len(lc.split_periods(date(2026, 12, 1), date(2026, 12, 1), 4)), 1)

    def test_sentiment_parsing(self):
        rows = lc.parse_sentiment('```json\n[{"article":1,"sentiment":"positive","reason":"r"}]\n```', 2)
        self.assertEqual([r["sentiment"] for r in rows], ["Positive", "Unclear"])
        self.assertEqual(lc.parse_sentiment("nonsense", 1)[0]["sentiment"], "Unclear")

    def test_login_and_exports(self):
        users = utils.parse_users("a:pw1, b:pw2")
        self.assertTrue(utils.check_login(users, "b", "pw2"))
        self.assertFalse(utils.check_login(users, "a", "pw2"))
        self.assertIn(b"'=cmd", utils.articles_to_csv([{"title": "=cmd"}]))
        self.assertIsNone(utils.safe_url("javascript:alert(1)"))
        self.assertEqual(utils.strip_images("a ![x](http://e/p.png)b"), "a b")


class ScreenTests(unittest.TestCase):
    """Drive the real Streamlit page."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patches = [
            mock.patch.dict(os.environ, KEYS),
            mock.patch.object(utils, "SAVED_FILE", Path(folder.name) / "saved.json"),
            mock.patch.object(lc, "list_models", lambda: list(lc.FALLBACK_MODELS)),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def app(self):
        return AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    @staticmethod
    def click(at, label):
        next(b for b in at.button if b.label == label).click()
        return at.run()

    @staticmethod
    def type(at, label, value):
        next(t for t in at.text_input if t.label == label).input(value)

    def test_empty_query(self):
        at = self.click(self.app(), "Get News")
        self.assertIn("Please enter a research query.", [w.value for w in at.warning])

    def test_no_results(self):
        at = self.app()
        self.type(at, "Research Query", "zzzz")
        with mock.patch.object(lc, "get_news_articles", return_value=[]):
            self.click(at, "Get News")
        self.assertTrue(any("No relevant news" in w.value for w in at.warning))

    def test_search_filter_sentiment_and_saved_query(self):
        rows = [{"sentiment": "Positive", "reason": "growth"}, {"sentiment": "Negative", "reason": "risk"}]
        at = self.app()
        self.type(at, "Research Query", "Semiconductor industry")
        with mock.patch.object(lc, "get_news_articles", return_value=ARTICLES), \
                mock.patch.object(lc, "build_research_summary", return_value="SUMMARY TEXT"), \
                mock.patch.object(lc, "analyze_sentiment", return_value=rows):
            self.click(at, "Get News")
            self.click(at, "Analyze sentiment")
            source = next(m for m in at.multiselect if m.label == "Filter by source")
            source.select("A News").run()
        self.assertFalse(at.exception)
        self.assertIn("SUMMARY TEXT", [m.value for m in at.markdown])  # survives reruns
        self.assertEqual({m.label: m.value for m in at.metric}["Negative"], "1")
        self.assertIn("Semiconductor industry", [b.label for b in at.button])

    def test_summary_failure_still_shows_articles(self):
        at = self.app()
        self.type(at, "Research Query", "chips")
        with mock.patch.object(lc, "get_news_articles", return_value=ARTICLES), \
                mock.patch.object(lc, "build_research_summary", side_effect=RateLimitError()):
            self.click(at, "Get News")
        self.assertTrue(any("rate limit" in e.value for e in at.error))
        self.assertTrue(any("Chip demand rises" in m.value for m in at.markdown))

    def test_company_history_and_insights(self):
        at = self.app()
        self.type(at, "Company name", "Reliance Industries")
        self.type(at, "Topic or company", "chips")
        self.type(at, "Query", "EV market")
        with mock.patch.object(lc, "get_news_articles", return_value=ARTICLES), \
                mock.patch.object(lc, "build_company_brief", return_value="BRIEF"), \
                mock.patch.object(lc, "search_news", return_value=(ARTICLES, 42)), \
                mock.patch.object(lc, "build_history_analysis", return_value="TIMELINE"), \
                mock.patch.object(lc, "get_research_insights", return_value="IDEAS"):
            for label in ("Research Company", "Analyze History", "Get Research Insights"):
                self.click(at, label)
        self.assertFalse(at.exception)
        shown = [m.value for m in at.markdown]
        for text in ("BRIEF", "TIMELINE", "IDEAS"):
            self.assertIn(text, shown)

    def test_login_required(self):
        with mock.patch.dict(os.environ, {"APP_USERS": "analyst:secret"}):
            at = self.app()
            self.assertNotIn("Get News", [b.label for b in at.button])
            self.type(at, "Username", "analyst")
            self.type(at, "Password", "secret")
            self.click(at, "Log in")
            self.assertIn("Get News", [b.label for b in at.button])


if __name__ == "__main__":
    unittest.main()
