import contextlib, importlib.util, io, json, os, pathlib, tempfile, unittest
spec = importlib.util.spec_from_file_location("tally", pathlib.Path(__file__).parents[1] / "scripts" / "tally.py")
T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)
WORDS = "山河湖海风雨雷电春夏秋冬东西南北金木水火"


def para(i, n=60):
    return "".join(WORDS[(i * 7 + k * (i + 3)) % len(WORDS)] for k in range(n)) + str(i)


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        old = os.getcwd(); os.chdir(t.name); self.addCleanup(os.chdir, old)

    def w(self, name, text): pathlib.Path(name).write_text(text, encoding="utf-8")

    def res(self, rows): self.w("r.jsonl", "\n".join(json.dumps(r, ensure_ascii=False) for r in rows))

    def go(self, *a):
        self.out = io.StringIO()
        with contextlib.redirect_stdout(self.out), contextlib.redirect_stderr(self.out):
            return T.main(list(a))

    def says(self, text): self.assertIn(text, self.out.getvalue())

    def paras(self, n=15):
        self.w("a.md", "\n\n".join(para(i) for i in range(1, n + 1)))
        self.assertEqual(self.go("list", "l.json", "paras", "a.md"), 0)

    def good(self, n=15, size=40): return [{"id": f"p{i}", "out": para(i + 50, size)} for i in range(1, n + 1)]


class Counting(Case):
    def test_kinds(self):
        self.w("a.md", "一\n\n```\nx\n\ny\n```\n\n二")
        self.w("d.csv", "k,v\na,1\nb,2\n"); self.w("j.jsonl", '{"k": "a"}\n{"k": "b"}\n')
        self.assertEqual([i for i, _ in T.count("paras", ["a.md"])], ["p1", "p2", "p3"])
        self.assertEqual([i for i, _ in T.count("rows", ["d.csv"], "k")], ["a", "b"])
        self.assertEqual(len(T.count("rows", ["j.jsonl"])), 2)
        self.assertEqual(len(T.count("files", ["*.*"])), 3)
        self.assertEqual([i for i, _ in T.count("find", ["^b", "."])], ["./d.csv:3"])

    def test_errors(self):
        self.w("e.txt", "\n"); self.w("d.csv", "k\na\na\n")
        self.assertEqual(self.go("list", "l", "lines", "e.txt"), 2)
        self.assertEqual(self.go("list", "l", "files", "none*"), 2)
        self.assertEqual(self.go("list", "l", "rows", "d.csv", "--key", "k"), 2)
        self.assertEqual(self.go("list", "l", "find", "(", "."), 2)

    def test_list_is_not_overwritten(self):
        self.paras(); self.assertEqual(self.go("list", "l.json", "paras", "a.md"), 2)


class Checking(Case):
    def test_all_done(self):
        self.paras(); self.res(self.good()); self.assertEqual(self.go("check", "l.json", "r.jsonl"), 0)

    def test_missing_skip_empty_extra(self):
        self.paras(); r = self.good()
        self.res(r[:-1]); self.assertEqual(self.go("check", "l.json", "r.jsonl"), 1); self.says("没做完 1"); self.says("p15")
        self.res(r[:-1] + [{"id": "p15", "status": "skip"}]); self.go("check", "l.json", "r.jsonl"); self.says("没写原因")
        self.res(r[:-1] + [{"id": "p15", "out": " "}]); self.assertEqual(self.go("check", "l.json", "r.jsonl"), 1); self.says("没有内容")
        self.res(r + [{"id": "p99", "out": "x"}]); self.assertEqual(self.go("check", "l.json", "r.jsonl"), 1); self.says("不在清单上")

    def test_shortened_list_is_caught(self):
        self.paras(); d = json.loads(pathlib.Path("l.json").read_text()); d["items"] = d["items"][:5]
        self.w("l.json", json.dumps(d)); self.res(self.good(5))
        self.assertEqual(self.go("check", "l.json", "r.jsonl"), 1); self.says("少 10 项")

    def test_redo_uses_last(self):
        self.paras(); self.res([{"id": "p1", "status": "fail", "why": "x"}] + self.good())
        self.assertEqual(self.go("check", "l.json", "r.jsonl"), 0)

    def test_find_reports_leftovers(self):
        self.w("c.py", "old()\nok()\nold()\n"); self.go("list", "l.json", "find", "old", "c.py")
        self.w("c.py", "new()\nok()\nold()\n"); self.res([{"id": "c.py:1", "out": "改了"}, {"id": "c.py:3", "out": "改了"}])
        self.assertEqual(self.go("check", "l.json", "r.jsonl"), 0); self.says("还能搜到 1 处")


