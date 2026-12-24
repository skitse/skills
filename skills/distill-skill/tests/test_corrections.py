import contextlib, importlib.util, io, json, os, pathlib, tempfile, unittest
spec = importlib.util.spec_from_file_location("corrections", pathlib.Path(__file__).parents[1] / "scripts" / "corrections.py")
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)


def user(text, at="2099-01-01T00:00:00Z", **kw):
    return json.dumps({"type": "user", "timestamp": at, "cwd": "/x/proj", "message": {"content": text}, **kw})


def bot(text, *more):
    return json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": text}, *more]}})


class T(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        C.STORE, C.LOGS = pathlib.Path(t.name) / "s", pathlib.Path(t.name) / "logs"
        (C.LOGS / "p").mkdir(parents=True)

    def run_(self, *a):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = C.main(list(a))
        return code, out.getvalue()

    def test_only_what_the_user_typed_after_a_reply(self):
        skill = {"type": "tool_use", "name": "Skill", "input": {"skill": "wish-big"}}
        got = C.read_session([user("开头"), bot("好了", skill), user([{"type": "tool_result", "content": "x"}]), user("自动", origin={"kind": "peer"}),
                              user("元", isMeta=True), user("<system-reminder>a</system-reminder>你咋不看"), "坏行",
                              bot("嗯"), user("[Request interrupted by user]"), user("停"), bot("旧"), user("旧话", at="2000")], "2020")
        self.assertEqual([(x["said"], x["interrupted"]) for x in got], [("你咋不看", False), ("停", True)])
        self.assertEqual((got[0]["before"], got[0]["skills"]), ("好了", ["wish-big"]))

    def test_count_and_relapse(self):
        lines = [bot("a"), user("第一次"), bot("b"), user("闲聊"), bot("c"), user("又来")]
        for n in "12":  # 分叉的会话内容相同，只算一次
            (C.LOGS / "p" / f"{n}.jsonl").write_text("\n".join(lines))
        self.assertIn("新收 3 句", self.run_("pull")[1])
        a, b, c = [x["id"] for x in C.load()["inbox"]]
        self.assertEqual(self.run_("keep", a, "--kind", "k", "--about", "s")[0], 2)
        self.run_("keep", a, "--kind", "k", "--about", "s", "--lesson", "一类话")
        self.run_("seen", b)
        s = C.load(); s["fixed"]["k"] = [{"at": "2098", "where": "正文"}]; s["kept"][0]["at"] = "2097"; C.save(s)
        self.assertIn("之后没再说", self.run_("list")[1])
        self.assertIn("2 遍", self.run_("keep", c, "--kind", "k", "--about", "s")[1])
        self.assertIn("又说了 1 遍", self.run_("list")[1])
        self.assertEqual(C.load()["inbox"], [])
        self.assertEqual(self.run_("seen", "没有")[0], 2)

    def test_seen_without_ids_drops_only_what_was_shown(self):
        (C.LOGS / "p" / "1.jsonl").write_text("\n".join([bot("a"), user("说到 wish-big"), bot("b"), user("别的")]))
        self.run_("list")
        self.assertIn("显示 1 / 1", self.run_("show", "--about", "wish-big")[1])
        self.run_("seen")
        self.assertEqual([x["said"] for x in C.load()["inbox"]], ["别的"])

    def test_next_pull_reads_only_what_was_added(self):
        f = C.LOGS / "p" / "1.jsonl"
        f.write_text("\n".join([bot("a"), user("旧")]) + "\n")
        self.run_("pull")
        s = C.load(); s["since"] = "2098-01-01T00:00:00"; C.save(s)
        C.BACK = 10**6
        with open(f, "a") as h:
            h.write(bot("新回复") + "\n" + user("新", at="2099-02-01") + "\n")
        os.utime(f, (5e9, 5e9))
        self.assertIn("新收 1 句", self.run_("pull")[1])
        self.assertEqual(C.load()["inbox"][-1]["before"], "新回复")


if __name__ == "__main__":
    unittest.main()
