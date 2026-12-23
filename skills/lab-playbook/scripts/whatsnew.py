#!/usr/bin/env python3
"""列出 Anthropic 和 OpenAI 新出的文章。只用标准库，只读公开索引。

    whatsnew.py            对照 data/seen.txt，列出没见过的
    whatsnew.py --mark     列出后记为见过（读取失败的来源不受影响）
    whatsnew.py --json

退出码：0 全部来源都读到了，1 有来源没读到。
"""

import argparse
import concurrent.futures as cf
import datetime
import json
import pathlib
import re
import sys
import urllib.request

SEEN = pathlib.Path(__file__).resolve().parents[1] / "data" / "seen.txt"
SOURCES = {
    "claude.dev": ("https://claude.dev/llms.txt",
                   r"https://claude\.dev/blog/[a-z0-9-]+/"),
    "claude.com": ("https://claude.com/sitemap.xml",
                   r"https://claude\.com/resources/articles/[a-z0-9-]+"),
    "anthropic.com": ("https://www.anthropic.com/sitemap.xml",
                      r"https://www\.anthropic\.com/(?:engineering|research)/[A-Za-z0-9-]+"),
    "openai blog": ("https://developers.openai.com/blog/llms.txt",
                    r"https://developers\.openai\.com/blog/[a-z0-9-]+(?=\.md)"),
    "openai cookbook": ("https://developers.openai.com/cookbook/llms.txt",
                        r"https://developers\.openai\.com/cookbook/[A-Za-z0-9_/.-]+(?=\.md)"),
}
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
DATE = re.compile(r">\s*(%s)[a-z]*\.? (\d{1,2}), (20\d\d)\s*<" % "|".join(MONTHS))
MAX_DATE_LOOKUPS = 40


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (article index reader)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def find_urls(text, pattern):
    return sorted(set(re.findall(pattern, text)))


def page_date(html):
    """页面上第一个日期。通常是发布日期，但不保证。"""
    m = DATE.search(html)
    if not m:
        return None
    return datetime.date(int(m[3]), MONTHS.index(m[1]) + 1, int(m[2])).isoformat()


def date_of(url):
    try:
        return page_date(fetch(url))
    except Exception:
        return None


def collect(get=fetch):
    """返回 ({来源: [网址]}, {来源: 错误})。索引里一篇都认不出，也算读取失败。"""
    found, errors = {}, {}
    with cf.ThreadPoolExecutor(len(SOURCES)) as pool:
        jobs = {pool.submit(get, u): (name, pat) for name, (u, pat) in SOURCES.items()}
        for job in cf.as_completed(jobs):
            name, pat = jobs[job]
            try:
                urls = find_urls(job.result(), pat)
            except Exception as e:
                errors[name] = str(e) or type(e).__name__
                continue
            if urls:
                found[name] = urls
            else:
                errors[name] = "索引里没认出文章，网站可能改版了"
    return found, errors


def main(argv=None, get=fetch, dates=date_of, seen_path=SEEN):
    p = argparse.ArgumentParser(description="列出两家新出的文章")
    p.add_argument("--mark", action="store_true", help="列出后记为见过")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)

    seen = set(seen_path.read_text().split()) if seen_path.exists() else set()
    found, errors = collect(get)
    new = [(name, u) for name in SOURCES for u in found.get(name, []) if u not in seen]

    looked_up = [u for _, u in new[:MAX_DATE_LOOKUPS]]
    with cf.ThreadPoolExecutor(6) as pool:
        when = dict(zip(looked_up, pool.map(dates, looked_up)))
    rows = [{"date": when.get(u), "source": n, "url": u} for n, u in new]
    rows.sort(key=lambda r: r["date"] or "", reverse=True)

    if a.json:
        print(json.dumps({"new": rows, "errors": errors}, ensure_ascii=False, indent=2))
    else:
        for r in rows:
            print(f"{r['date'] or '日期不明  '}  {r['source']:<15}  {r['url']}")
        print(f"新文章 {len(rows)} 篇；读到 {len(found)}/{len(SOURCES)} 个来源")
        for name, e in errors.items():
            print(f"没读到 {name}：{e}（不代表没有新文章）")

    if a.mark:
        seen.update(u for _, u in new)
        seen_path.parent.mkdir(parents=True, exist_ok=True)
        seen_path.write_text("\n".join(sorted(seen)) + "\n")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
