#!/usr/bin/env python3
"""对数：该做的一共多少，做了多少，少了哪些，哪些像是在糊弄。只用标准库，不联网。

先从源头数出清单（不是自己写清单）：
    tally.py list 清单.json paras 原文.md              按段落，翻译、改稿、逐段审
    tally.py list 清单.json lines 要求.txt             一行一项：用户的原话、网址、待查名单
    tally.py list 清单.json files 'docs/**/*.md'        按文件，通读一批资料
    tally.py list 清单.json rows 数据.csv [--key 列名]  按行，csv / tsv / jsonl
    tally.py list 清单.json find '正则' src/            所有命中的地方，改代码、改措辞

边做边往 结果.jsonl 里追加，一行一项：
    {"id": "p12", "out": "做出来的内容"}      或 {"id": "p12", "file": "成果文件"}
    {"id": "p13", "status": "skip", "why": "原因"}      做坏了写 "status": "fail"
    读资料时加 "quote": "从原文抄的一小句"，程序会去原文里找

收工时：
    tally.py check 清单.json 结果.jsonl [--quote] [--seen "疑点看过了，结论是……"]
    tally.py draw 清单.json 结果.jsonl [-n 5]          抽几项出来细看，抽哪几项由程序定
    tally.py join 清单.json 结果.jsonl 成品.md          按原顺序拼起来，缺一项都不拼
    tally.py docs 原文.md 译文.md                       已经是两份整篇文档时，按小节比

check 会从源头重新数一遍，清单被改短、源头变了都会报。
退出码：0 对上了，1 少了或有疑点没交代，2 用法或文件有错。
"""
import argparse
import csv
import glob
import hashlib
import json
import os
import pathlib
import re
import statistics
import sys

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next"}


class Bad(Exception):
    pass


def sha(s):
    return hashlib.sha1(s.encode("utf-8", "replace")).hexdigest()[:12]


def read(path):
    try:
        return pathlib.Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return ""
    except OSError as e:
        raise Bad(f"读不了 {path}：{e.strerror}")


def squash(s):
    return re.sub(r"\s+", "", s)


# ---- 从源头数。每种都返回 [(编号, 内容)]

def blocks(text):
    """按空行分段，代码块不拆开。"""
    out, cur, fence = [], [], None
    for line in text.splitlines():
        m = re.match(r"\s*(```+|~~~+)", line)
        if m and fence is None:
            fence = m[1][:3]
        elif m and line.strip().startswith(fence or "\0"):
            fence = None
        elif not line.strip() and fence is None:
            if cur:
                out.append("\n".join(cur))
            cur = []
            continue
        cur.append(line)
    return out + (["\n".join(cur)] if cur else [])


def expand(patterns):
    found = []
    for p in patterns:
        hits = sorted(f for f in glob.glob(p, recursive=True) if os.path.isfile(f))
        if not hits:
            raise Bad(f"没有匹配到文件：{p}")
        found += [h for h in hits if h not in found]
    return found


def walk(paths):
    for p in paths:
        if os.path.isfile(p):
            yield p
        elif not os.path.isdir(p):
            raise Bad(f"没有这个路径：{p}")
        for root, dirs, files in os.walk(p):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            yield from (os.path.join(root, f) for f in sorted(files))


def count(kind, src, key=None):
    if kind == "files":
        return [(f, read(f)) for f in expand(src)]
    if kind == "find":
        try:
            rx = re.compile(src[0])
        except re.error as e:
            raise Bad(f"正则写错了：{e}")
        if len(src) < 2:
            raise Bad("find 要写正则和要找的路径")
        return [(f"{f}:{n}", line.strip()) for f in walk(src[1:]) for n, line in enumerate(read(f).splitlines(), 1) if rx.search(line)]
    out = []
    files = expand(src)
    for f in files:
        pre = f"{f}:" if len(files) > 1 else ""
        if kind == "paras":
            out += [(f"{pre}p{n}", b) for n, b in enumerate(blocks(read(f)), 1)]
        elif kind == "lines":
            out += [(f"{pre}l{n}", s.strip()) for n, s in enumerate(read(f).splitlines(), 1) if s.strip()]
        elif f.endswith((".jsonl", ".ndjson")):
            rows = [json.loads(s) for s in read(f).splitlines() if s.strip()]
            out += [(f"{pre}{r[key] if key else n}", json.dumps(r, ensure_ascii=False)) for n, r in enumerate(rows, 1)]
        else:
            with open(f, encoding="utf-8-sig", newline="") as h:
                rows = csv.DictReader(h, delimiter="\t" if f.endswith(".tsv") else ",")
                if key and key not in (rows.fieldnames or []):
                    raise Bad(f"{f} 没有「{key}」这一列")
                out += [(f"{pre}{r[key] if key else n}", json.dumps(r, ensure_ascii=False)) for n, r in enumerate(rows, 1)]
    return out


