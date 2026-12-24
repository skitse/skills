import importlib.util, pathlib, unittest
spec = importlib.util.spec_from_file_location("pagecheck", pathlib.Path(__file__).parents[1] / "scripts" / "pagecheck.py")
P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)
STYLE = dict(size=16, weight=400, family="inter", color="rgb(0, 0, 0)", line=24, spacing=0, transform="none")


def text(t, y, x=0, **kw):
    return dict(kind="text", text=t, box=[x, y, 100, 20], style={**STYLE, **kw})


def media(y, x=0, type="img", **kw):
    return dict(kind="media", type=type, text="", box=[x, y, 80, 80], style=dict(radius="0px"), **kw)


def box(y, **kw):
    return dict(kind="box", text="", box=[0, y, 300, 100], style={**dict(bg="rgb(255, 0, 0)", gradient=False, radius="0px", shadow=False, border=""), **kw})


def width(items, **kw):
    return {**dict(items=items, height=1000, overflow=0, frames=0, moving=[]), **kw}


def page(items, **kw):
    base = dict(widths={"1440": width(items)}, controls=[], links=[], hosts=[], errors=[], untried=0, unstable=[])
    base.update(kw); return base


def control(label, **kw):
    return {**dict(label=label, x=0, y=0, w=80, h=30, hover=True, clicked=True), **kw}


class T(unittest.TestCase):
    def cats(self, ref, clone, a="https://ref.com/", b="http://localhost/"):
        return [c for _, c, _ in P.judge_page(ref, clone, a, b)[0]]

    def test_same_is_clean(self):
        items = [text("a", 0), text("a", 50), media(100), box(200)]
        self.assertEqual(self.cats(page(items), page(items)), [])

    def test_repeats_are_counted(self):
        self.assertEqual(self.cats(page([text("Learn", y) for y in (0, 50, 90)]), page([text("Learn", 0)])), ["缺文字"] * 2)

    def test_split_text_is_not_missing(self):
        ref = page([text("Ship orders", 0), text("faster", 0, 100)])
        self.assertEqual(self.cats(ref, page([text("Ship orders faster", 0)])), [])

    def test_style(self):
        out = P.judge_page(page([text("a", 0)]), page([text("a", 0, size=14, color="rgb(90, 0, 0)")]), "https://r.com", "http://l")[0]
        self.assertIn("字号 16→14", out[0][2]); self.assertIn("颜色", out[0][2])

    def test_shift_reported_once(self):
        ref = page([text(str(i), i * 50) for i in range(6)])
        clone = page([text(str(i), i * 50 + (60 if i > 2 else 0)) for i in range(6)])
        self.assertEqual(len(self.cats(ref, clone)), 1)

    def test_row_of_images_counted_apart(self):
        out = P.judge_page(page([media(0, x) for x in (0, 100, 200)]), page([]), "https://r.com", "http://l")[0]
        self.assertEqual(len({i for i, _, _ in out}), 3)

    def test_bad_media(self):
        self.assertEqual(self.cats(page([media(0)]), page([media(0, broken=True)])), ["图不对"])
        self.assertEqual(self.cats(page([media(0, type="video")]), page([media(0)])), ["图不对"])

    def test_box(self):
        self.assertEqual(self.cats(page([box(0, shadow=True)]), page([box(0)])), ["色块不对"])

    def test_dead_controls_and_links(self):
        ref = page([], controls=[control("Buy"), control("Menu")], links=[dict(text="Docs", raw="/docs", href="")])
        clone = page([], controls=[control("Buy", hover=False, clicked=False)], links=[dict(text="Docs", raw="#", href="")])
        self.assertEqual(sorted(self.cats(ref, clone)), sorted(["悬停没反应", "点了没反应", "缺控件", "空链接"]))

    def test_unknown_is_not_dead(self):
        self.assertEqual(self.cats(page([], controls=[control("A")]), page([], controls=[control("A", hover=None, clicked=None)])), [])

    def test_unreachable_control(self):
        self.assertEqual(self.cats(page([], controls=[control("A")]), page([], controls=[control("A", error="TimeoutError")])), ["够不着"])

    def test_solo(self):
        p = page([media(0, broken=True)], controls=[control("Buy", clicked=False)], links=[dict(text="Docs", raw="#")])
        self.assertEqual([c for _, c, _ in P.judge_solo(p)], ["坏图", "空链接", "点了没反应"])

    def test_still_where_ref_moves(self):
        ref = page([]); ref["widths"]["1440"]["moving"] = [[0, 0, 50, 50]]
        self.assertEqual(self.cats(ref, page([])), ["不会动"])

    def test_shortcuts(self):
        self.assertEqual(self.cats(page([]), page([], hosts=["cdn.ref.com"])), ["直接用原站"])
        shell = page([]); shell["widths"]["1440"]["frames"] = 0.9
        self.assertEqual(self.cats(page([]), shell), ["套壳"])

    def test_reacted_ignores_what_was_already_moving(self):
        self.assertFalse(P.reacted([[1, 0]], [[1, 5]], [[1, 9]]))
        self.assertTrue(P.reacted([[1, 0], [2, 0]], [[1, 5], [2, 0]], [[1, 9], [2, 3]]))
        self.assertTrue(P.reacted([[1, 0]], [[1, 0]], [[1, 0], [2, 0]]))

    def test_unlisted_pages(self):
        ref = dict(url="https://r.com/", links=[dict(href=h) for h in ("https://r.com/a/", "https://r.com/b?x=1", "https://r.com/blog/1", "https://other.com/")])
        self.assertEqual(P.unlisted([ref], ["https://r.com", "https://r.com/a"], ["https://r.com/blog/*"]), ["https://r.com/b"])


