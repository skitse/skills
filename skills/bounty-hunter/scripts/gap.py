#!/usr/bin/env python3
"""在一份作品或软件包清单里查重。只用标准库，不联网。

    gap.py 清单.json 点子.txt --canary 正则

清单：JSON 数组，或某个键下是数组的对象（自动找最长的）。每一项的所有文字都会被搜。
点子.txt：一行一个，「名字 | 正则 | 正则 …」，每个正则是一种叫法，不分大小写。
--canary：一个你确定清单里有的东西。它搜不到，说明清单或搜法坏了，结果不能信。

零命中只说明这几种叫法没搜到。叫法少于三种的会标出来。描述里不写的功能这里查不到，还要去代码里搜。
退出码：0 查完，1 有点子叫法不够，2 查不成。
"""
import argparse
import json
import re
import sys

NEED = 3


def text(x):
    if isinstance(x, dict):
        return " ".join(text(v) for v in x.values())
    if isinstance(x, list):
        return " ".join(text(v) for v in x)
    return "" if x is None or isinstance(x, bool) else str(x)


def items(data):
    if isinstance(data, dict):
        lists = [v for v in data.values() if isinstance(v, list)]
        data = max(lists, key=len) if lists else []
    return data if isinstance(data, list) else []


def label(x):
    if not isinstance(x, dict):
        return text(x)[:100]
    name = next((x[k] for k in ("name", "title", "fullName", "id") if x.get(k)), "?")
    return f"{name}  {text(x.get('description') or x.get('summary'))[:90]}"


def search(catalog, patterns):
    rs = [re.compile(p, re.I) for p in patterns]
    return [[i for i, (_, t) in enumerate(catalog) if r.search(t)] for r in rs]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("catalog")
    ap.add_argument("ideas")
    ap.add_argument("--canary", required=True)
    ap.add_argument("--show", type=int, default=6)
    a = ap.parse_args(argv)
    try:
        with open(a.catalog, encoding="utf-8") as f:
            cat = [(x, text(x)) for x in items(json.load(f))]
        with open(a.ideas, encoding="utf-8-sig") as f:
            ideas = [[p.strip() for p in line.split(" | ")] for line in f if line.strip() and not line.startswith("#")]
        if not search(cat, [a.canary])[0]:
            raise ValueError(f"清单里搜不到 {a.canary}，共 {len(cat)} 项。清单或搜法有问题，先修好再查。")
        if not ideas:
            raise ValueError("点子文件是空的")
        results = [(i[0], [p for p in i[1:] if p], search(cat, [p for p in i[1:] if p])) for i in ideas]
    except (OSError, ValueError, re.error) as e:
        print(f"查不成：{e}", file=sys.stderr)
        return 2
    print(f"清单共 {len(cat)} 项")
    thin = False
    for name, pats, hits in results:
        found = list(dict.fromkeys(i for h in hits for i in h))
        few = len(set(pats)) < NEED
        thin |= few
        print(f"\n{name}：{len(found)} 个" + (f"  ? 只用了 {len(set(pats))} 种叫法，至少 {NEED} 种" if few else ""))
        for i in found[:a.show]:
            print("  " + label(cat[i][0]))
        if len(found) > a.show:
            print(f"  还有 {len(found) - a.show} 个")
    return 1 if thin else 0


if __name__ == "__main__":
    sys.exit(main())
