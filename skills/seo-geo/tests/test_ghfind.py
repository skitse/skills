import io, pathlib, sys, unittest
from contextlib import redirect_stdout
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import ghfind as g

INFO = {"name": "Foo", "full_name": "me/Foo", "description": "A tool for old maps", "topics": ["map-making"],
        "stargazers_count": 1, "homepage": "", "license": {"key": "mit"}, "fork": False, "private": False}
OTHER = {"full_name": "x/y", "stargazers_count": 9, "description": None}


def fake(path, **k):
    if path.startswith("search"):
        if k["q"] == "坏": raise RuntimeError("HTTP 403 rate limit")
        return {"total_count": 2, "items": [OTHER, INFO] if k["q"] == "old maps" else [OTHER]}
    return [{"prerelease": True}] if path.endswith("releases") else INFO


class T(unittest.TestCase):
    def run_on(self, *qs):
        o = io.StringIO()
        with redirect_stdout(o):
            c = g.main(["me/Foo", *sum((["--q", q] for q in qs), [])], get=fake)
        return c, o.getvalue()

    def test_missing(self):
        self.assertEqual(g.missing("old map making atlas topic:gis", INFO), ["atlas"])

    def test_found(self):
        c, o = self.run_on("old maps"); self.assertEqual(c, 0); self.assertIn("排第 2", o); self.assertIn("只有预发布版", o)

    def test_not_found_names_the_word(self):
        c, o = self.run_on("old atlas"); self.assertEqual(c, 1); self.assertIn("没有：atlas", o)

    def test_failure_is_not_absence(self):
        c, o = self.run_on("坏"); self.assertEqual(c, 2); self.assertIn("没查成", o)


if __name__ == "__main__":
    unittest.main()
