#!/usr/bin/env python3
"""查一个 skill 的出处从上次记录到现在变了什么。只读，要装好并登录 gh。

    upstream.py <skill 目录> [...]      查这几个
    upstream.py --all <skills 根目录>   查底下所有 skill
    --json                              给程序读

认两种写法，都在 skill 的出处文件里（SOURCES.md、references/、evidence/ 下的 .md）：
    同一行里先写 GitHub 仓库、后写提交号    → 比较那个提交到现在的改动
    「复查：2027-02-01」                    → 到期就列出来

退出码：0 没有要看的，1 有改动或到期，2 有出处没查成（不等于没变）。
"""
import argparse
import concurrent.futures as cf
import datetime
import json
import pathlib
import re
import subprocess
import sys

URL = re.compile(r"github\.com/([\w.-]+/[\w.-]+)")
BARE = re.compile(r"(?<![\w./-])([A-Za-z0-9][\w-]*/[\w.-]*[A-Za-z][\w.-]*)")
# 至少一个数字和一个字母，免得把日期或英文词当成提交号
SHA = re.compile(r"(?<![\w-])(?=[0-9a-f]*\d)(?=\d*[a-f])([0-9a-f]{7,40})(?![\w-])", re.A)
DUE = re.compile(r"复查[：:]\s*(20\d\d-\d\d-\d\d)")
SKIP = re.compile(r"\.(png|jpe?g|gif|svg|webp|mp4|lock)$|(^|/)(assets|tests?|evals?|\.github)/", re.I)


def note_files(skill):
    files = [skill / "SOURCES.md"]
    for sub in ("references", "evidence"):
        files += sorted((skill / sub).glob("*.md"))
    return [f for f in files if f.is_file()]


def parse(text):
    """返回 ({仓库: 提交号}, [没写提交号的仓库], [(复查日期, 那一行)])。"""
    pinned, seen, due = {}, set(), []
    for line in text.splitlines():
        for m in DUE.finditer(line):
            due.append((m[1], line.strip(" -|")[:160]))
        seen.update(r.removesuffix(".git").rstrip(".") for r in URL.findall(line))
        # 仓库写在前、提交号跟在后，才算一对；网址里的十六进制不算提交号
        plain = re.sub(r"https?://github\.com/([\w.-]+/[\w.-]+)[^\s)）>\]，]*", r" \1 ", line)
        plain = re.sub(r"https?://[^\s)）>\]，]+", " ", plain)
        for sha in SHA.finditer(plain):
            before = BARE.findall(plain[:sha.start()])
            if before:
                pinned.setdefault(before[-1].removesuffix(".git").rstrip("."), sha[1])
    return pinned, sorted(seen - set(pinned)), due


def gh(path):
    p = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=40)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout).strip().splitlines()[0][:160])
    return json.loads(p.stdout)


def compare(repo, sha, get=gh):
    try:
        info = get(f"repos/{repo}")
        diff = get(f"repos/{repo}/compare/{sha}...{info['default_branch']}")
    except Exception as e:
        return {"repo": repo, "since": sha, "error": str(e) or type(e).__name__}
    files = [f["filename"] for f in diff.get("files", []) if not SKIP.search(f["filename"])]
    files.sort(key=lambda f: (not f.endswith(".md"), f))
    return {"repo": repo, "since": sha, "commits": diff["total_commits"], "files": files,
            "archived": info.get("archived", False),
            "now": info["full_name"] if info["full_name"].lower() != repo.lower() else None,
            "license": (info.get("license") or {}).get("spdx_id"),
            "truncated": len(diff.get("files", [])) >= 300}


def check(skill, today, get=gh):
    text = "\n".join(f.read_text(encoding="utf-8", errors="replace") for f in note_files(skill))
    pinned, loose, due = parse(text)
    with cf.ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(lambda kv: compare(*kv, get=get), pinned.items()))
    return {"skill": skill.name, "sources": rows, "unpinned": loose,
            "due": [d for d in due if d[0] <= today]}


def show(r):
    changed = [s for s in r["sources"] if s.get("commits")]
    failed = [s for s in r["sources"] if "error" in s]
    same = len(r["sources"]) - len(changed) - len(failed)
    print(f"\n{r['skill']}：有改动 {len(changed)}，没变 {same}，没查成 {len(failed)}，没记提交号 {len(r['unpinned'])}")
    for s in changed:
        extra = "".join([f"，已改名 {s['now']}" if s["now"] else "", "，已归档" if s["archived"] else "",
                         "，文件太多只列了一部分" if s["truncated"] else ""])
        print(f"  {s['repo']}  {s['since'][:7]} 之后 {s['commits']} 次提交{extra}")
        for f in s["files"][:6]:
            print(f"      {f}")
        if len(s["files"]) > 6:
            print(f"      ……另有 {len(s['files']) - 6} 个")
    for s in failed:
        print(f"  没查成 {s['repo']}（{s['since'][:7]}）：{s['error']}")
    for day, line in r["due"]:
        print(f"  到期 {day}：{line}")
    if r["unpinned"]:
        print("  没记提交号，要自己看：" + "、".join(r["unpinned"][:8]) + ("……" if len(r["unpinned"]) > 8 else ""))


def main(argv=None, get=gh, today=None):
    p = argparse.ArgumentParser(description="查 skill 的出处变了什么")
    p.add_argument("skills", nargs="*", type=pathlib.Path)
    p.add_argument("--all", type=pathlib.Path, metavar="根目录")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    dirs = list(a.skills)
    if a.all:
        dirs += sorted(d.parent for d in a.all.glob("*/SKILL.md"))
    if not dirs:
        p.error("给一个 skill 目录，或用 --all")
    bad = [d for d in dirs if not (d / "SKILL.md").is_file()]
    if bad:
        p.error(f"没有 SKILL.md：{bad[0]}")
    today = today or datetime.date.today().isoformat()
    with cf.ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda d: check(d.resolve(), today, get), dirs))
    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            if r["sources"] or r["unpinned"] or r["due"]:
                show(r)
        bare = [r["skill"] for r in results if not (r["sources"] or r["unpinned"] or r["due"])]
        if bare:
            print("\n没写出处，查不了：" + "、".join(bare))
    if any("error" in s for r in results for s in r["sources"]):
        return 2
    return int(any(r["due"] or any(s.get("commits") for s in r["sources"]) for r in results))


if __name__ == "__main__":
    sys.exit(main())
