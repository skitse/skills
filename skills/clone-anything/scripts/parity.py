#!/usr/bin/env python3
"""拿原件当裁判，逐题对照。只用标准库，不联网。

    parity.py check cases.jsonl [--areas areas.txt]         哪个部分缺哪种题
    parity.py split cases.jsonl --sealed 别处/sealed.jsonl   抽三分之一封存
    parity.py run   cases.jsonl --original 命令 --clone 命令 [--ignore 正则] [--out 结果.json]

每题一行：{"id","area","kind":"normal|edge|error","args":[…],"stdin":"…","files":{"名":"内容"}}
每题在各自的临时目录里跑；命令里的相对路径按你现在的目录算。比较输出、是否出错、写出的文件。
--ignore 抹掉匹配的文字再比，可多次给；抹了什么会写在结果里，要算进差异清单。
命令直接执行，不经过 shell。只跑你信得过的原件，它有你的全部权限。
退出码：0 全部一致，1 有不一致或缺题，2 用法或文件有错。
它只证明考过的题一致，证明不了没考的。
"""
import argparse
import collections
import concurrent.futures as cf
import hashlib
import json
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

KINDS = {"normal": "平常", "edge": "边角", "error": "出错"}


def load(path):
    rows, seen = [], set()
    for n, line in enumerate(pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        c = json.loads(line)
        if not isinstance(c, dict) or not c.get("id") or not c.get("area") or c.get("kind") not in KINDS:
            raise ValueError(f"第 {n} 行要有 id、area、kind（{'/'.join(KINDS)}）")
        if c["id"] in seen:
            raise ValueError(f"第 {n} 行 id 重复：{c['id']}")
        for f in c.get("files") or {}:
            p = pathlib.PurePosixPath(f)
            if p.is_absolute() or ".." in p.parts:
                raise ValueError(f"第 {n} 行文件名不能跑到外面：{f}")
        seen.add(c["id"])
        rows.append(c)
    if not rows:
        raise ValueError("一道题都没有")
    return rows


def dump(path, rows):
    pathlib.Path(path).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def command(s):
    """把命令里指向现有文件的相对路径换成绝对路径，因为要在临时目录里跑。"""
    parts = shlex.split(s)
    if not parts:
        raise ValueError("命令是空的")
    out = [str(pathlib.Path(p).absolute()) if ("/" in p or i) and pathlib.Path(p).exists() else p for i, p in enumerate(parts)]
    if not shutil.which(out[0]):
        raise ValueError(f"找不到命令：{parts[0]}")
    return out


def once(cmd, case, timeout, ignore):
    with tempfile.TemporaryDirectory() as d:
        root = pathlib.Path(d)
        for name, text in (case.get("files") or {}).items():
            p = root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        try:
            r = subprocess.run(cmd + [str(a) for a in case.get("args") or []], input=(case.get("stdin") or "").encode(),
                               capture_output=True, cwd=d, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"超时": True}
        clean = lambda b: ignore_all(b.decode("utf-8", "backslashreplace").replace(str(root.resolve()), "<目录>").replace(d, "<目录>"), ignore)
        files = {p.relative_to(root).as_posix(): clean(p.read_bytes()) for p in sorted(root.rglob("*")) if p.is_file()}
        return {"输出": clean(r.stdout), "出错": r.returncode != 0, "文件": files}


def ignore_all(s, pats):
    for p in pats:
        s = p.sub("<略>", s)
    return s


def diff(a, b):
    for k in ("超时", "出错", "输出", "文件"):
        if a.get(k) != b.get(k):
            x, y = a.get(k), b.get(k)
            if k == "输出" and x is not None and y is not None:
                i = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
                return f"输出从第 {i + 1} 个字开始不同：原件 {x[max(0, i - 15):i + 40]!r}，成品 {y[max(0, i - 15):i + 40]!r}"
            if k == "文件" and x is not None and y is not None:
                return "写出的文件不同：" + "、".join(f for f in sorted(set(x) | set(y)) if x.get(f) != y.get(f))
            return f"{k}：原件 {x}，成品 {y}"
    return ""


def cmd_check(a):
    rows = load(a.cases)
    have = collections.defaultdict(collections.Counter)
    for c in rows:
        have[c["area"]][c["kind"]] += 1
    areas = [x.strip() for x in pathlib.Path(a.areas).read_text(encoding="utf-8").splitlines() if x.strip()] if a.areas else sorted(have)
    bad = 0
    for x in areas:
        miss = [KINDS[k] for k in KINDS if not have[x][k]]
        if miss:
            bad += 1
            print(f"{x}：缺{'、'.join(miss)}的题")
    for x in sorted(set(have) - set(areas)):
        bad += 1
        print(f"{x}：题里有，部分清单里没有")
    print(f"{len(rows)} 道题，{len(areas)} 个部分" + ("" if bad else "，每种都有"))
    if not a.areas:
        print("没给 --areas：漏掉的部分查不出来")
    return 1 if bad else 0


def cmd_split(a):
    sealed = pathlib.Path(a.sealed)
    if sealed.exists():
        raise ValueError(f"{sealed} 已经有了，不覆盖")
    if sealed.resolve().is_relative_to(pathlib.Path(a.cases).resolve().parent):
        raise ValueError("封存的题要放到做的人看不到的地方，不能和考题在同一个目录下")
    rows, groups, hide = load(a.cases), collections.defaultdict(list), set()
    for c in rows:
        groups[(c["area"], c["kind"])].append(c)
    spare = []
    for g in groups.values():
        g.sort(key=lambda c: hashlib.sha256(str(c["id"]).encode()).hexdigest())
        spare += [(i / len(g), g[i]["id"]) for i in range(1, len(g))]   # 每组至少留一道公开的
    want = round(len(rows) / 3)
    hide = {i for _, i in sorted(spare, key=lambda x: (-x[0], str(x[1])))[:want]}
    if len(hide) < want:
        print(f"只封得出 {len(hide)} 道：每组要留一道公开的，多出几道题再封更好")
    if not hide:
        return 1
    dump(sealed, [c for c in rows if c["id"] in hide])
    dump(a.cases, [c for c in rows if c["id"] not in hide])
    print(f"公开 {len(rows) - len(hide)} 道，封存 {len(hide)} 道")
    return 0


def cmd_run(a):
    rows, pats = load(a.cases), [re.compile(p) for p in a.ignore]
    orig, clone = command(a.original), command(a.clone)
    if orig == clone:
        raise ValueError("原件和成品是同一个命令")

    def one(c):
        x, y = once(orig, c, a.timeout, pats), once(orig, c, a.timeout, pats)
        idle = {"输出": "", "出错": False, "文件": {k: ignore_all(v, pats) for k, v in (c.get("files") or {}).items()}}
        if diff(x, y) or x.get("超时"):
            return c, "原件不稳定", "原件超时" if x.get("超时") else diff(x, y)
        if not diff(x, idle):
            return c, "废题", "什么都不做也能过"
        d = diff(x, once(clone, c, a.timeout, pats))
        return c, "不同" if d else "一致", d
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(one, rows))
    n = collections.Counter(s for _, s, _ in res)
    by = collections.defaultdict(collections.Counter)
    for c, s, _ in res:
        by[c["area"]][s] += 1
    for x, k in sorted(by.items(), key=lambda t: -t[1]["不同"]):
        print(f"{x}：" + "，".join(f"{s} {v}" for s, v in k.items()))
    for c, s, why in res:
        if s != "一致":
            print(f"  [{s}] {c['id']}（{KINDS[c['kind']]}）{why}")
    print(f"共 {len(res)} 题：一致 {n['一致']}，不同 {n['不同']}，原件不稳定 {n['原件不稳定']}，废题 {n['废题']}")
    if pats:
        print("比之前抹掉了：" + "、".join(a.ignore))
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps({"summary": n, "ignore": a.ignore, "cases": [
            {"id": c["id"], "area": c["area"], "kind": c["kind"], "state": s, "why": w} for c, s, w in res]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if n["一致"] == len(res) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check"); p.add_argument("cases"); p.add_argument("--areas"); p.set_defaults(f=cmd_check)
    p = sub.add_parser("split"); p.add_argument("cases"); p.add_argument("--sealed", required=True); p.set_defaults(f=cmd_split)
    p = sub.add_parser("run"); p.add_argument("cases"); p.add_argument("--original", required=True); p.add_argument("--clone", required=True)
    p.add_argument("--ignore", action="append", default=[]); p.add_argument("--timeout", type=float, default=20)
    p.add_argument("--jobs", type=int, default=4); p.add_argument("--out"); p.set_defaults(f=cmd_run)
    a = ap.parse_args(argv)
    try:
        return a.f(a)
    except (OSError, ValueError, re.error) as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
