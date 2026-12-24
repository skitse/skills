"""登记、笔记、手册三处要对得上：一篇都不能少，链接都要通。"""
import contextlib
import importlib.util
import io
import pathlib
import re
import tempfile
import unittest

ROOT = pathlib.Path(__file__).parents[1]
REF = ROOT / "references"
spec = importlib.util.spec_from_file_location("originals", ROOT / "scripts" / "originals.py")
O = importlib.util.module_from_spec(spec)
spec.loader.exec_module(O)

SECTIONS = ["**一句话**", "## 他们遇到了什么问题", "## 他们怎么做的", "## 照着做", "## 例子和数字", "## 原文没说或说得保留的"]


def read(name):
    return (REF / name).read_text(encoding="utf-8")


class References(unittest.TestCase):
    known = O.articles(read("articles.md"))

    def test_every_row_is_parsed(self):
        rows = re.findall(r"^\| \[?[CO]\d+", read("articles.md"), re.M)
        self.assertGreater(len(rows), 30)
        self.assertEqual(len(rows), len(self.known))

    def test_one_full_note_per_article(self):
        notes = {p.stem for p in (REF / "notes").glob("*.md")}
        self.assertEqual(notes, set(self.known))
        for i, (_, _, url) in self.known.items():
            text = read(f"notes/{i}.md")
            for s in SECTIONS:
                self.assertIn(s, text, i)
            self.assertIn(url, text, i)
            self.assertGreater(len(re.findall(r"[\u4e00-\u9fff]", text)), 1000, i)

    def test_every_article_is_used(self):
        used = set(re.findall(r"notes/([CO]\d+)\.md", read("playbook.md") + read("superseded.md")))
        self.assertEqual(used, set(self.known))

    def test_links_resolve(self):
        for f in REF.rglob("*.md"):
            text = f.read_text(encoding="utf-8")
            for label, link in re.findall(r"\[([^\]]+)\]\(((?!https?:)[^)]+)\)", text):
                path, _, anchor = link.partition("#")
                if path:
                    self.assertTrue((f.parent / path).exists(), f"{f.name}: {link}")
                    if re.fullmatch(r"[CO]\d+", label):
                        self.assertEqual(pathlib.Path(path).stem, label)
                else:
                    heads = [h.lower().replace(" ", "-") for h in re.findall(r"^#+ (.+)$", text, re.M)]
                    self.assertIn(anchor, heads, f.name)


class Originals(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        (self.root / "references").mkdir()
        (self.root / "references" / "articles.md").write_text(
            "| [C1](notes/C1.md) | 2026 | [A](https://claude.dev/blog/a/) | x |\n"
            "| O2 | 2026 | [B](https://example.com/b) | x |\n", encoding="utf-8")

    def run_(self, *args, get):
        self.out = io.StringIO()
        with contextlib.redirect_stdout(self.out):
            return O.main(list(args), get=get, root=self.root)

    def test_prefers_markdown_falls_back_to_html(self):
        def get(url):
            if url == "https://claude.dev/blog/a.md":
                return "text/markdown", "# A\n" + "x" * 2000
            return "text/html", "<nav>menu</nav><article><h2>T</h2><p>" + "y" * 2000 + "</p></article>"
        self.assertEqual(self.run_(get=get), 0)
        self.assertIn("# A", (self.root / "originals/C1.md").read_text())
        b = (self.root / "originals/O2.md").read_text()
        self.assertIn("## T", b)
        self.assertNotIn("menu", b)

    def test_empty_page_is_a_failure(self):
        self.assertEqual(self.run_("O2", get=lambda u: ("text/html", "<p>loading</p>")), 1)
        self.assertFalse((self.root / "originals/O2.md").exists())

    def test_unknown_id(self):
        self.assertEqual(self.run_("C9", get=None), 1)


if __name__ == "__main__":
    unittest.main()
