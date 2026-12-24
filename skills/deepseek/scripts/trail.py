#!/usr/bin/env python3
"""查一次深挖的记录：有没有原地打转，哪些发现站不住。只用标准库，不联网。

    trail.py 记录.jsonl

记录一行一个 JSON，三种，边做边记：
  表面  {"base": "网址或说法"}                     先用普通搜索搜一遍，人人都能看到的
  搜    {"q": "词", "door": "入口", "from": "猜" 或 "从哪条结果里看到的", "got": "有|空|没问成", "new": true|false}
        new：这次有没有带来新的事实、新的叫法或新的去处
  发现  {"find": "一句话", "url": "原始出处", "quote": "原话", "date": "出处日期", "changes": "改变哪个决定", "against": "怎么试着推翻它，结果如何"}
        是价格的，另加 "price": "多少" 和 "terms": "标价还是成交、数量、含不含税和运费、一次还是一年"
        自己推出来的，另加 "inferred": "从哪几条推的"

报两类：
  要改    发现缺东西，或者出处就在表面那一批里
  留意    换皮重搜，后半程还在用自己猜的词，入口太单一，没问成的入口，还没挖到底就停
退出码：0 没有要改的，1 有，2 读不了。
"""
import json
import re
import sys

SAME = 0.8
MUST = {"url": "出处", "quote": "原话", "date": "出处日期", "changes": "改变哪个决定", "against": "反证"}


def bits(s):
    s = s.lower()
    han = re.findall(r"[\u3040-\u30ff\u4e00-\u9fff\u0e00-\u0e7f]+", s)
    grams = {h[i:i + 2] for h in han for i in range(max(1, len(h) - 1))}
    return grams | set(re.findall(r"[a-z0-9]+", s))


def alike(a, b):
    a, b = bits(a), bits(b)
    return bool(a and b) and len(a & b) / len(a | b) >= SAME


def bare(u):
    return re.sub(r"^https?://(www\.)?|[#?].*$", "", str(u).strip().lower()).rstrip("/")


def check(rows):
    fix, note = [], []
    base = {bare(r["base"]) for r in rows if "base" in r}
    asks = [r for r in rows if "q" in r]
    finds = [r for r in rows if "find" in r]
    if not base:
        fix.append("没有记表面那一批，没法证明挖到的东西更深")
    for r in finds:
        lack = [zh for k, zh in MUST.items() if not str(r.get(k) or "").strip() and not (k in ("url", "quote", "date") and r.get("inferred"))]
        if r.get("price") and not str(r.get("terms") or "").strip():
            lack.append("价格口径")
        if lack:
            fix.append(f"「{r['find'][:40]}」缺：{'、'.join(lack)}")
        if r.get("url") and bare(r["url"]) in base:
            fix.append(f"「{r['find'][:40]}」的出处就在表面那一批里")
    for i, r in enumerate(asks):
        twin = next((p for p in asks[:i] if p.get("door") == r.get("door") and alike(p["q"], r["q"])), None)
        if twin:
            note.append(f"换皮重搜（{r.get('door')}）：{twin['q']} → {r['q']}")
    late = asks[len(asks) // 2:]
    guess = [r for r in late if str(r.get("from") or "猜").strip() in ("猜", "guess")]
    if len(late) >= 3 and len(guess) * 2 > len(late):
        note.append(f"后半程 {len(late)} 次搜索里 {len(guess)} 次还在用自己猜的词，没有跟着结果走")
    doors = {str(r.get("door")) for r in asks if r.get("got") != "没问成"}
    if len(asks) >= 4 and len(doors) < 3:
        note.append(f"只问成了 {len(doors)} 种入口")
    shut = sorted({str(r.get("door")) for r in asks if r.get("got") == "没问成"} - doors)
    if shut:
        note.append("一直没问成，交付时要写明：" + "、".join(shut))
    tail = [r for r in asks if r.get("got") != "没问成"][-3:]
    if any(r.get("new") for r in tail):
        note.append("最后三次搜索还有新东西，可能没到底")
    return fix, note, len(asks), len(finds)


def main(argv):
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv and argv[0] in ("-h", "--help") else 2
    try:
        with open(argv[0], encoding="utf-8") as f:
            rows = [json.loads(x) for x in f if x.strip()]
        if not all(isinstance(r, dict) and ({"base", "q", "find"} & r.keys()) for r in rows) or not rows:
            raise ValueError("每行要有 base、q、find 之一")
    except (OSError, ValueError) as e:
        print(f"读不了：{e}", file=sys.stderr)
        return 2
    fix, note, a, b = check(rows)
    print(f"{a} 次搜索，{b} 条发现")
    for head, xs in (("要改", fix), ("留意", note)):
        for x in xs:
            print(f"{head}  {x}")
    return int(bool(fix))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
