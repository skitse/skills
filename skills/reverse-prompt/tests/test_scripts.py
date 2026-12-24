import json, os, struct, subprocess, sys, tempfile, unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo

S = Path(__file__).resolve().parents[1] / "scripts"
W, H, F = 640, 360, 30


def clip(path, draw, n):
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(F),
                          "-i", "-", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(np.asarray(draw(i)).tobytes())
    p.stdin.close()
    p.wait()


def run(script, *a):
    return subprocess.run([sys.executable, str(S / script), *map(str, a)], capture_output=True, text=True)


class Video(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory()
        d = Path(cls.t.name)

        def draw(i):
            im = Image.new("RGB", (W, H), "#101820" if i < 75 else "#F0E8D8")
            g = ImageDraw.Draw(im)
            if i < 75:
                x = 40 + 400 * min(1, max(0, (i - 15) / 20))          # 0.5-1.17 秒匀速向右
                g.rectangle([x, 60, x + 60, 120], fill="#FF7A1A")
                y = 330 - 150 * min(1, max(0, (i - 45) / 10))         # 1.5-1.83 秒向上
                g.rectangle([500, y, 560, y + 25], fill="#2EC4B6")
            if i in (65, 66):
                g.rectangle([0, 0, W, H], fill="#FFFFFF")
            return im
        clip(str(d / "a.mp4"), draw, 90)
        rng = np.random.default_rng(1)
        tex = Image.fromarray(rng.integers(0, 255, (90, 240, 3), np.uint8)).resize((1440, 540), Image.BICUBIC)
        clip(str(d / "pan.mp4"), lambda i: tex.crop((i * 12, 80, i * 12 + W, 80 + H)), 30)
        clip(str(d / "zoom.mp4"), lambda i: tex.crop((400 - 320 + i * 6, 270 - 180 + i * 6 * 9 // 16, 400 + 320 - i * 6,
                                                      270 + 180 - i * 6 * 9 // 16)).resize((W, H), Image.BILINEAR), 25)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(3) as ex:
            cls.r = dict(zip(("a", "pan", "zoom"), ex.map(lambda n: run("measure.py", "video", d / f"{n}.mp4", "-o", d / n),
                                                          ("a", "pan", "zoom"))))
        cls.m = {n: json.loads((d / n / "measure.json").read_text()) for n in cls.r}
        cls.d = d

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def ev(self, n, kind):
        return [e for e in self.m[n]["events"] if e["kind"] == kind]

    def test_moves(self):
        r = max(self.ev("a", "局部在动"), key=lambda e: e["box"][2])
        self.assertTrue(r["moves"].startswith("右"), r)
        self.assertAlmostEqual(r["start"], 0.5, delta=0.07)
        self.assertAlmostEqual(r["end"], 1.167, delta=0.07)
        self.assertTrue(any(e["moves"].startswith("上") and abs(e["start"] - 1.5) < 0.07 for e in self.ev("a", "局部在动")))

    def test_flash_is_not_a_cut(self):
        f = self.ev("a", "闪一下")
        self.assertEqual([(e["start"], e["frames"]) for e in f], [(2.167, 2)])

    def test_cut(self):
        self.assertEqual([e["start"] for e in self.ev("a", "硬切")], [2.5])

    def test_camera_direction(self):
        self.assertEqual(self.ev("pan", "硬切"), [])
        self.assertIn("向左移", self.ev("pan", "整屏在动")[0]["camera_guess"])
        self.assertIn("推近", self.ev("zoom", "整屏在动")[0]["camera_guess"])

    def test_palette_and_strips(self):
        hexes = [c["hex"] for p in self.m["a"]["palette"] for c in p["colors"]]
        near = lambda h: min(max(abs(int(h[i:i + 2], 16) - int(c[i:i + 2], 16)) for i in (1, 3, 5)) for c in hexes)
        for h in ("#101820", "#FF7A1A", "#F0E8D8"):
            self.assertLess(near(h), 12, h)
        for e in self.m["a"]["events"]:
            self.assertTrue((self.d / "a" / e["strip"]).exists())

    def test_frames(self):
        r = run("measure.py", "frames", self.d / "a.mp4", "--at", "2.1-2.3", "-o", self.d / "f")
        self.assertTrue(os.path.exists(r.stdout.strip()), r.stderr)
        self.assertNotEqual(run("measure.py", "frames", self.d / "a.mp4", "--at", "0-3", "-o", self.d / "f").returncode, 0)

    def test_still(self):
        r = run("measure.py", "still", self.d / "a.mp4", "--at", "0,2.6,99", "-o", self.d / "ref")
        self.assertEqual(len(r.stdout.split()), 2, r.stderr)
        self.assertEqual(Image.open(r.stdout.split()[1]).size, (W, H))

    def test_cover(self):
        ids = [e["id"] for e in self.m["a"]["events"]]
        w = lambda n, t: (self.d / "a" / n).write_text(t, encoding="utf-8")
        line = "橙色方块从 0.50 秒到 1.17 秒向右走 400px，颜色 #FF7A1A。"
        w("prompt.md", line + "\n推测：字体。\n")
        good = "".join(f"{i}\tuse\t{line}\n" for i in ids) + f"D01\tuse\t{line}\n"
        w("coverage.tsv", good)
        r = run("cover.py", self.d / "a")
        self.assertEqual(r.returncode, 0, r.stdout)
        w("coverage.tsv", good.split("\n", 1)[1])
        self.assertIn(f"{ids[0]} 没交代", run("cover.py", self.d / "a").stdout)
        same = good.split("\n", 1)
        w("coverage.tsv", same[0].replace(f"use\t{line}", f"same\t{ids[1]}") + "\n" + same[1])
        self.assertEqual(run("cover.py", self.d / "a").returncode, 0)
        w("coverage.tsv", same[0].replace(f"use\t{line}", f"same\t{ids[0]}") + "\n" + same[1])
        self.assertIn("没有交代清楚", run("cover.py", self.d / "a").stdout)
        w("coverage.tsv", good.replace("向右走", "向左走", 1))
        self.assertIn("不在 prompt.md 里", run("cover.py", self.d / "a").stdout)
        w("coverage.tsv", "".join(f"{i}\tuse\t{line}\n" for i in ids))
        self.assertIn("没有一条 D", run("cover.py", self.d / "a").stdout)
        w("prompt.md", line + "\n质感十足 #00FF00\n推测：字体。\n")
        w("coverage.tsv", good)
        o = run("cover.py", self.d / "a").stdout
        self.assertIn("#00FF00", o)
        self.assertIn("质感十足", o)


class Files(unittest.TestCase):
    def test_png_recipe(self):
        with tempfile.TemporaryDirectory() as t:
            i = PngInfo()
            i.add_text("parameters", "a red fox, steps 20, seed 42")
            Image.new("RGB", (300, 200), "#D7263D").save(f"{t}/x.png", pnginfo=i)
            r = run("measure.py", "image", f"{t}/x.png", "-o", f"{t}/o")
            m = json.loads(Path(f"{t}/o/measure.json").read_text())
            self.assertIn("seed 42", m["recipe"]["parameters"], r.stderr)
            self.assertEqual(m["palette"][0]["colors"][0]["hex"], "#D7263D")
            self.assertEqual(len(m["crops"]), 9)

    def test_glb(self):
        g = dict(asset=dict(version="2.0", generator="t"), nodes=[dict(name="腿", mesh=0, translation=[1, 0, 0])],
                 meshes=[dict(name="m", primitives=[dict(attributes=dict(POSITION=0), indices=1, material=0)])],
                 materials=[dict(name="木", pbrMetallicRoughness=dict(roughnessFactor=.6))],
                 accessors=[dict(count=24, min=[0, 0, 0], max=[1, 2, 3]), dict(count=36), dict(count=2, max=[1.5])],
                 animations=[dict(name="转", samplers=[dict(input=2, output=0)], channels=[dict(sampler=0, target=dict(node=0, path="rotation"))])])
        b = json.dumps(g).encode()
        b += b" " * (-len(b) % 4)
        with tempfile.TemporaryDirectory() as t:
            Path(f"{t}/x.glb").write_bytes(b"glTF" + struct.pack("<II", 2, 20 + len(b)) + struct.pack("<I", len(b)) + b"JSON" + b)
            r = run("measure.py", "glb", f"{t}/x.glb", "-o", f"{t}/o")
            m = json.loads(Path(f"{t}/o/measure.json").read_text())
            self.assertEqual((m["meshes"][0]["triangles"], m["meshes"][0]["size"], m["animations"][0]["seconds"]),
                             (12, [1, 2, 3], 1.5), r.stderr)


if __name__ == "__main__":
    unittest.main()
