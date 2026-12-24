import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

D = pathlib.Path(__file__).resolve().parent.parent / "scripts"


def load(n):
    s = importlib.util.spec_from_file_location(n, D / f"{n}.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


doors, trail = load("doors"), load("trail")
GOOD = {"find": "甲", "url": "https://a.com/x", "quote": "原话", "date": "2026-01-01", "changes": "选哪家", "against": "搜了反例，没有"}


class Doors(unittest.TestCase):
    def door(self, fn, sure="sure"):
        return mock.patch.dict(doors.DOORS, {"hn": (fn, sure)})

    def test_empty_is_proved(self):
        with self.door(lambda q, n, a: [{"x": 1}] if q == "sure" else []):
            self.assertEqual(doors.visit("hn", ["没有的词"], 3)[0]["state"], "空")

    def test_broken_door_is_not_empty(self):
        with self.door(lambda q, n, a: []):
            self.assertEqual(doors.visit("hn", ["词"], 3)[0]["state"], "没问成")

    def test_changed_format_is_not_empty(self):
        with self.door(lambda q, n, a: {}["hits"]):
            r = doors.visit("hn", ["词"], 3)[0]
        self.assertEqual(r["state"], "没问成")
        self.assertIn("格式变了", r["why"])

    def test_challenge_page_is_shut(self):
        with mock.patch.object(doors, "fetch", return_value="<html>Just a moment"):
            self.assertEqual(doors.visit("hn", ["词"], 3)[0]["state"], "没问成")

    def test_opencli_login_vs_empty(self):
        def out(d):
            return mock.patch.object(doors, "run", return_value=mock.Mock(stdout=json.dumps(d), stderr=""))
        with out({"ok": False, "error": {"code": "AUTH_REQUIRED", "message": "login"}}), self.assertRaises(doors.Shut):
            doors.oc("q", 3, "x")
        with out({"ok": False, "error": {"code": "EMPTY_RESULT", "message": ""}}):
            self.assertEqual(doors.oc("q", 3, "x"), [])
        with out({"ok": True, "data": [{"title": "a", "url": "u"}, {"title": "a", "url": "u"}]}):
            self.assertEqual(len(doors.oc("q", 3, "x")), 1)

    def test_sitemap_filter_and_order(self):
        xml = "<urlset>" + "".join(f"<url><loc>https://h/{p}</loc><lastmod>{d}</lastmod></url>" for p, d in
                                   (("price-old", "2024-01-01"), ("price-new", "2026-01-01"), ("about", "2026-02-02"))) + "</urlset>"
        with mock.patch.object(doors, "fetch", side_effect=lambda u: "" if u.endswith("robots.txt") else xml):
            self.assertEqual([r["title"] for r in doors.sitemap("price", 5, "h")], ["/price-new", "/price-old"])

    def test_bad_door(self):
        self.assertEqual(doors.main(["ask", "x", "--at", "nope"]), 2)
        self.assertEqual(doors.main(["ask", "x", "--at", "discourse"]), 2)


class Trail(unittest.TestCase):
    def test_clean(self):
        rows = [{"base": "https://b.com"}, GOOD]
        self.assertEqual(trail.check(rows)[0], [])

    def test_surface_find_caught(self):
        self.assertTrue(any("表面" in x for x in trail.check([{"base": "http://www.a.com/x/?utm=1"}, GOOD])[0]))

    def test_missing_fields_and_inference(self):
        self.assertTrue(trail.check([{"base": "b"}, {"find": "甲"}])[0])
        inf = {"find": "乙", "inferred": "甲和丙", "changes": "价", "against": "试过"}
        self.assertEqual(trail.check([{"base": "b"}, inf])[0], [])

    def test_price_needs_terms(self):
        self.assertTrue(any("口径" in x for x in trail.check([{"base": "b"}, dict(GOOD, price="8 元")])[0]))
        self.assertEqual(trail.check([{"base": "b"}, dict(GOOD, price="8 元", terms="标价，1 件，不含税")])[0], [])

    def test_lazy_no_baseline(self):
        self.assertTrue(trail.check([GOOD])[0])

    def test_reworded_queries(self):
        a = [{"base": "b"}] + [{"q": q, "door": "hn", "from": "猜", "got": "空"} for q in ("mac mini 租赁 价格", "价格 mac mini 租赁", "算力 转租")]
        n = [x for x in trail.check(a)[1] if "换皮" in x]
        self.assertEqual(len(n), 1)

    def test_guessing_and_shut(self):
        a = [{"base": "b"}] + [{"q": f"w{i} z{i}", "door": "hn", "from": "猜", "got": "有", "new": True} for i in range(6)]
        a.append({"q": "x", "door": "oc:y", "from": "猜", "got": "没问成"})
        n = " ".join(trail.check(a)[1])
        for w in ("自己猜的词", "oc:y", "没到底", "种入口"):
            self.assertIn(w, n)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as t:
            f = pathlib.Path(t) / "r.jsonl"
            f.write_text(json.dumps({"base": "b"}) + "\n" + json.dumps(GOOD, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run([sys.executable, D / "trail.py", f], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            f.write_text("[]", encoding="utf-8")
            self.assertEqual(subprocess.run([sys.executable, D / "trail.py", f], capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
