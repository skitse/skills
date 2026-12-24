import contextlib, datetime as dt, importlib.util, io, json, os, pathlib, tempfile, unittest


def load(n):
    s = importlib.util.spec_from_file_location(n, pathlib.Path(__file__).parents[1] / "scripts" / f"{n}.py")
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


H, G, B = load("hunt"), load("gap"), load("board")
OK = dict(name="A", deadline="2027-01-31", floor="500", floor_if="验收", prizes="12000x2;6000x4", submitters="100",
          submitters_from="榜单", hours="20", cost="", checked="2027-01-01", official="1")


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        old = os.getcwd(); os.chdir(t.name); self.addCleanup(os.chdir, old)

    def go(self, m, *a):
        self.o = io.StringIO()
        with contextlib.redirect_stdout(self.o), contextlib.redirect_stderr(self.o):
            return m.main(list(a))

    def w(self, n, s): pathlib.Path(n).write_text(s, encoding="utf-8")


class Hunt(Base):
    def run_rows(self, *rows):
        self.w("c.csv", ",".join(H.FIELDS) + "\n" + "\n".join(",".join(r[k] for k in H.FIELDS) for r in rows))
        return self.go(H, "c.csv", "--today", "2027-01-05", "--json")

    def data(self): return json.loads(self.o.getvalue())

    def test_numbers(self):
        self.assertEqual(self.run_rows(OK), 0); r = self.data()[0]
        self.assertEqual((r["days_left"], r["floor_per_hour"], r["random_ev"]), (26, 25.0, 480))

    def test_unknown_is_not_guessed(self):
        self.assertEqual(self.run_rows({**OK, "submitters": "", "deadline": ""}), 1); r = self.data()[0]
        self.assertIsNone(r["random_ev"]); self.assertIsNone(r["days_left"]); self.assertEqual(len(r["flags"]), 2)

    def test_order(self):
        big = {**OK, "name": "大奖", "floor": "", "prizes": "1000000x1"}
        rumor = {**OK, "name": "传闻", "floor": "9000", "official": "0"}
        over = {**OK, "name": "过期", "deadline": "2027-01-01", "floor": "99999"}
        self.run_rows(over, rumor, big, OK); self.assertEqual([r["name"] for r in self.data()], ["A", "大奖", "传闻", "过期"])

    def test_cost_eats_floor(self):
        self.run_rows({**OK, "cost": "800"}); self.assertEqual(self.data()[0]["floor_net"], -300)

    def test_stale_and_future_check(self):
        for d in ("2026-12-01", "2027-02-01"): self.assertEqual(self.run_rows({**OK, "checked": d}), 1)

    def test_bad(self):
        self.assertEqual(self.run_rows({**OK, "prizes": "一万"}), 2); self.assertEqual(self.run_rows({**OK, "hours": "-1"}), 2)
        self.assertEqual(self.run_rows({**OK, "submitters": "nan"}), 2); self.w("e.csv", "name\nx"); self.assertEqual(self.go(H, "e.csv"), 2)

    def test_template_is_readable(self):
        self.go(H, "--template"); self.w("t.csv", self.o.getvalue()); self.assertEqual(self.go(H, "t.csv"), 2)
        self.assertIn("没有比赛", self.o.getvalue())


class Gap(Base):
    def setUp(self):
        super().setUp()
        self.w("c.json", json.dumps({"n": 2, "modules": [{"name": "a/mbglot", "description": "Offline Language Identification", "keywords": ["franc"]}, {"name": "b/json"}]}))

    def test_alias_finds_it(self):
        self.w("i.txt", "语种识别 | langdetect | whatlang | language identif\n"); self.assertEqual(self.go(G, "c.json", "i.txt", "--canary", "json"), 0)
        self.assertIn("1 个", self.o.getvalue()); self.assertIn("mbglot", self.o.getvalue())

    def test_thin_search_flagged(self):
        self.w("i.txt", "语种识别 | langdetect | langdetect\n"); self.assertEqual(self.go(G, "c.json", "i.txt", "--canary", "json"), 1)
        self.assertIn("只用了 1 种", self.o.getvalue())

    def test_regex_alternation_survives(self):
        self.w("i.txt", "x | json|yaml | b | c\n"); self.go(G, "c.json", "i.txt", "--canary", "json"); self.assertIn("b/json", self.o.getvalue())

    def test_broken(self):
        self.w("i.txt", "x | a\n"); self.assertEqual(self.go(G, "c.json", "i.txt", "--canary", "zzz"), 2)
        self.w("e.json", "{}"); self.assertEqual(self.go(G, "e.json", "i.txt", "--canary", "a"), 2)
        self.w("i.txt", "x | (\n"); self.assertEqual(self.go(G, "c.json", "i.txt", "--canary", "json"), 2)