def section(title, y=0, **kw):
    return {**dict(title=title, text=title, alts=[], labels=[], texts=5, media=1, acts=1, buttons=[], y=y, h=400), **kw}


def seen(sections):
    said = P.norm("".join(s["text"] for s in sections))
    return dict(sections=sections, links=[], widths={w: dict(said=said, items=[]) for w in ("1440", "390")})


class Built(unittest.TestCase):
    def judge(self, parts, res, page):
        out, told = P.judge_built(parts, {r["id"]: r for r in res}, {"u": page})
        return [c for _, c, _ in out], told

    def test_shared_footer_counted_once(self):
        foot = section("Footer", 900, buttons=["Subscribe"])
        parts = P.list_parts([("a", seen([section("Hero"), foot])), ("b", seen([section("Price"), foot]))])
        self.assertEqual([p["title"] for p in parts], ["Hero", "Footer", "Subscribe", "Price"])

    def test_claims_are_checked_on_the_page(self):
        parts = P.list_parts([("a", seen([section("Hero", buttons=["Go"]), section("Proof", 500)]))])
        mine = [dict(id=p["id"], url="u", out=o) for p, o in zip(parts, ("我们的开头", "开始", "客户怎么说"))]
        good = seen([section("我们的开头", buttons=["开始"]), section("客户怎么说", 500)])
        self.assertEqual(self.judge(parts, mine, good), ([], []))
        self.assertEqual(self.judge(parts, mine, seen([section("我们的开头", buttons=["开始"])]))[0], ["成品里没有"])
        self.assertEqual(self.judge(parts, mine, seen([section("我们的开头"), section("客户怎么说", 500)]))[0], ["成品里没有"])
        good["widths"]["390"]["said"] = "我们的开头"
        self.assertEqual(self.judge(parts, mine, good)[0], ["这个宽度下没有"])

    def test_thin_needs_a_reason(self):
        parts = P.list_parts([("a", seen([section("Hero", texts=10)]))])
        r = dict(id=parts[0]["id"], url="u", out="开头")
        page = seen([section("开头", texts=2, media=0)])
        self.assertEqual(self.judge(parts, [r], page)[0], ["做薄了"])
        self.assertEqual(len(self.judge(parts, [dict(r, note="用户要极简")], page)[1]), 1)

    def test_dense_buttons_are_counted_not_listed(self):
        many = [f"b{i}" for i in range(20)]
        parts = P.list_parts([("a", seen([section("Demo", buttons=many)]))])
        self.assertEqual(len(parts), 1)
        r = dict(id=parts[0]["id"], url="u", out="演示")
        self.assertEqual(self.judge(parts, [r], seen([section("演示", buttons=many[:3])]))[0], ["做薄了"])

    def test_one_section_cannot_stand_for_two(self):
        parts = P.list_parts([("a", seen([section("Hero"), section("Proof", 500)]))])
        res = [dict(id=p["id"], url="u", out="开头") for p in parts]
        self.assertEqual(self.judge(parts, res, seen([section("开头")]))[0], ["做薄了"])


if __name__ == "__main__":
    unittest.main()
