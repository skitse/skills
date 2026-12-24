#!/usr/bin/env python3
"""核对提示词有没有漏掉量出来的东西，有没有写进没看见的东西。

  cover.py 目录            # 目录里要有 measure.json、prompt.md、coverage.tsv

coverage.tsv 一行一件事，用制表符分开：
  E01<TAB>use<TAB>从 prompt.md 里原样抄来的一句
  E02<TAB>drop<TAB>为什么不写
  E03<TAB>same<TAB>E01            # 和 E01 是同一件事，或是它在下一轮循环里的重复
measure.json 里的每个事件都要有一行。自己看出来的细节用 D01、D02… 编号，也写进来。
退出码：0 没问题，1 有要改的，2 用法不对。
"""
import json, os, re, sys

VAGUE = ("高级感", "酷炫", "炫酷", "震撼", "质感十足", "丝滑", "流畅自然", "精美", "大气", "氛围感", "科技感", "电影感",
         "栩栩如生", "stunning", "sleek", "beautiful", "cinematic", "high-quality", "high quality", "masterpiece",
         "premium", "modern look", "smooth animation", "eye-catching", "8k")
HEX = re.compile(r"#[0-9a-fA-F]{6}\b")
NUM = re.compile(r"\d")
flat = lambda s: re.sub(r"\s+", "", s)
rgb = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def check(d):
    M = json.load(open(os.path.join(d, "measure.json")))
    prompt = open(os.path.join(d, "prompt.md"), encoding="utf-8").read()
    bad, note, rows = [], [], {}
    for n, l in enumerate(open(os.path.join(d, "coverage.tsv"), encoding="utf-8"), 1):
        l = l.rstrip("\n")
        if not l.strip() or l.startswith("#"):
            continue
        p = [x.strip() for x in l.split("\t")]
        if len(p) != 3 or p[1] not in ("use", "drop", "same") or not p[2]:
            bad.append(f"第 {n} 行格式不对，要三栏：编号、use / drop / same、原句 / 理由 / 另一个编号")
            continue
        if p[0] in rows:
            bad.append(f"{p[0]} 写了两行")
        rows[p[0]] = p
    P, quotes = flat(prompt), {}
    ev = {e["id"]: e for e in M.get("events", [])}
    for i, e in ev.items():
        if i not in rows:
            bad.append(f"{i} 没交代：{e['start']:.2f}-{e['end']:.2f}s {e['kind']} {e.get('moves', '')}")
    for i, (_, how, text) in rows.items():
        if i not in ev and not re.fullmatch(r"D\d+", i):
            bad.append(f"{i} 不在 measure.json 里")
        if how == "same":
            if text == i or rows.get(text, [0, "same"])[1] == "same":
                bad.append(f"{i} 说和 {text} 一样，但 {text} 自己没有交代清楚")
            continue
        if how == "drop":
            if len(text) < 6:
                bad.append(f"{i} 不写的理由太短：{text}")
            continue
        if flat(text) not in P:
            bad.append(f"{i} 抄来的句子不在 prompt.md 里：{text[:40]}")
        elif len(flat(text)) < 8:
            bad.append(f"{i} 抄来的句子太短，看不出写了什么：{text}")
        if i in ev and not NUM.search(text):
            bad.append(f"{i} 是量出来的，提示词那句却没有数字：{text[:40]}")
        quotes.setdefault(flat(text), []).append(i)
    for q, ids in quotes.items():
        if len(ids) > 4:
            note.append(f"{len(ids)} 件事指着同一句，确认它真的都说到了：{'、'.join(ids[:8])}")
    same = [i for i in ev if i in rows and rows[i][1] == "same"]
    if same:
        note.append(f"{len(same)} 件说是重复的，确认提示词写了重复几轮、每轮从几秒开始")
    drops = [i for i in ev if i in rows and rows[i][1] == "drop"]
    if len(ev) >= 5 and len(drops) > len(ev) / 2:
        note.append(f"{len(ev)} 件事里有 {len(drops)} 件选择不写，交付时要跟用户说")
    if not any(re.fullmatch(r"D\d+", i) for i in rows):
        bad.append("没有一条 D 开头的细节。脚本只看得出哪里在变，形状、材质、文字、层次要自己看图写")
    pal = [rgb(c["hex"]) for p in M.get("palette", []) for c in p["colors"]]
    if pal:
        for h in sorted(set(HEX.findall(prompt))):
            if min(max(abs(a - b) for a, b in zip(rgb(h), c)) for c in pal) > 26:
                note.append(f"{h} 和量到的颜色都对不上。小面积的颜色可能没量到，放大原图取一次色再定")
    low = prompt.lower()
    hit = [w for w in VAGUE if w in low]
    if hit:
        note.append("这些词没法照着做，换成看得见的东西：" + "、".join(hit))
    if not re.search(r"没看清|不确定|看不到|推测|unknown|not visible|assum", prompt, re.I):
        bad.append("prompt.md 没写哪些是推测、哪些看不到。照做的人会把猜的当成真的")
    return bad, note, len(ev), len(rows)


def main():
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 2
    miss = [f for f in ("measure.json", "prompt.md", "coverage.tsv") if not os.path.exists(os.path.join(sys.argv[1], f))]
    if miss:
        print("缺文件：" + "、".join(miss))
        return 2
    bad, note, ne, nr = check(sys.argv[1])
    for b in bad:
        print("要改  " + b)
    for n in note:
        print("看一眼  " + n)
    print(f"量到 {ne} 件，交代了 {nr} 行，要改 {len(bad)} 处")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
