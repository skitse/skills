#!/usr/bin/env python3
"""记录和统计 AI 回答里有没有你。只用标准库，不联网，不替你提问。

    visibility.py new 问题.txt --engines ChatGPT,豆包 --runs 5 > 记录.csv
        问题一行一个。行首写「对照：」的是对照题，用来发现引擎或测法本身变了。
    visibility.py report 记录.csv
    visibility.py compare 改之前.csv 改之后.csv      只比两边都有的问题和引擎

每次提问填一行：mentioned 提到你、cited 链接到你、recommended 在推荐名单里，填 1 或 0。
没采到就留空，不要填 0。

同一个问题反复问，结果彼此相关，所以按「题」算误差，不按「次」算。多问几次能让每题更准，
但代替不了多出几道题。
"""
import argparse
import csv
import random
import sys
from collections import defaultdict

FIELDS = ["date", "engine", "group", "prompt", "run", "mentioned", "cited", "recommended", "competitors", "sources"]
METRICS = [("mentioned", "提到"), ("cited", "引用"), ("recommended", "推荐")]
MIN_PROMPTS = 10


def new(path, engines, runs, out):
    w = csv.DictWriter(out, FIELDS)
    w.writeheader()
    with open(path, encoding="utf-8-sig") as f:
        prompts = list(dict.fromkeys(x.strip() for x in f if x.strip()))
    if not prompts:
        sys.exit("问题文件是空的")
    for engine in engines:
        for p in prompts:
            control = p.startswith(("对照：", "对照:"))
            for r in range(1, runs + 1):
                w.writerow({"engine": engine, "group": "对照" if control else "核心",
                            "prompt": p[3:].strip() if control else p, "run": r})


def load(path):
    """返回 {(引擎, 组): {指标: {问题: [0/1…]}}} 和没填的行数。"""
    data, blank = defaultdict(lambda: defaultdict(lambda: defaultdict(list))), 0
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f)
        missing = {"engine", "prompt", "mentioned"} - set(rows.fieldnames or [])
        if missing:
            sys.exit(f"{path} 缺少列：{'、'.join(sorted(missing))}")
        for i, row in enumerate(rows, 2):
            got = False
            for m, _ in METRICS:
                v = (row.get(m) or "").strip()
                if not v:
                    continue
                if v not in ("0", "1"):
                    sys.exit(f"{path} 第 {i} 行 {m} 填了「{v}」，只能是 1、0 或留空")
                data[(row["engine"].strip(), (row.get("group") or "核心").strip())][m][row["prompt"].strip()].append(int(v))
                got = True
            blank += not got
    return data, blank


def mean(xs):
    return sum(xs) / len(xs)


def wilson(p, n, z=1.96):
    """以题数为样本量，偏保守。"""
    d = 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / d
    return max(0.0, mid - half), min(1.0, mid + half)


def paired(diffs, times=4000):
    rnd = random.Random(1)
    means = sorted(mean(rnd.choices(diffs, k=len(diffs))) for _ in range(times))
    return means[int(times * 0.025)], means[int(times * 0.975) - 1]


def report(path):
    data, blank = load(path)
    if not data:
        sys.exit("一条填好的记录都没有")
    for (engine, group), metrics in sorted(data.items()):
        print(f"\n{engine}｜{group}")
        for m, name in METRICS:
            if m not in metrics:
                continue
            per = [mean(v) for v in metrics[m].values()]
            runs = [len(v) for v in metrics[m].values()]
            lo, hi = wilson(mean(per), len(per))
            wobble = sum(0 < x < 1 for x in per)
            few = "，题太少，只当线索" if len(per) < MIN_PROMPTS else ""
            print(f"  {name} {mean(per):.0%}（大约 {lo:.0%} 到 {hi:.0%}；{len(per)} 题，每题 {min(runs)}–{max(runs)} 次{few}）"
                  f"；{wobble} 题时有时无")
        if any(len(v) < 3 for v in metrics["mentioned"].values()):
            print("  有的题不到 3 次：同一题两次的答案常常不一样，补够再下结论")
    if blank:
        print(f"\n{blank} 行没填，没算进去")


def compare(a_path, b_path):
    (a, _), (b, _) = load(a_path), load(b_path)
    shared = sorted(set(a) & set(b))
    if not shared:
        sys.exit("两份记录没有相同的引擎和分组，不能比")
    moved = []
    for key in shared:
        print(f"\n{key[0]}｜{key[1]}")
        for m, name in METRICS:
            both = sorted(set(a[key][m]) & set(b[key][m]))
            if not both:
                continue
            dropped = len(set(a[key][m]) ^ set(b[key][m]))
            diffs = [mean(b[key][m][p]) - mean(a[key][m][p]) for p in both]
            before, after = mean([mean(a[key][m][p]) for p in both]), mean([mean(b[key][m][p]) for p in both])
            line = f"  {name} {before:.0%} → {after:.0%}（{len(both)} 题"
            line += f"，另有 {dropped} 题只有一边有，没比）" if dropped else "）"
            if len(both) < MIN_PROMPTS:
                print(line + f"：不到 {MIN_PROMPTS} 题，不下结论")
                if key[1] == "对照" and abs(after - before) >= 0.2:
                    moved.append(key[0])
                continue
            lo, hi = paired(diffs)
            sure = lo > 0 or hi < 0
            print(line + f"：变化大约 {lo:+.0%} 到 {hi:+.0%}，" + ("有变化" if sure else "看不出变化"))
            if key[1] == "对照" and sure:
                moved.append(key[0])
    for e in dict.fromkeys(moved):
        print(f"\n注意：{e} 的对照题也变了，多半是引擎或测法变了，别把核心题的变化算成你的功劳")
    print("\n这里只能说「变没变」。要说「因为改了页面才变」，还得有没改的同类页面一起比。")


def main(argv=None, out=sys.stdout):
    p = argparse.ArgumentParser(description="AI 回答可见度的记录和统计")
    s = p.add_subparsers(dest="cmd", required=True)
    n = s.add_parser("new")
    n.add_argument("prompts")
    n.add_argument("--engines", required=True)
    n.add_argument("--runs", type=int, default=5)
    s.add_parser("report").add_argument("file")
    c = s.add_parser("compare")
    c.add_argument("before")
    c.add_argument("after")
    a = p.parse_args(argv)
    if a.cmd == "new":
        engines = [e.strip() for e in a.engines.replace("，", ",").split(",") if e.strip()]
        new(a.prompts, engines, max(1, a.runs), out)
    elif a.cmd == "report":
        report(a.file)
    else:
        compare(a.before, a.after)


if __name__ == "__main__":
    main()
