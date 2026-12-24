import contextlib
import hashlib
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest

SRC = pathlib.Path(__file__).parents[1] / "scripts" / "ledger.py"
spec = importlib.util.spec_from_file_location("ledger", SRC)
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = pathlib.Path(self.tmp.name)
        self.path = str(self.dir / "ledger.json")
        self.run_("init", "--product", "P", "--site", "a=https://a.test", "--site", "b=https://b.test")
        d = self.read()
        for s in d["sites"]:
            s["surfaces"][0]["status"] = "read"
            (self.dir / "sites").mkdir(exist_ok=True)
            (self.dir / "sites" / f"{s['id']}.md").write_text("记录")
        d["sites"][0]["surfaces"].append({"url": "https://help.a.test", "status": "read"})
        d["sites"][1]["focus"] = "退款流程"
        for k in d["areas"]:
            d["areas"][k]["na"] = "" if k == "core" else "测试里不需要"
        d["features"] = [self.feature("F001", "could"), self.feature("F002", "must")]
        (self.dir / "pages.json").write_text('{"pages": [{"ref": "https://a.test"}]}')
        self.counted()
        self.checked()
        self.scope("merge", [])
        self.write(d)

    def scope(self, mode, picked, **rows):
        (self.dir / "scope.json").write_text(json.dumps({"mode": mode, "picked": picked, "answer": "就这些"}))
        (self.dir / "scope").mkdir(exist_ok=True)
        for k, items in rows.items():
            (self.dir / "scope" / f"{k}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in items))

    def checked(self, **kw):
        r = {"pages": hashlib.sha1((self.dir / "pages.json").read_bytes()).hexdigest(), "count": 1, "open": 0, "unfinished": 0, "accepted": {}, "widths": [1440, 390]}
        (self.dir / "pagecheck.json").write_text(json.dumps({**r, **kw}))

    def sha(self, name):
        return hashlib.sha1((self.dir / name).read_bytes()).hexdigest()

    def counted(self, **kw):
        (self.dir / "parts.jsonl").write_text('{"id": "x"}\n')
        (self.dir / "front.jsonl").write_text('{"id": "x", "out": "y"}\n')
        (self.dir / "parts.json").write_text(json.dumps({"pages": self.sha("pages.json"), "parts": self.sha("parts.jsonl"), "total": 9}))
        b = {"parts": self.sha("parts.jsonl"), "results": self.sha("front.jsonl"), "total": 9, "open": 0, "unfinished": 0, "skipped": [], "told": [], "accepted": {}, "widths": [390]}
        (self.dir / "built.json").write_text(json.dumps({**b, **kw}))

    def feature(self, i, priority):
        return {"id": i, "area": "core", "feature": "做一件事", "priority": priority,
                "seen": {"a": "yes", "b": "unknown"}, "evidence": ["https://a.test/help"],
                "ours": "这样做", "why": "更快", "steps": ["打开", "看到结果"], "status": "todo"}

    def run_(self, cmd, *args):
        self.out, self.err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(self.out), contextlib.redirect_stderr(self.err):
            return L.main([cmd, self.path, *args])

    def read(self):
        return json.loads(pathlib.Path(self.path).read_text(encoding="utf-8"))

    def write(self, d):
        pathlib.Path(self.path).write_text(json.dumps(d), encoding="utf-8")

    def edit(self, fn):
        d = self.read()
        fn(d)
        self.write(d)

    def finish(self, i):
        (self.dir / "p.txt").write_text("看到结果")
        self.assertEqual(self.run_("mark", i, "built", "--by", "做的"), 0)
        self.assertEqual(self.run_("mark", i, "pass", "--by", "验的", "--proof", "p.txt"), 0)

    def test_full_path(self):
        self.assertEqual(self.run_("check", "--stage", "plan"), 0)
        self.assertEqual(self.run_("freeze", "--approved", "可以"), 0)
        self.assertEqual(self.run_("check", "--stage", "done"), 1)
        self.finish("F001")
        self.assertEqual(self.run_("check", "--stage", "done"), 1)
        self.finish("F002")
        self.assertEqual(self.run_("check", "--stage", "done"), 0)

    def test_plan_catches_gaps(self):
        cases = {
            "没有功能，也没写": lambda d: d["areas"]["support"].update(na=""),
            "还没看": lambda d: d["sites"][0]["surfaces"].append({"url": "https://help.a.test"}),
            "没写原因": lambda d: d["sites"][0]["surfaces"][0].update(status="out"),
            "没写站点 b": lambda d: d["features"][0]["seen"].pop("b"),
            "没有证据链接": lambda d: d["features"][0].update(evidence=[]),
            "没写验收步骤": lambda d: d["features"][0].update(steps=[" "]),
            "没有一家标 deep": lambda d: d["sites"][0].update(depth="ref", focus="首页"),
            "没写 focus": lambda d: d["sites"][1].update(focus=""),
            "只列了一个入口": lambda d: d["sites"][0]["surfaces"].pop(),
            "没有拆解记录": lambda d: d["sites"][0].update(id="c") or [f["seen"].update(c="yes") for f in d["features"]],
            "core 不能空着": lambda d: d["areas"]["core"].update(na="不需要") or [f.update(area="support") for f in d["features"]],
            "既不是网址": lambda d: d["features"][0].update(evidence=["x"]),
            "没写为什么": lambda d: d["features"][0].update(why=""),
        }
        good = self.read()
        for text, fn in cases.items():
            with self.subTest(text):
                self.write(good)
                self.edit(fn)
                self.assertEqual(self.run_("check", "--stage", "plan"), 1)
                self.assertIn(text, self.out.getvalue())
                self.assertEqual(self.run_("freeze", "--approved", "可以"), 2)

    def test_options_fit_the_question_dialog(self):
        self.assertLessEqual(len(L.SCOPE), 4)
        self.assertTrue(all(2 <= len(g) <= 4 for g in L.SCOPE.values()))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(L.main(["options"]), 0)
        self.assertIn("motion", out.getvalue())

    def test_scope_must_be_asked_and_itemised(self):
        def plan():
            return self.run_("check", "--stage", "plan"), self.out.getvalue()
        (self.dir / "scope.json").unlink()
        self.assertIn("还没让用户勾选", plan()[1])
        self.scope("full", [])
        self.assertIn("一项都没勾", plan()[1])
        self.scope("full", ["pages", "motion"])
        self.assertIn("一条都没列", plan()[1])
        self.scope("full", ["motion"], motion=[{"what": "首屏标题逐字出现"}])
        self.assertIn("where", plan()[1])
        self.scope("full", ["motion", "nope"], motion=[{"what": "a", "where": "https://a.test"}])
        self.assertIn("不认识的项", plan()[1])
        self.scope("full", ["pages", "motion"], motion=[{"what": "a", "where": "https://a.test"}])
        code, text = plan()
        self.assertEqual(code, 0)
        self.assertIn("motion 1 条", text)
        self.assertIn("没勾的 14 项", text)

    def test_scope_is_locked_and_needs_proof(self):
        a, b = ({"what": w, "where": "https://a.test"} for w in ("淡入", "视差"))
        self.scope("full", ["motion"], motion=[a, b])
        self.assertEqual(self.run_("freeze", "--approved", "可以"), 0)
        self.finish("F001")
        self.finish("F002")
        self.run_("check", "--stage", "done")
        self.assertIn("淡入：没有证据文件", self.out.getvalue())
        ok = {"proof": "p.txt", "by": "做的", "verified_by": "验的"}
        self.scope("full", ["motion"], motion=[{**a, **ok}, {**b, **ok, "verified_by": "做的"}])
        self.run_("check", "--stage", "done")
        self.assertIn("不能是同一个", self.out.getvalue())
        self.scope("full", ["motion"], motion=[{**a, **ok}])
        self.run_("check", "--stage", "done")
        self.assertIn("锁定后少了 1 条（视差）", self.out.getvalue())
        self.scope("full", [])
        self.run_("check", "--stage", "done")
        self.assertIn("锁定后被去掉了", self.out.getvalue())
        self.scope("full", ["motion"], motion=[{**a, **ok}, {**b, "skip": True}])
        self.run_("check", "--stage", "done")
        self.assertIn("没有用户同意的原话", self.out.getvalue())
        self.scope("full", ["motion"], motion=[{**a, **ok}, {**b, "skip": True, "approved": "不要视差"}])
        self.assertEqual(self.run_("check", "--stage", "done"), 0)
        self.assertEqual(self.run_("report"), 0)
        self.assertIn("1/2 条验过", self.out.getvalue())

    def test_first_freeze_needs_user_words(self):
        self.assertEqual(self.run_("freeze"), 2)
        self.assertEqual(self.run_("freeze", "--approved", "就按这个做"), 0)
        self.run_("report")
        self.assertIn("就按这个做", self.out.getvalue())

    def test_thin_plan_is_shown(self):
        self.edit(lambda d: d["features"].pop())
        (self.dir / "pages.json").write_text('{"pages": [{}], "skip": [{"ref": "/blog", "why": "不做博客"}]}')
        self.counted()
        self.assertEqual(self.run_("check", "--stage", "plan"), 0)
        out = self.out.getvalue()
        for text in ("15 个业务块整块不做", "可能还没拆开：core", "不到三步", "b 一条都没用上", "照着做的页面 1 个；不做 /blog（不做博客）"):
            self.assertIn(text, out)

    def test_front_end_gate(self):
        self.run_("freeze", "--approved", "可以")
        self.finish("F001"); self.finish("F002")
        self.assertEqual(self.run_("check", "--stage", "done"), 0)
        for kw, text in (({"open": 3}, "3 处差异"), ({"unfinished": 1}, "1 页没查完"), ({"widths": [1440]}, "手机宽度")):
            self.checked(**kw)
            self.assertEqual(self.run_("check", "--stage", "done"), 1)
            self.assertIn(text, self.out.getvalue())
        self.checked()
        self.counted(open=4)
        self.assertEqual(self.run_("check", "--stage", "done"), 1)
        self.assertIn("该做 9 项，还有 4 处", self.out.getvalue())
        self.counted()
        with open(self.dir / "front.jsonl", "a") as f:
            f.write("\n")
        self.assertEqual(self.run_("check", "--stage", "done"), 1)
        self.assertIn("记录又改了", self.out.getvalue())
        (self.dir / "built.json").unlink()
        self.assertEqual(self.run_("check", "--stage", "done"), 1)
        self.assertIn("没数过成品", self.out.getvalue())
        (self.dir / "pages.json").write_text('{"pages": []}')
        self.assertEqual(self.run_("check", "--stage", "plan"), 1)
        self.assertIn("一个页面都没有", self.out.getvalue())
        (self.dir / "pages.json").write_text('{"pages": [{}]}')
        self.assertEqual(self.run_("check", "--stage", "plan"), 1)
        self.assertIn("还没数", self.out.getvalue())
        self.counted()
        self.run_("check", "--stage", "done")
        self.assertIn("又改了", self.out.getvalue())
        (self.dir / "pages.json").unlink()
        self.assertEqual(self.run_("check", "--stage", "plan"), 1)
        self.edit(lambda d: d.update(pages_na="纯接口产品"))
        self.assertEqual(self.run_("check", "--stage", "done"), 0)

    def test_lock_catches_delete_change_add(self):
        self.run_("freeze", "--approved", "可以")
        good = self.read()
        cases = {
            "被删掉": lambda d: d["features"].pop(),
            "改了要求": lambda d: d["features"][0].update(steps=["随便看看"]),
            "新加的": lambda d: d["features"].append(self.feature("F003", "must")),
        }
        for text, fn in cases.items():
            with self.subTest(text):
                self.write(good)
                self.edit(fn)
                self.assertEqual(self.run_("check", "--stage", "done"), 1)
                self.assertIn(text, self.out.getvalue())

    def test_amend_is_recorded_and_reopens(self):
        self.run_("freeze", "--approved", "可以")
        self.finish("F001")
        self.edit(lambda d: d["features"][0].update(ours="换个做法"))
        self.assertEqual(self.run_("freeze", "--approved", "可以"), 2)
        self.assertEqual(self.run_("freeze", "--amend", "用户说换做法"), 0)
        self.assertEqual(self.read()["features"][0]["status"], "built")
        self.run_("report")
        self.assertIn("用户说换做法", self.out.getvalue())

    def test_mark_rules(self):
        self.assertEqual(self.run_("mark", "F001", "built", "--by", "x"), 2)  # 没锁定
        self.run_("freeze", "--approved", "可以")
        (self.dir / "p.txt").write_text("x")
        (self.dir / "empty.txt").write_text("")
        self.assertEqual(self.run_("mark", "F001", "pass", "--by", "y", "--proof", "p.txt"), 2)
        self.run_("mark", "F001", "built", "--by", "x")
        self.assertEqual(self.run_("mark", "F001", "pass", "--by", "x", "--proof", "p.txt"), 2)
        self.assertEqual(self.run_("mark", "F001", "pass", "--by", "y", "--proof", "no.txt"), 2)
        self.assertEqual(self.run_("mark", "F001", "pass", "--by", "y", "--proof", "empty.txt"), 2)
        self.assertEqual(self.run_("mark", "F001", "skip", "--note", "太难"), 2)
        self.assertEqual(self.run_("mark", "F001", "fail", "--by", "y", "--note", "点了没反应"), 0)
        self.assertEqual(self.read()["features"][0]["status"], "todo")

    def test_hand_edited_pass_is_caught(self):
        self.run_("freeze", "--approved", "可以")
        self.edit(lambda d: [f.update(status="pass") for f in d["features"]])
        self.assertEqual(self.run_("check", "--stage", "done"), 1)
        self.run_("report")
        self.assertIn("0/2", self.out.getvalue())

    def test_skip_counts_against_total(self):
        self.run_("freeze", "--approved", "可以")
        self.finish("F002")
        self.run_("mark", "F001", "skip", "--note", "没牌照", "--approved", "这个先不做")
        self.assertEqual(self.run_("check", "--stage", "done"), 0)
        self.run_("report")
        self.assertIn("1/2", self.out.getvalue())
        self.assertIn("这个先不做", self.out.getvalue())

    def test_next_prefers_must(self):
        self.run_("next")
        self.assertIn("F002", self.out.getvalue())

    def test_bad_input(self):
        self.assertEqual(self.run_("init"), 2)
        self.edit(lambda d: d["features"].append(self.feature("F001", "must")))
        self.assertEqual(self.run_("check", "--stage", "plan"), 2)
        pathlib.Path(self.path).write_text("{")
        self.assertEqual(self.run_("report"), 2)


if __name__ == "__main__":
    unittest.main()
