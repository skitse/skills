import io, pathlib, sys, tempfile, unittest
from contextlib import redirect_stdout
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import upstream as u


def fake(path):
    if "gone/x" in path:
        raise RuntimeError("HTTP 404")
    if "/compare/" in path:
        n = 0 if "same/x" in path else 3
        return {"total_commits": n, "files": [{"filename": f} for f in ("a.py", "assets/x.md", "SKILL.md")][: n]}
    repo = path.removeprefix("repos/")
    return {"full_name": repo, "default_branch": "main", "archived": False, "license": None}


class T(unittest.TestCase):
    def run_on(self, notes):
        with tempfile.TemporaryDirectory() as d:
            s = pathlib.Path(d) / "demo"; (s / "references").mkdir(parents=True)
            (s / "SKILL.md").write_text("x"); (s / "references/source-notes.md").write_text(notes)
            out = io.StringIO()
            with redirect_stdout(out):
                code = u.main([str(s)], get=fake, today="2026-12-23")
            return code, out.getvalue()

    def test_reads_table_and_prose(self):
        pinned, loose, _ = u.parse("| Jake/replica-skill | 77c9436 | MIT |\n"
                                   "- mengxizhuo/fuckAIGC，V1.0（6d169fe） <https://github.com/mengxizhuo/fuckAIGC>\n"
                                   "- <https://github.com/only/link>\n")
        self.assertEqual(pinned, {"Jake/replica-skill": "77c9436", "mengxizhuo/fuckAIGC": "6d169fe"})
        self.assertEqual(loose, ["only/link"])

    def test_ignores_words_dates_and_url_ids(self):
        self.assertEqual(u.parse("| a/b | 20261223 |")[0], {})
        self.assertEqual(u.parse("看 github.com/a/b 的 defaced\nhttps://x.com/a/b1c2d3e4f5")[0], {})

    def test_hash_before_repo_is_not_its_commit(self):
        self.assertEqual(u.parse("6d169fe，MIT。同名的 86maid/fuck-aigc 只看了一半")[0], {})

    def test_two_pairs_on_one_line(self):
        self.assertEqual(u.parse("a/b 1a2b3c4，c/d 5e6f7a8")[0], {"a/b": "1a2b3c4", "c/d": "5e6f7a8"})

    def test_markdown_link_then_hash(self):
        self.assertEqual(u.parse("- [a/b](https://github.com/a/b)（7d406af，MIT，5★）：每小时")[0], {"a/b": "7d406af"})

    def test_changed_lists_docs_first_without_assets(self):
        code, out = self.run_on("| new/x | 1a2b3c4 |")
        self.assertEqual(code, 1); self.assertLess(out.index("SKILL.md"), out.index("a.py")); self.assertNotIn("assets", out)

    def test_same_is_clean(self):
        self.assertEqual(self.run_on("| same/x | 1a2b3c4 |")[0], 0)

    def test_failure_is_not_clean(self):
        code, out = self.run_on("| gone/x | 1a2b3c4 |")
        self.assertEqual(code, 2); self.assertIn("没查成 1", out)

    def test_due(self):
        self.assertEqual(self.run_on("- 谷歌政策 复查：2026-12-01")[0], 1)
        self.assertEqual(self.run_on("- 谷歌政策 复查：2027-12-01")[0], 0)


if __name__ == "__main__":
    unittest.main()
