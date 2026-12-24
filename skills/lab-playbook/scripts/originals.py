#!/usr/bin/env python3
"""把 references/articles.md 里登记的文章原文抓到本机 originals/，供核对和细读。只用标准库。

    originals.py            抓还没有的
    originals.py C1 O5      只抓这几篇（已有的重抓）
    originals.py --list     看哪些有、多长

originals/ 不进 git：原文版权归 Anthropic 和 OpenAI，只留在本机自己看，不要提交、不要转发。
退出码：0 都抓到了，1 有没抓到的。
"""
import argparse
import concurrent.futures as cf
import html.parser
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
ROW = re.compile(r"^\|\s*\[?([CO]\d+)\]?(?:\([^)]*\))?\s*\|\s*([^|]*?)\s*\|\s*\[([^\]]+)\]\((https://[^)]+)\)", re.M)
MIN_CHARS = 1500  # 比这还短，多半是抓到了空壳或报错页


def articles(text):
    return {i: (date, title, url) for i, date, title, url in ROW.findall(text)}


class Redirect308(urllib.request.HTTPRedirectHandler):
    """Python 3.10 及更早不认 308。"""
    def http_error_308(self, req, fp, code, msg, headers):
        return self.http_error_301(req, fp, 301, msg, headers)


OPENER = urllib.request.build_opener(Redirect308)


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (article reader)"})
    with OPENER.open(req, timeout=timeout) as r:
        return r.headers.get_content_type(), r.read().decode("utf-8", "replace")


class Text(html.parser.HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header", "button", "form"}
    BLOCK = {"p", "div", "section", "article", "ul", "ol", "table", "tr", "pre", "blockquote", "figure", "br"}

    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in ("h1", "h2", "h3", "h4"):
            self.out.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag in ("td", "th"):
            self.out.append(" | ")
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK or tag in ("h1", "h2", "h3", "h4"):
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def to_text(page):
    for tag in ("article", "main"):
        m = re.search(rf"<{tag}\b.*</{tag}>", page, re.S | re.I)
        if m:
            page = m[0]
            break
    t = Text()
    t.feed(page)
    s = re.sub(r"[ \t\xa0]+", " ", "".join(t.out))
    return re.sub(r"\n\s*\n+", "\n\n", s).strip()


def original(url, get=fetch):
    """先试官方的 markdown 版，没有再把网页转成文字。"""
    if "claude.dev/" in url or "developers.openai.com/" in url:
        try:
            _, body = get(url.rstrip("/") + ".md")
            if not re.match(r"\s*<(!doctype|html)", body, re.I) and len(body) >= MIN_CHARS:
                return body
        except Exception:
            pass
    body = to_text(get(url)[1])
    if len(body) < MIN_CHARS:
        raise ValueError(f"只抓到 {len(body)} 个字符，页面可能要浏览器才能打开")
    return body


def main(argv=None, get=fetch, root=ROOT):
    p = argparse.ArgumentParser()
    p.add_argument("ids", nargs="*")
    p.add_argument("--list", action="store_true")
    a = p.parse_args(argv)
    known = articles((root / "references" / "articles.md").read_text(encoding="utf-8"))
    out = root / "originals"
    bad = [i for i in a.ids if i not in known]
    if bad:
        print("articles.md 里没有：" + "、".join(bad))
        return 1
    if a.list:
        for i, (_, title, _) in known.items():
            f = out / f"{i}.md"
            print(f"{i}\t{len(f.read_text(encoding='utf-8')) if f.exists() else '没有'}\t{title}")
        return 0
    todo = a.ids or [i for i in known if not (out / f"{i}.md").exists()]
    out.mkdir(exist_ok=True)
    failed = 0

    def one(i):
        try:
            return i, original(known[i][2], get), None
        except Exception as e:
            return i, None, str(e) or type(e).__name__

    with cf.ThreadPoolExecutor(6) as pool:
        for i, body, err in pool.map(one, todo):
            date, title, url = known[i]
            if err:
                failed += 1
                print(f"✗ {i} {title}：{err}")
                continue
            (out / f"{i}.md").write_text(f"<!-- {title} | {date} | {url} -->\n\n{body}\n", encoding="utf-8")
            print(f"✓ {i} {len(body)} 字符 {title}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
