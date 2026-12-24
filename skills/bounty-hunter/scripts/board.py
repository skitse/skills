#!/usr/bin/env python3
"""多场比赛的状态和关卡。只用标准库，不联网。

    board.py add   board.json 编号 --name 名字 --deadline 2027-01-31
    board.py check board.json [--today 日期]   哪里不合格
    board.py next  board.json [--today 日期]   下一件该做的事，只给一件
    board.py list  board.json

用户说了先打哪类，就给那几场写 priority：1、2、3。
每场的 stage：线索 核对 点子 批准 在做 验过 已交 结果；不打了写 放弃（要 reason）。
批准和已交只认默认分支上的记录：用户合并了才算。--trust-local 只给没有远程仓库的本地用。
退出码：0 正常，1 有不合格的，2 用法或文件有错。
它查的是有没有写、谁写的、文件在不在，查不出写得真不真；有权直接推默认分支的人也能绕过它。
"""
import argparse
import datetime as dt
import json
import pathlib
import subprocess
import sys

STAGES = ["线索", "核对", "点子", "批准", "在做", "验过", "已交", "结果"]
NEED = {
    "核对": {"official": "官方规则网址", "checked": "核对日期", "ai_rule": "AI 使用规则", "entry_rule": "一人几份、要不要新做、谁来写"},
    "点子": {"idea": "一句话点子", "names_searched": "查重用过的叫法（至少 3 个）", "risk_test": "最险一步的结果"},
    "批准": {"approved": "用户原话"},
    "在做": {"accept": "验收条件", "builder": "谁在做"},
    "验过": {"verifier": "谁验的", "proof": "证据文件"},
    "已交": {"submitted": "用户原话或投稿链接"},
    "结果": {"result": "结果和原因"},
}
TODO = {
    "线索": "读官方规则，补齐：官方网址、核对日期、AI 规则、参赛限制",
    "核对": "按 transfer.md 和 ideas.md 出点子，查重，试最险的一步",
    "点子": "等用户批准：把卡片写清楚，合并进默认分支才算批准",
    "批准": "写验收条件，做出第一个能跑的小步",
    "在做": "接着做下一小步；都做到了就换一个没参与的 agent 从干净环境重跑",
    "验过": "等用户投稿：备齐材料，列出用户要点的每一步",
    "已交": "查结果，写回 contests.md",
}
WAIT = {"点子", "验过"}
MAX_ACTIVE = 2
STALE = 14


def rank(e):
    return STAGES.index(e["stage"]) if e.get("stage") in STAGES else -1


