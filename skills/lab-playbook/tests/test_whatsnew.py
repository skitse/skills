import contextlib
import importlib.util
import io
import pathlib
import tempfile
import unittest

SRC = pathlib.Path(__file__).parents[1] / "scripts" / "whatsnew.py"
spec = importlib.util.spec_from_file_location("whatsnew", SRC)
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)

PAGES = {
    "https://claude.dev/llms.txt": "- [A](https://claude.dev/blog/a-post/): 2026 [markdown](https://claude.dev/blog/a-post.md)",
    "https://claude.com/sitemap.xml": "<loc>https://claude.com/resources/articles/b</loc><loc>https://claude.com/pricing</loc>",
    "https://www.anthropic.com/sitemap.xml": "<loc>https://www.anthropic.com/engineering/c</loc>",
    "https://developers.openai.com/blog/llms.txt": "(https://developers.openai.com/blog/d.md)",
    "https://developers.openai.com/cookbook/llms.txt": "(https://developers.openai.com/cookbook/x/e_f.md)",
}


class WhatsNew(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.seen = pathlib.Path(tmp.name) / "data" / "seen.txt"

    def run_(self, *args, get=PAGES.__getitem__):
        self.out = io.StringIO()
        with contextlib.redirect_stdout(self.out):
            return W.main(list(args), get=get, dates=lambda u: "2026-01-02", seen_path=self.seen)

    def test_lists_then_marks(self):
        self.assertEqual(self.run_(), 0)
        self.assertIn("新文章 5 篇", self.out.getvalue())
        self.assertFalse(self.seen.exists())
        self.run_("--mark")
        self.run_()
        self.assertIn("新文章 0 篇", self.out.getvalue())

    def test_failed_source_is_reported_and_not_marked(self):
        def broken(url):
            if "claude.dev" in url:
                raise OSError("断网")
            return PAGES[url]
        self.assertEqual(self.run_("--mark", get=broken), 1)
        self.assertIn("没读到 claude.dev", self.out.getvalue())
        self.run_()
        self.assertIn("claude.dev/blog/a-post/", self.out.getvalue())

    def test_empty_index_counts_as_failure(self):
        self.assertEqual(self.run_(get=lambda u: "<html></html>"), 1)

    def test_page_date(self):
        self.assertEqual(W.page_date("<span>Sep 11, 2026</span>"), "2026-09-11")
        self.assertEqual(W.page_date("<p>September 3, 2026</p>"), "2026-09-03")
        self.assertIsNone(W.page_date("no date"))


if __name__ == "__main__":
    unittest.main()