FULL = dict(name="甲", stage="验过", deadline="2027-01-31", official="https://x", checked="2027-01-01", ai_rule="可用", entry_rule="一份",
            idea="点子", names_searched=["a", "b", "c"], risk_test="试了", approved="做吧", accept="能跑", builder="甲", verifier="乙", proof=["p.txt"])


class Board(Base):
    def chk(self, cmd="check", *extra, **e):
        self.w("p.txt", "ok"); self.w("b.json", json.dumps({"x": {**FULL, **e}}))
        return self.go(B, cmd, "b.json", "--today", "2027-01-05", *(extra or ("--trust-local",)))

    def test_complete_passes(self): self.assertEqual(self.chk(), 0, self.o.getvalue())

    def test_each_missing_field_fails(self):
        for f in ("official", "ai_rule", "entry_rule", "idea", "risk_test", "approved", "accept", "verifier", "proof"):
            self.assertEqual(self.chk(**{f: ""}), 1, f)

    def test_cheats(self):
        for e in ({"verifier": "甲"}, {"names_searched": ["a", "A ", "a"]}, {"proof": ["没有.txt"]}, {"checked": "2026-01-01"},
                  {"deadline": "2027-01-01"}, {"stage": "放弃"}, {"stage": "赢了"}):
            self.assertEqual(self.chk(**e), 1, e)

    def test_no_remote_cannot_claim_approval(self):
        self.assertEqual(self.chk("check", "--today", "2027-01-05"), 1); self.assertIn("默认分支", self.o.getvalue())

    def test_approval_only_counts_on_main(self):
        import subprocess
        g = lambda *a, c=".": subprocess.run(["git", "-C", c, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)
        idea = {**FULL, "stage": "点子", "approved": ""}
        g("init", "-q", "--bare", "-b", "main", "r.git"); g("clone", "-q", "r.git", "w"); g("checkout", "-q", "-B", "main", c="w")
        self.w("w/p.txt", "ok"); self.w("w/b.json", json.dumps({"x": idea})); g("add", ".", c="w"); g("commit", "-qm", "1", c="w"); g("push", "-q", "origin", "main", c="w")
        run = lambda: self.go(B, "check", "w/b.json", "--today", "2027-01-05")
        self.assertEqual(run(), 0, self.o.getvalue())
        self.w("w/b.json", json.dumps({"x": {**FULL, "stage": "批准"}})); g("checkout", "-qb", "claude/x", c="w"); g("commit", "-qam", "2", c="w")
        self.assertEqual(run(), 1); self.assertIn("不算数", self.o.getvalue())
        g("push", "-q", "origin", "claude/x:main", c="w"); self.assertEqual(run(), 0, self.o.getvalue())
        self.w("w/b.json", json.dumps({"x": {**FULL, "stage": "在做", "idea": "换了"}})); self.assertEqual(run(), 1); self.assertIn("不一样", self.o.getvalue())

    def test_next(self):
        self.w("p.txt", "ok")
        self.w("b.json", json.dumps({"near": {"name": "n", "stage": "线索", "deadline": "2027-01-06"}, "go": {**FULL, "stage": "在做"},
                                     "wait": {**FULL, "stage": "点子"}, "late": {**FULL, "stage": "已交", "submitted": "链接"}}))
        self.assertEqual(self.go(B, "next", "b.json", "--trust-local", "--today", "2027-01-05"), 0, self.o.getvalue())
        self.assertTrue(self.o.getvalue().startswith("go（在做）")); self.assertIn("等用户｜wait", self.o.getvalue())

    def test_priority_beats_deadline(self):
        self.w("b.json", json.dumps({"soon": {"name": "s", "stage": "线索", "deadline": "2027-01-06"},
                                     "floor": {"name": "f", "stage": "线索", "deadline": "2027-02-06", "priority": 1}}))
        self.go(B, "next", "b.json", "--trust-local", "--today", "2027-01-05")
        self.assertTrue(self.o.getvalue().startswith("floor"), self.o.getvalue())

    def test_too_many_active_and_add(self):
        self.w("b.json", json.dumps({str(i): {**FULL, "stage": "在做"} for i in range(3)}))
        self.assertEqual(self.go(B, "check", "b.json", "--trust-local", "--today", "2027-01-05"), 1); self.assertIn("超过", self.o.getvalue())
        self.assertEqual(self.go(B, "add", "n.json", "a", "--name", "A"), 0); self.assertEqual(self.go(B, "add", "n.json", "a", "--name", "A"), 2)
        self.w("bad.json", "[1]"); self.assertEqual(self.go(B, "check", "bad.json"), 2)


if __name__ == "__main__":
    unittest.main()
