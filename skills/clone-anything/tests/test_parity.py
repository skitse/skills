import contextlib, importlib.util, io, json, os, pathlib, sys, tempfile, unittest

s = importlib.util.spec_from_file_location("parity", pathlib.Path(__file__).parents[1] / "scripts" / "parity.py")
P = importlib.util.module_from_spec(s); s.loader.exec_module(P)
UP = "import sys\nt=sys.stdin.read()\nif not t: sys.exit(3)\nprint(t.upper())\n"


class T(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        old = os.getcwd(); os.chdir(t.name); self.addCleanup(os.chdir, old); os.mkdir("w"); self.w("o.py", UP)

    def w(self, n, x): pathlib.Path(n).write_text(x, encoding="utf-8")

    def cases(self, *c): self.w("w/c.jsonl", "\n".join(json.dumps({"id": str(i), "area": "a", "kind": "normal", **x}) for i, x in enumerate(c)))

    def go(self, *a):
        self.o = io.StringIO()
        with contextlib.redirect_stdout(self.o), contextlib.redirect_stderr(self.o): return P.main(list(a))

    def run_(self, clone, *extra, orig="o.py"):
        self.w("k.py", clone); return self.go("run", "w/c.jsonl", "--original", f"{sys.executable} {orig}", "--clone", f"{sys.executable} k.py", *extra)

    def test_same_and_different(self):
        self.cases({"stdin": "x"}, {"stdin": "", "kind": "error"})
        self.assertEqual(self.run_("# 换个写法\n" + UP), 0, self.o.getvalue())
        self.assertEqual(self.run_("import sys\nprint(sys.stdin.read().upper())"), 1); self.assertIn("出错：原件 True，成品 False", self.o.getvalue())
        self.assertEqual(self.run_("print('X')"), 1)

    def test_empty_shell_is_caught(self):
        self.cases({"stdin": "x"}); self.w("q.py", "pass")
        self.assertEqual(self.run_("pass # 空壳", orig="q.py"), 1); self.assertIn("废题 1", self.o.getvalue())

    def test_unstable_original_never_counts(self):
        self.cases({}); self.w("r.py", "import os\nprint(os.urandom(8).hex())")
        self.assertEqual(self.run_("print(1)", orig="r.py"), 1); self.assertIn("原件不稳定 1", self.o.getvalue())
        self.assertEqual(self.run_("print('ff')", "--ignore", "[0-9a-f]+", orig="r.py"), 0); self.assertIn("抹掉了", self.o.getvalue())

    def test_written_files_and_timeout(self):
        self.cases({}); self.w("f.py", "open('out','w').write('1')")
        self.assertEqual(self.run_("open('out','w').write('2')", orig="f.py"), 1); self.assertIn("out", self.o.getvalue())
        self.cases({"stdin": "x"}); self.assertEqual(self.run_("import time\ntime.sleep(9)", "--timeout", "1"), 1); self.assertIn("超时", self.o.getvalue())

    def test_check(self):
        self.cases({}, {"kind": "edge"}, {"kind": "error"}); self.assertEqual(self.go("check", "w/c.jsonl"), 0)
        self.w("areas.txt", "a\nb\n"); self.assertEqual(self.go("check", "w/c.jsonl", "--areas", "areas.txt"), 1); self.assertIn("b：缺", self.o.getvalue())

    def test_split_keeps_every_group_and_hides_a_third(self):
        self.cases(*[{"kind": k} for k in P.KINDS for _ in range(4)])
        self.assertEqual(self.go("split", "w/c.jsonl", "--sealed", "w/s.jsonl"), 2)
        self.assertEqual(self.go("split", "w/c.jsonl", "--sealed", "s.jsonl"), 0)
        a, b = P.load("w/c.jsonl"), P.load("s.jsonl"); self.assertEqual((len(a), len(b)), (8, 4)); self.assertEqual({c["kind"] for c in a}, set(P.KINDS))
        self.assertFalse({c["id"] for c in a} & {c["id"] for c in b}); self.assertEqual(self.go("split", "w/c.jsonl", "--sealed", "s.jsonl"), 2)

    def test_bad_input(self):
        for bad in ('{"id":1}', "", '{"id":"a","area":"a","kind":"normal","files":{"../x":"1"}}', "{"):
            self.w("w/c.jsonl", bad); self.assertEqual(self.go("check", "w/c.jsonl"), 2, bad)
        self.cases({}); self.assertEqual(self.go("run", "w/c.jsonl", "--original", "没有这个命令", "--clone", "ls"), 2)
        self.assertEqual(self.go("run", "w/c.jsonl", "--original", "ls", "--clone", "ls"), 2)


if __name__ == "__main__":
    unittest.main()
