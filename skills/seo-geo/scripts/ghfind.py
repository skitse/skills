#!/usr/bin/env python3
"""看一个 GitHub 仓库按别人会搜的词能不能搜到。只读，要装好并登录 gh。

    ghfind.py 作者/仓库 --q "词一" --q "词二"

GitHub 的仓库搜索默认只看仓库名、简介和标签，词要全都对上；README 里写了不算。
所以搜不到时，先看缺的是哪个词。同一个意思的不同叫法要分开搜。

退出码：0 每个词都排在前 30，1 有搜不到或太靠后的，2 有词没查成。
"""
import argparse
import json
import re
import subprocess
import sys


def gh(path, **params):
    cmd = ["gh", "api", "-X", "GET", path]
    for k, v in params.items():
        cmd += ["-f", f"{k}={v}"]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=40)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout).strip().splitlines()[0][:160])
    return json.loads(p.stdout)


def missing(query, info):
    """查询里有、仓库名、简介和标签里都没有的词。GitHub 会认词形变化，这里只按原样比，当线索用。"""
    have = " ".join([info["name"], info.get("description") or "", *info.get("topics", [])]).lower()
    words = [w for w in query.lower().split() if ":" not in w]
    return [w for w in words if w not in have and w not in have.replace("-", " ")]


def gaps(info, releases):
    out = []
    if not info.get("description"):
        out.append("没有简介")
    if not info.get("topics"):
        out.append("没有标签（最多 20 个）")
    if not info.get("homepage"):
        out.append("没填网址（文档站、介绍页或 DOI）")
    if not info.get("license"):
        out.append("没有许可证，别人不敢用")
    if info.get("fork"):
        out.append("是 fork，GitHub 搜索默认不列 fork")
    if info.get("private"):
        out.append("是私有仓库，外人看不到")
    if not releases:
        out.append("没有发布版本")
    elif all(r["prerelease"] for r in releases):
        out.append("只有预发布版，有的目录只收正式版")
    return out


def main(argv=None, get=gh):
    p = argparse.ArgumentParser(description="看仓库能不能被搜到")
    p.add_argument("repo")
    p.add_argument("--q", action="append", default=[], metavar="词")
    a = p.parse_args(argv)
    info = get(f"repos/{a.repo}")
    name = info["full_name"]
    print(f"{name}  ★{info['stargazers_count']}\n  简介：{info.get('description') or '无'}\n  标签：{'、'.join(info.get('topics', [])) or '无'}")
    for g in gaps(info, get(f"repos/{name}/releases", per_page="30")):
        print(f"  缺：{g}")
    bad = failed = False
    for q in a.q:
        try:
            r = get("search/repositories", q=q, per_page="100")
        except Exception as e:
            print(f"\n「{q}」没查成：{e}")
            failed = True
            continue
        names = [i["full_name"] for i in r["items"]]
        rank = names.index(name) + 1 if name in names else None
        bad |= rank is None or rank > 30
        print(f"\n「{q}」共 {r['total_count']} 个，" + (f"排第 {rank}" if rank else "前 100 里没有它"))
        lack = missing(q, info)
        if not rank and lack:
            print(f"  仓库名、简介、标签里没有：{'、'.join(lack)}")
        for i in r["items"][:3]:
            if i["full_name"] != name:
                print(f"  排前面的：{i['full_name']} ★{i['stargazers_count']}  {(i.get('description') or '')[:70]}")
    return 2 if failed else int(bad)


if __name__ == "__main__":
    sys.exit(main())