def make(kind, src, key=None):
    got = count(kind, src, key)
    if not got:
        raise Bad("源头里一项都没数到")
    ids = [i for i, _ in got]
    if len(set(ids)) != len(ids):
        raise Bad("编号有重复，换一个 --key")
    return {"kind": kind, "from": src, "key": key, "cwd": os.getcwd(), "total": len(got),
            "items": [{"id": i, "sha": sha(t), "head": re.sub(r"\s+", " ", t)[:80], "size": len(squash(t))} for i, t in got]}


def results(path):
    out, problems = {}, []
    for n, line in enumerate(read(path).splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
            r["id"] = str(r["id"])
        except (ValueError, KeyError, TypeError):
            problems.append(f"结果第 {n} 行不是带 id 的 JSON")
            continue
        out[r["id"]] = r  # 同一项重做过，以最后一次为准
    return out, problems


def text_of(r):
    return read(r["file"]) if r.get("file") and os.path.isfile(r["file"]) else str(r.get("out") or "")


# ---- 对数

def source_now(plan):
    """重新从源头数。返回 ({编号: 内容}, 问题)。find 的命中改完就会消失，所以只看清单有没有被动过。"""
    here = os.getcwd()
    try:
        os.chdir(plan["cwd"])
        now = dict(count(plan["kind"], plan["from"], plan.get("key")))
    except (OSError, Bad) as e:
        return {}, [f"源头没法重新数：{e}"]
    finally:
        os.chdir(here)
    old = {i["id"]: i["sha"] for i in plan["items"]}
    if plan["kind"] == "find":
        return now, []
    out = []
    lost = [i for i in now if i not in old]
    if lost:
        out.append(f"清单比源头少 {len(lost)} 项：" + "、".join(lost[:8]))
    gone = [i for i in old if i not in now]
    if gone:
        out.append(f"清单里有 {len(gone)} 项源头没有：" + "、".join(gone[:8]))
    moved = [i for i in now if i in old and sha(now[i]) != old[i]]
    if moved:
        out.append(f"源头有 {len(moved)} 项内容变了，重新 list：" + "、".join(moved[:8]))
    return now, out


def judge(plan, res, now, quote):
    undone, bad = [], []
    for it in plan["items"]:
        r = res.get(it["id"])
        name = f"{it['id']}「{it['head'][:36]}」"
        if r is None:
            undone.append(f"{name}：没做")
            continue
        status = r.get("status", "done")
        if status in ("skip", "fail"):
            undone.append(f"{name}：{'跳过' if status == 'skip' else '做坏了'}，{r.get('why') or '没写原因'}")
            if not str(r.get("why") or "").strip():
                bad.append(f"{name} 没写原因")
        elif status != "done":
            bad.append(f"{name} 的 status 应为 done / skip / fail")
        elif not text_of(r).strip():
            bad.append(f"{name} 说做了，但没有内容")
        elif quote and it["size"] >= 12:
            q, src = squash(str(r.get("quote") or "")), squash(now.get(it["id"], ""))
            if len(q) < min(12, it["size"]):
                bad.append(f"{name} 没有抄原文")
            elif src and q not in src:
                bad.append(f"{name} 抄的话原文里没有：{r['quote'][:40]}")
    extra = [i for i in res if i not in {x["id"] for x in plan["items"]}]
    if extra:
        bad.append(f"结果里有 {len(extra)} 项不在清单上：" + "、".join(extra[:8]))
    return undone, bad


def frame(t):
    """去掉数字和引号里的词，剩下的句架子。"""
    return re.sub(r"\d+|[「“\"'`][^」”\"'`]*[」”\"'`]", "", squash(t))


def doubts(plan, res, now):
    """糊弄的痕迹：[(说明, 涉及的编号)]。不一定错，但要有人看过。"""
    out = []
    done = [(it, text_of(res[it["id"]])) for it in plan["items"]
            if it["id"] in res and res[it["id"]].get("status", "done") == "done"]
    done = [(it, t, len(squash(t))) for it, t in done if t.strip()]
    if len(done) < 6:
        return out
    by_ratio = plan["kind"] == "paras"
    rate = [(it, n / it["size"] if by_ratio else n) for it, _, n in done if not by_ratio or it["size"] >= 40]
    if len(rate) >= 6:
        mid = statistics.median(v for _, v in rate)
        thin = [it["id"] for it, v in rate if v < mid * 0.4]
        if thin:
            out.append((f"{len(thin)} 项明显比别的短", thin))
    if len(rate) >= 12:
        k = len(rate) // 3
        a, b = (statistics.median(v for _, v in part) for part in (rate[:k], rate[-k:]))
        if a and b < a * 0.65:
            out.append((f"越往后越短：后三分之一只有开头的 {b / a:.0%}", [it["id"] for it, _ in rate[-k:]]))
    # 换掉数字和引号里的词还一模一样，多半是套话
    same = {}
    for it, t, n in done:
        if n >= 15 and len(squash(re.sub(r"<[^>]+>|!?\[[^\]]*\]\([^)]*\)", "", t))) >= 15:  # 纯标记不算话
            same.setdefault(frame(t), []).append(it)
    for group in same.values():
        # 源头本来就是同一句，成果一样是应该的
        if len(group) >= 3 and len({frame(now.get(it["id"], it["id"])) for it in group}) > 1:
            out.append((f"{len(group)} 项写的是同一句话", [it["id"] for it in group]))
    if by_ratio:
        copied = [it["id"] for it, t, n in done if n >= 20 and squash(t) == squash(now.get(it["id"], ""))
                  and not re.match(r"\s*(```|~~~|<|!?\[|\|)", t)]
        if copied:
            out.append((f"{len(copied)} 项和原文一字不差", copied))
    spots = []
    for it, _, _ in done:
        q, src = squash(str(res[it["id"]].get("quote") or "")), squash(now.get(it["id"], ""))
        if q and len(src) > 600 and q in src:
            spots.append((it["id"], src.index(q) / len(src)))
    if len(spots) >= 5 and sum(p < 0.15 for _, p in spots) >= len(spots) * 0.8:
        out.append((f"抄的话几乎都来自开头，{len(spots)} 份里有 {sum(p < 0.15 for _, p in spots)} 份，可能没往后读", [i for i, _ in spots]))
    return out


def load(a):
    plan = json.loads(read(a.plan))
    now, off = source_now(plan)
    res, broken = results(a.results)
    return plan, now, off, res, broken


def cmd_list(a):
    if os.path.exists(a.plan) and not a.again:
        raise Bad(f"{a.plan} 已经有了；源头真的变了才用 --again 重数")
    plan = make(a.kind, a.src, a.key)
    pathlib.Path(a.plan).write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"一共 {plan['total']} 项，来自 {a.kind} {' '.join(a.src)}")
    return 0