def on_main(path):
    """默认分支上的那份；没有就返回 None。"""
    p = pathlib.Path(path).resolve()

    def git(*a):
        r = subprocess.run(["git", "-C", str(p.parent), *a], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else None
    top = git("rev-parse", "--show-toplevel")
    ref = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD") or ("origin/main" if git("rev-parse", "-q", "--verify", "origin/main") else None)
    if not top or not ref:
        return None
    s = git("show", f"{ref}:{p.relative_to(pathlib.Path(top).resolve()).as_posix()}")
    return json.loads(s) if s else None


def problems(board, base, main, today):
    out = []
    for k, e in board.items():
        say = lambda m: out.append(f"{k}：{m}")
        if e.get("stage") == "放弃":
            if not e.get("reason"):
                say("放弃了但没写原因")
            continue
        r = rank(e)
        if r < 0:
            say(f"不认识的 stage：{e.get('stage')}")
            continue
        for s in STAGES[1:r + 1]:
            for f, label in NEED[s].items():
                if not e.get(f):
                    say(f"到了“{e['stage']}”，缺{label}（{f}）")
        if r >= 2 and len({str(x).strip().lower() for x in e.get("names_searched") or []}) < 3:
            say("查重少于 3 种叫法")
        for s, f in (("批准", "approved"), ("已交", "submitted")):
            if main is not None and r >= STAGES.index(s) and e.get(f) and (main.get(k) or {}).get(f) != e[f]:
                say(f"“{s}”还没合并进默认分支，不算数")
        if main is not None and r >= 3 and (main.get(k) or {}).get("approved") and main[k].get("idea") != e.get("idea"):
            say("点子和用户批准的那个不一样了")
        if r >= 5 and e.get("verifier") and e["verifier"] == e.get("builder"):
            say("验的人就是做的人")
        if r >= 5:
            for f in e.get("proof") or []:
                p = base / f
                if not p.is_file() or p.stat().st_size == 0:
                    say(f"证据文件不存在或是空的：{f}")
        try:
            if e.get("deadline") and r < 6 and dt.date.fromisoformat(e["deadline"]) < today:
                say("已经截止，还没交")
            if e.get("checked") and r < 6 and not 0 <= (today - dt.date.fromisoformat(e["checked"])).days <= STALE:
                say(f"规则核对日期不在最近 {STALE} 天内，重新看一遍官网")
        except ValueError as x:
            say(f"日期看不懂：{x}")
    act = [k for k, e in board.items() if e.get("stage") in ("批准", "在做")]
    if len(act) > MAX_ACTIVE:
        out.append(f"同时在做 {len(act)} 场，超过 {MAX_ACTIVE} 场：{'、'.join(act)}")
    return out


def num(v):
    return v if type(v) is int else 99


def pick(board, today):
    """先推进已批准的，再按 priority（1 最先，不写排最后），再按截止时间；等用户的单独列。"""
    live = [(k, e) for k, e in board.items() if e.get("stage") in TODO
            and not (e.get("deadline") and e["deadline"] < today.isoformat() and rank(e) < 6)]
    key = lambda x: (x[1]["stage"] not in ("批准", "在做"), x[1]["stage"] == "已交", num(x[1].get("priority")), x[1].get("deadline") or "9999", -rank(x[1]))
    todo = sorted((x for x in live if x[1]["stage"] not in WAIT), key=key)
    return (todo[0] if todo else None), sorted((x for x in live if x[1]["stage"] in WAIT), key=key)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["add", "check", "next", "list"])
    ap.add_argument("file")
    ap.add_argument("id", nargs="?")
    ap.add_argument("--name")
    ap.add_argument("--deadline", type=dt.date.fromisoformat)
    ap.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    ap.add_argument("--trust-local", action="store_true")
    a = ap.parse_args(argv)
    path = pathlib.Path(a.file)
    try:
        board = json.loads(path.read_text(encoding="utf-8")) if path.exists() or a.cmd != "add" else {}
        if not isinstance(board, dict) or not all(isinstance(e, dict) for e in board.values()):
            raise ValueError("board.json 应该是 {编号: {…}}")
        base_main = None if a.trust_local else on_main(path)
    except (OSError, ValueError) as e:
        print(f"读不了 {path}：{e}", file=sys.stderr)
        return 2
    if a.cmd == "add":
        if not a.id or not a.name or a.id in board:
            print("要给编号和 --name，编号不能重复", file=sys.stderr)
            return 2
        board[a.id] = {"name": a.name, "stage": "线索", "deadline": a.deadline.isoformat() if a.deadline else ""}
        path.write_text(json.dumps(board, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 0
    if a.cmd == "list":
        for k, e in sorted(board.items(), key=lambda x: (-rank(x[1]), x[1].get("deadline") or "9999")):
            print(f"{e.get('stage')}｜{k}｜{e.get('name')}｜截止 {e.get('deadline') or '不知道'}｜{e.get('idea') or ''}")
        return 0
    bad = problems(board, path.parent, base_main, a.today)
    if base_main is None and not a.trust_local and any(rank(e) >= 3 for e in board.values()):
        bad.append("读不到默认分支上的 board.json，没法确认批准是不是用户给的")
    if a.cmd == "check":
        print("\n".join(bad) if bad else f"{len(board)} 场，没有问题")
        return 1 if bad else 0
    if bad:
        print("先修好这些：\n" + "\n".join(bad))
        return 1
    one, wait = pick(board, a.today)
    print(f"{one[0]}（{one[1]['stage']}）：{TODO[one[1]['stage']]}" if one else "没有 agent 能做的事")
    for k, e in wait:
        print(f"等用户｜{k}：{TODO[e['stage']]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
