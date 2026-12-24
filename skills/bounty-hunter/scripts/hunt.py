#!/usr/bin/env python3
"""给比赛排个先后。只用标准库，不联网。

    hunt.py --template > 比赛.csv     表头和说明
    hunt.py 比赛.csv [--today 2027-01-05] [--json]

随机期望 = 奖金总额 ÷ 会提交的人数，也就是水平和大家一样时平均能拿多少。
它不是胜率预测。没有依据的数会标出来，不会替你猜。
退出码：0 正常，1 有没依据或过期的数，2 表有错。
"""
import argparse
import csv
import datetime as dt
import json
import re
import sys

FIELDS = ["name", "deadline", "floor", "floor_if", "prizes", "submitters", "submitters_from", "hours", "cost", "checked", "official"]
HELP = {
    "name": "比赛", "deadline": "截止 YYYY-MM-DD，不知道留空", "floor": "低保现金（元）；券和额度写进 floor_if",
    "floor_if": "低保的条件", "prizes": "一个人最多拿一份的奖，如 12000x2;6000x4", "submitters": "估计会提交的数量，不知道留空",
    "submitters_from": "这个数哪来的", "hours": "做到低保要几小时", "cost": "差旅等花费（元）", "checked": "核对日期",
    "official": "规则在官方页面核对过吗 1/0"}
STALE = 14


def money(s):
    s = (s or "").strip()
    if not s:
        return 0.0
    total = 0.0
    for part in re.split(r"[;；]", s):
        if not part.strip():
            continue
        m = re.fullmatch(r"\s*([\d.]+)\s*[xX×*]\s*(\d+)\s*", part)
        if not m:
            raise ValueError(f"奖金看不懂：{part.strip()}（要写成 金额x名额）")
        total += float(m[1]) * int(m[2])
    return total


def num(s, what):
    s = (s or "").strip()
    if not s:
        return None
    v = float(s)
    if not 0 <= v < float("inf"):
        raise ValueError(f"{what} 不能是 {s}")
    return v


def day(s):
    return dt.date.fromisoformat(s.strip()) if (s or "").strip() else None


def judge(row, today):
    flags = []
    floor, field = num(row["floor"], "低保") or 0, num(row["submitters"], "提交数")
    hours, cost = num(row["hours"], "工时"), num(row["cost"], "花费") or 0
    pool, end, checked = money(row["prizes"]), day(row["deadline"]), day(row["checked"])
    left = (end - today).days if end else None
    if left is None:
        flags.append("截止时间不知道")
    if floor and not row["floor_if"].strip():
        flags.append("低保没写条件")
    if pool and not field:
        flags.append("不知道有多少人交，算不出期望")
    elif field and not row["submitters_from"].strip():
        flags.append("提交数没有出处")
    if not hours:
        flags.append("没估工时")
    if row["official"].strip() != "1":
        flags.append("没在官方页面核对")
    if not checked or not 0 <= (today - checked).days <= STALE:
        flags.append(f"核对日期不在最近 {STALE} 天内")
    ev = None if not field else min(pool / max(field, 1), pool)
    sure = "official" if row["official"].strip() == "1" and row["floor_if"].strip() else "unsure"
    return {"name": row["name"].strip(), "days_left": left, "floor_net": floor - cost, "floor_sure": sure == "official",
            "floor_per_hour": round((floor - cost) / hours, 1) if hours else None,
            "random_ev": round(ev) if ev is not None else None, "closed": left is not None and left < 0, "flags": flags}


def order(r):
    return (r["closed"], not (r["floor_sure"] and r["floor_net"] > 0),
            -((r["floor_per_hour"] or 0) if r["floor_sure"] else 0), -(r["random_ev"] or 0))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--template", action="store_true")
    ap.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.template:
        print(",".join(FIELDS))
        print("\n".join(f"# {k}：{v}" for k, v in HELP.items()))
        return 0
    if not a.csv:
        ap.error("要给一个 csv")
    rows, bad = [], False
    try:
        with open(a.csv, encoding="utf-8-sig", newline="") as f:
            rd = csv.DictReader(x for x in f if not x.startswith("#"))
            miss = set(FIELDS) - set(rd.fieldnames or [])
            if miss:
                raise ValueError("缺列：" + "、".join(sorted(miss)))
            for n, row in enumerate(rd, 1):
                try:
                    rows.append(judge({k: row.get(k) or "" for k in FIELDS}, a.today))
                except ValueError as e:
                    bad = True
                    print(f"第 {n} 场 {row.get('name')}：{e}", file=sys.stderr)
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 2
    if not rows:
        print("表里没有比赛", file=sys.stderr)
        return 2
    rows.sort(key=order)
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        show = lambda v, u="": "不知道" if v is None else f"{v:g}{u}"
        for r in rows:
            print(f"\n{r['name']}{'（已截止）' if r['closed'] else ''}")
            print(f"  剩 {show(r['days_left'], ' 天')}｜低保净得 {show(r['floor_net'], ' 元')}｜每小时 {show(r['floor_per_hour'], ' 元')}｜随机期望 {show(r['random_ev'], ' 元')}")
            for x in r["flags"]:
                print("  ? " + x)
    return 2 if bad else 1 if any(r["flags"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