class Doubts(Case):
    def doubt(self, rows, text):
        self.res(rows); self.assertEqual(self.go("check", "l.json", "r.jsonl"), 1); self.says(text)
        self.assertEqual(self.go("check", "l.json", "r.jsonl", "--seen", "看过了"), 0); self.says("看过了")

    def test_fading(self):
        self.paras(); r = self.good()
        for i, x in enumerate(r[10:]): x["out"] = para(i + 90, 20)
        self.doubt(r, "越往后越短")

    def test_one_thin(self):
        self.paras(); r = self.good(); r[4]["out"] = "略"; self.doubt(r, "明显比别的短：p5")

    def test_template(self):
        self.paras(); r = self.good()
        for i in (1, 5, 9): r[i]["out"] = f"本段「{i}」主要介绍了相关背景和重要意义，内容充实完整，共{i}点，具有一定的参考价值和现实意义。"
        self.doubt(r, "3 项写的是同一句话")

    def test_markup_is_not_a_template(self):
        self.paras(); r = self.good()
        for i in (1, 5, 9): r[i]["out"] = f'<a id="section-number-{i}-anchor-name-here-long"></a>'
        self.res(r); self.go("check", "l.json", "r.jsonl"); self.assertNotIn("同一句话", self.out.getvalue())

    def test_copied(self):
        self.paras(); r = self.good(); r[2]["out"] = para(3); self.doubt(r, "一字不差：p3")

    def test_short_labels_are_fine(self):
        self.w("d.csv", "k\n" + "\n".join(f"x{i}" for i in range(20))); self.go("list", "l.json", "rows", "d.csv")
        self.res([{"id": str(i), "out": "正面"} for i in range(1, 21)]); self.assertEqual(self.go("check", "l.json", "r.jsonl"), 0)


class Reading(Case):
    def setUp(self):
        super().setUp()
        for i in range(6): self.w(f"f{i}.txt", "\n".join(para(i * 40 + k) for k in range(30)))
        self.go("list", "l.json", "files", "f*.txt")

    def rows(self, at):
        out = []
        for i in range(6):
            s = T.squash(pathlib.Path(f"f{i}.txt").read_text()); k = int(len(s) * at(i)); out.append({"id": f"f{i}.txt", "out": para(i + 300), "quote": s[k:k + 20]})
        return out

    def test_quotes(self):
        self.res(self.rows(lambda i: i / 7)); self.assertEqual(self.go("check", "l.json", "r.jsonl", "--quote"), 0)
        r = self.rows(lambda i: i / 7); r[0]["quote"] = "这句话是编出来的，原文没有写过"; del r[1]["quote"]
        self.res(r); self.assertEqual(self.go("check", "l.json", "r.jsonl", "--quote"), 1); self.says("原文里没有"); self.says("没有抄原文")

    def test_only_read_the_start(self):
        self.res(self.rows(lambda i: 0.02)); self.assertEqual(self.go("check", "l.json", "r.jsonl", "--quote"), 1); self.says("都来自开头")


class DrawJoinDocs(Case):
    def test_draw_is_fixed_and_prefers_doubts(self):
        self.paras(); r = self.good(); r[4]["out"] = "略"; self.res(r)
        self.go("draw", "l.json", "r.jsonl", "-n", "3"); a = self.out.getvalue(); self.assertIn("===== p5", a)
        self.go("draw", "l.json", "r.jsonl", "-n", "3"); self.assertEqual(a, self.out.getvalue())

    def test_join(self):
        self.paras(3); r = self.good(3); self.res(r[:2]); self.assertEqual(self.go("join", "l.json", "r.jsonl", "o.md"), 2)
        self.res(r[::-1]); self.assertEqual(self.go("join", "l.json", "r.jsonl", "o.md"), 0)
        self.assertEqual(pathlib.Path("o.md").read_text().split("\n\n")[0], r[0]["out"])

    def test_docs(self):
        a = "# T\n\nIntro 12 items.\n\n## A\n\n- x\n- y\n\n[l](http://a)\n\n## B\n\np1\n\np2\n"
        self.assertEqual(T.compare_docs(a, "# 题\n\n共 12 项。\n\n## 甲\n\n- 一\n- 二\n\n[链](http://a)\n\n## 乙\n\n一\n\n二\n"), [])
        out = "\n".join(T.compare_docs(a, "# 题\n\n有几项。\n\n## 甲\n\n- 一\n\n## 乙\n\n一\n"))
        for t in ("少了数字 12", "列表项 2→1", "链接 1→0", "段落 2→1"): self.assertIn(t, out)
        self.assertIn("小节对不上", T.compare_docs(a, "# 题\n\n12\n")[0])


if __name__ == "__main__":
    unittest.main()