def cmd_check(a):
    plan, now, off, res, broken = load(a)
    undone, bad = judge(plan, res, now, a.quote)
    bad = off + broken + bad
    total = len(plan["items"])
    print(f"该做 {total} 项（{plan['kind']} {' '.join(plan['from'])}），做完 {total - len(undone)}，没做完 {len(undone)}")
    for title, rows in (("没做完", undone), ("对不上", bad)):
        if rows:
            print(f"\n{title}：")
            for x in rows[:40]:
                print(f"  {x}")
            if len(rows) > 40:
                print(f"  ……还有 {len(rows) - 40} 条")
    ds = doubts(plan, res, now)
    if ds:
        print("\n像是在糊弄，要逐项打开看：")
        for why, ids in ds:
            print(f"  {why}：{'、'.join(ids[:12])}{'……' if len(ids) > 12 else ''}")
        print(f"  交代：{a.seen}" if a.seen.strip() else "  还没交代。看过、该重做的重做，再用 --seen 写明结论")
    if plan["kind"] == "find" and now:
        print(f"\n现在还能搜到 {len(now)} 处：" + "、".join(list(now)[:10]))
    return int(bool(undone or bad or ds and not a.seen.strip()))


def pick(plan, res, now, n):
    """一半从疑点里抽，一半随机。用结果的内容当种子：换不了手气，只能重做。"""
    done = [i["id"] for i in plan["items"] if i["id"] in res and res[i["id"]].get("status", "done") == "done"]
    seed = sha(json.dumps(res, sort_keys=True, ensure_ascii=False))
    order = sorted(done, key=lambda i: sha(seed + i))
    odd = {i for _, ids in doubts(plan, res, now) for i in ids}
    first = [i for i in order if i in odd][: (n + 1) // 2]
    return (first + [i for i in order if i not in first])[:n]


def cmd_draw(a):
    plan, now, _, res, _ = load(a)
    for i in pick(plan, res, now, a.n):
        print(f"\n===== {i}\n--- 源头\n{now.get(i, '（现在找不到了）')[:1500]}\n--- 做出来的\n{text_of(res[i])[:1500]}")
    print("\n逐项看：有没有少意思、说错、空话。有一项不行，说明不只这一项不行。")
    return 0


def cmd_join(a):
    plan, _, off, res, broken = load(a)
    lack = [i["id"] for i in plan["items"] if i["id"] not in res or not text_of(res[i["id"]]).strip()]
    if off or broken or lack:
        raise Bad("；".join(off + broken + ([f"还缺 {len(lack)} 项：{'、'.join(lack[:10])}"] if lack else [])))
    pathlib.Path(a.out).write_text("\n\n".join(text_of(res[i["id"]]).strip("\n") for i in plan["items"]) + "\n", encoding="utf-8")
    print(f"拼好了 {len(plan['items'])} 项")
    return 0


def sections(text):
    """[(标题, 级别, 这一节的内容块)]"""
    out = [("（开头）", 0, [])]
    for b in blocks(text):
        m = re.match(r"(#{1,6})\s+(.*)", b)
        if m:
            out.append((m[2].splitlines()[0][:60], len(m[1]), []))
            b = "\n".join(b.splitlines()[1:])
        if b.strip():
            out[-1][2].append(b)
    return out


def facts(blocks_):
    t = re.sub(r"```.*?```", "", "\n".join(blocks_), flags=re.S)
    urls = re.findall(r"\]\((?!#)([^)\s]+)", t)
    t = re.sub(r"\]\([^)]*\)|<[^>]+>", " ", t)
    return {"段落": sum(not re.match(r"\s*([-*+]|\d+[.)])\s|\||```|~~~", b) for b in blocks_),
            "列表项": len(re.findall(r"^\s*(?:[-*+]|\d+[.)])\s", t, re.M)), "表格行": len(re.findall(r"^\s*\|", t, re.M)),
            "代码块": sum(bool(re.match(r"\s*(```|~~~)", b)) for b in blocks_), "图": t.count("!["),
            "urls": urls,
            # 一位数常被写成"三个"，不算少；字母后面的数字是名字的一部分
            "nums": [n for n in re.findall(r"(?<![A-Za-z\d.])\d+(?:[.,]\d+)*", t) if len(n) > 1]}


def compare_docs(a, b):
    out = []
    x, y = sections(a), sections(b)
    if [s[1] for s in x] != [s[1] for s in y]:
        out.append(f"小节对不上：原文 {len(x) - 1} 节，成品 {len(y) - 1} 节")
        for n, s in enumerate(x):
            if n >= len(y) or y[n][1] != s[1]:
                out.append(f"  从这里开始对不上：原文「{s[0]}」，成品「{y[n][0] if n < len(y) else '没有了'}」")
                break
        else:
            out.append(f"  成品多出来的从「{y[len(x)][0]}」开始")
        fx, fy = [facts([b for s in d for b in s[2]]) for d in (x, y)]
        pairs = [("全文", fx, fy, 0, 0)]
    else:
        size = lambda s: len(squash("".join(s[2])))
        pairs = [(s[0], facts(s[2]), facts(t[2]), size(s), size(t)) for s, t in zip(x, y)]
    ratio = [t / s for *_, s, t in pairs if s >= 80]
    mid = statistics.median(ratio) if len(ratio) >= 4 else None
    for name, f, g, s, t in pairs:
        why = [f"{k} {f[k]}→{g[k]}" for k in ("段落", "列表项", "表格行", "代码块", "图") if g[k] < f[k]]
        left = list(g["nums"])
        lost = [v for v in f["nums"] if not (v in left and not left.remove(v))]
        if lost:
            why.append("少了数字 " + "、".join(lost[:6]))
        if len(g["urls"]) < len(f["urls"]):
            why.append(f"链接 {len(f['urls'])}→{len(g['urls'])}")
        if mid and s >= 80 and t / s < mid * 0.6:
            why.append(f"明显偏短（这节 {t / s:.0%}，通常 {mid:.0%}）")
        if why:
            out.append(f"「{name}」" + "，".join(why))
    return out


def cmd_docs(a):
    out = compare_docs(read(a.a), read(a.b))
    for x in out:
        print(x)
    print(f"{len(out)} 处要看" if out else "每一节都对得上")
    return int(bool(out))


def main(argv=None):
    p = argparse.ArgumentParser(description="对数：该做多少，做了多少，少了哪些")
    s = p.add_subparsers(dest="cmd", required=True)
    c = s.add_parser("list")
    c.add_argument("plan")
    c.add_argument("kind", choices=("paras", "lines", "files", "rows", "find"))
    c.add_argument("src", nargs="+")
    c.add_argument("--key")
    c.add_argument("--again", action="store_true")
    for name in ("check", "draw", "join"):
        c = s.add_parser(name)
        c.add_argument("plan")
        c.add_argument("results")
        if name == "check":
            c.add_argument("--quote", action="store_true")
            c.add_argument("--seen", default="")
        elif name == "draw":
            c.add_argument("-n", type=int, default=5)
        else:
            c.add_argument("out")
    c = s.add_parser("docs")
    c.add_argument("a")
    c.add_argument("b")
    a = p.parse_args(argv)
    try:
        return globals()[f"cmd_{a.cmd}"](a)
    except (Bad, ValueError, KeyError) as e:
        print(f"错误：{e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
