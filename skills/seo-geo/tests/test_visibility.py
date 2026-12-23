import csv, io, pathlib, sys, tempfile, unittest
from contextlib import redirect_stdout
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import visibility as v


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.addCleanup(self.d.cleanup)

    def file(self, name, rows):
        p = pathlib.Path(self.d.name) / name
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, v.FIELDS); w.writeheader()
            for g, q, m in rows: w.writerow({"engine": "X", "group": g, "prompt": q, "mentioned": m})
        return str(p)

    def out(self, *a):
        o = io.StringIO()
        with redirect_stdout(o): v.main(list(a))
        return o.getvalue()

    def rows(self, rate, n=12, g="核心"):
        return [(g, f"{g}{i}", int(r < rate)) for i in range(n) for r in range(5)]

    def test_new_marks_controls(self):
        p = pathlib.Path(self.d.name) / "q.txt"; p.write_text("甲\n对照：乙\n甲\n", encoding="utf-8")
        o = io.StringIO(); v.main(["new", str(p), "--engines", "A，B", "--runs", "2"], o)
        rows = list(csv.DictReader(io.StringIO(o.getvalue())))
        self.assertEqual(len(rows), 8); self.assertEqual({(r["group"], r["prompt"]) for r in rows}, {("核心", "甲"), ("对照", "乙")})

    def test_blank_is_not_zero(self):
        t = self.out("report", self.file("a.csv", [("核心", "q", 1), ("核心", "q", "")]))
        self.assertIn("提到 100%", t); self.assertIn("1 行没填", t); self.assertIn("题太少", t)

    def test_runs_do_not_shrink_error(self):
        lo, hi = v.wilson(0.5, 12)
        self.assertGreater(hi - lo, 0.4)

    def test_no_change_and_change(self):
        a = self.file("a.csv", self.rows(1)); b = self.file("b.csv", self.rows(1)); c = self.file("c.csv", self.rows(4))
        self.assertIn("看不出变化", self.out("compare", a, b)); self.assertIn("，有变化", self.out("compare", a, c))

    def test_control_moved(self):
        a = self.file("a.csv", self.rows(1) + self.rows(0, 3, "对照")); b = self.file("b.csv", self.rows(4) + self.rows(5, 3, "对照"))
        self.assertIn("对照题也变了", self.out("compare", a, b))

    def test_bad_value(self):
        with self.assertRaises(SystemExit): v.main(["report", self.file("a.csv", [("核心", "q", "是")])])


if __name__ == "__main__":
    unittest.main()
