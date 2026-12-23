#!/usr/bin/env python3
"""看搜索引擎和 AI 爬虫能不能拿到一个站的内容。只读，只用标准库，每个站只抓十来个地址。

    sitecheck.py https://example.com                     抽查 sitemap 里的页面
    sitecheck.py https://example.com/a https://…/b       只查给出的页面
        --must "¥199"      这句话必须出现在初始 HTML 的可见正文里，可重复写
        --pages 8          从 sitemap 抽几页，每类路径先各取一页
        --prod-host 域名   上线前在预览地址上查：canonical 应该指向这个正式域名
        --json

看的是没执行 JavaScript 的 HTML，也就是多数 AI 爬虫看到的样子。Google 会执行 JavaScript，
所以"初始 HTML 里没有"对 Google 只是线索，要用浏览器渲染后再确认。
查不到防火墙按 IP 拦爬虫的情况，那要看 CDN 后台或服务器日志。

退出码：0 没发现问题，1 有问题，2 有地址没读到（不等于没问题）。
"""
import argparse
import concurrent.futures as cf
import gzip
import json
import re
import sys
import urllib.error
import urllib.parse as up
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

UA = "Mozilla/5.0 (compatible; sitecheck/1.0)"
LIMIT = 3_000_000
# 名单和用途的出处见 references/facts.md
BOTS = [
    ("Googlebot", "搜索", "Google 搜索，含 AI Overviews 和 AI Mode"),
    ("Bingbot", "搜索", "Bing 和 Copilot"),
    ("OAI-SearchBot", "搜索", "ChatGPT 搜索"),
    ("Claude-SearchBot", "搜索", "Claude 搜索"),
    ("PerplexityBot", "搜索", "Perplexity"),
    ("Baiduspider", "搜索", "百度"),
    ("Bytespider", "搜索", "头条搜索（字节）"),
    ("GPTBot", "训练", "OpenAI 训练"),
    ("ClaudeBot", "训练", "Anthropic 训练"),
    ("Google-Extended", "训练", "Gemini 训练和部分产品的取材"),
    ("CCBot", "训练", "Common Crawl 公开语料"),
]
HIDDEN = {"script", "style", "noscript", "template", "svg"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.h1, self.text, self.ld, self.hreflang = "", 0, [], [], []
        self.canonical, self.lang, self.robots = [], None, []
        self.skip, self.in_title, self.in_ld = [], False, False

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title" and not self.skip:
            self.in_title = True
        elif tag == "h1":
            self.h1 += 1
        elif tag == "meta" and a.get("name", "").lower() in ("robots", "googlebot"):
            self.robots.append(a.get("content", "").lower())
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel:
                self.canonical.append(a.get("href", ""))
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append((a["hreflang"].lower(), a.get("href", "")))
        if tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self.in_ld = True
            self.ld.append("")
        if tag in HIDDEN:
            self.skip.append(tag)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "script":
            self.in_ld = False
        if self.skip and self.skip[-1] == tag:
            self.skip.pop()

    def handle_data(self, data):
        if self.in_ld:
            self.ld[-1] += data
        elif self.in_title:
            self.title += data
        elif not self.skip:
            self.text.append(data)


def size(text):
    """正文长度。中日韩按字算，其他按词算：按空格切会把中文少算十倍。"""
    cjk = len(re.findall(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", text))
    return cjk + len(re.findall(r"[^\W\d_\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]+", text))


def squash(s):
    return re.sub(r"\s+", "", s).lower()


def fetch(url, timeout=15):
    """返回 (状态码, 最终地址, 响应头, 内容)。网络错误照常抛出。"""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xml,*/*;q=0.8",
                                               "Accept-Encoding": "gzip"})
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        r = e
    with r:
        body = r.read(LIMIT)
        if r.headers.get("Content-Encoding") == "gzip" or body[:2] == b"\x1f\x8b":
            body = gzip.decompress(body)
        return r.getcode(), r.geturl(), r.headers, body


def decode(body, headers):
    m = re.search(rb"charset=[\"']?([\w-]+)", body[:2048])
    name = headers.get_content_charset() or (m and m[1].decode()) or "utf-8"
    try:
        return body.decode(name, "replace")
    except LookupError:
        return body.decode("utf-8", "replace")


# ---- robots.txt，按 RFC 9309：点名的组优先于 *，同名的组合并，最长的规则胜出，一样长时放行

def parse_robots(text):
    groups, agents, open_group, sitemaps = {}, [], False, []
    for line in text.lstrip("\ufeff").splitlines():
        key, _, value = line.split("#")[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if not open_group:
                agents = []
            agents.append(value.lower())
            groups.setdefault(value.lower(), [])
            open_group = True
        elif key in ("allow", "disallow"):
            open_group = False
            if value:
                for a in agents:
                    groups[a].append((key == "allow", value))
        elif key == "sitemap":
            sitemaps.append(value)
    return groups, sitemaps


def allowed(groups, bot, path):
    rules = groups.get(bot.lower(), groups.get("*", []))
    best = (-1, True)
    for allow, pattern in rules:
        rx = re.escape(pattern).replace(r"\*", ".*")
        rx = rx[:-2] + "$" if rx.endswith(r"\$") else rx
        if re.match(rx, path):
            best = max(best, (len(pattern), allow))
    return best[1]


def path_of(url):
    p = up.urlsplit(url)
    return (p.path or "/") + (f"?{p.query}" if p.query else "")


# ---- 抽页面

def sitemap_urls(urls, get, depth=0):
    found = []
    for u in urls[:5]:
        code, _, _, body = get(u)
        if code != 200:
            continue
        if b"<!DOCTYPE" in body[:4096] and b"<!ENTITY" in body:
            continue
        if re.match(rb"\s*(<!doctype html|<html)", body[:200], re.I):
            continue  # 不存在的地址返回了网页
        root = ET.fromstring(body)
        locs = [e.text.strip() for e in root.iter() if e.tag.split("}")[-1] == "loc" and e.text]
        if root.tag.endswith("sitemapindex"):
            found += sitemap_urls(locs, get, depth + 1) if depth < 2 else []
        else:
            found += locs
    return found


def sample(urls, n):
    """每种一级路径先各取一页，再补满，好让每类模板都查到。"""
    groups = {}
    for u in dict.fromkeys(urls):
        groups.setdefault(up.urlsplit(u).path.strip("/").split("/")[0], []).append(u)
    out, lists = [], list(groups.values())
    while len(out) < n and any(lists):
        for g in lists:
            if g and len(out) < n:
                out.append(g.pop(0))
    return out


def same(a, b):
    f = lambda u: (up.urlsplit(u).netloc.lower(), up.urlsplit(u).path.rstrip("/"), up.urlsplit(u).query)
    return f(a) == f(b)


def check_page(url, must, prod_host, get):
    row = {"url": url, "bad": [], "note": []}
    try:
        code, final, headers, body = get(url)
    except Exception as e:
        return {**row, "error": str(e) or type(e).__name__}
    bad, note = row["bad"], row["note"]
    row["status"] = code
    if code != 200:
        # 403、429、503 多半是拦了我们，不能当成页面坏了
        if code in (401, 403, 429, 503):
            return {**row, "error": f"返回 {code}，可能是拦了这个脚本，用浏览器再看"}
        bad.append(f"返回 {code}")
        return row
    if not same(url, final):
        note.append(f"跳转到 {final}")
    if "html" not in headers.get_content_type():
        note.append(f"不是网页（{headers.get_content_type()}），没往下查")
        return row
    p = Page()
    p.feed(decode(body, headers))
    text = " ".join(p.text)
    row.update(title=p.title.strip(), size=size(text), lang=p.lang)
    rules = ",".join(p.robots + [v.lower() for v in headers.get_all("X-Robots-Tag", [])])
    if re.search(r"\bnoindex\b|(^|[,:\s])none\b", rules):
        bad.append("noindex，不会被收录")
    if re.search(r"\bnosnippet\b|max-snippet\s*:\s*0\b", rules):
        bad.append("nosnippet，Google 的 AI 回答也不会用它")
    if "noarchive" in rules:
        note.append("noarchive，Copilot 不会用它的内容")
    if not row["title"]:
        bad.append("没有标题")
    if p.h1 == 0:
        note.append("初始 HTML 里没有 h1")
    if len(p.canonical) > 1:
        bad.append(f"有 {len(p.canonical)} 个 canonical")
    elif p.canonical:
        target = up.urljoin(final, p.canonical[0])
        host = up.urlsplit(target).netloc.lower()
        if prod_host:
            if host != prod_host.lower():
                bad.append(f"canonical 指向 {host}，不是正式域名")
        elif not same(target, final):
            note.append(f"canonical 指向别的地址：{target}")
    else:
        note.append("没有 canonical")
    if p.hreflang and not any(same(up.urljoin(final, h), final) for _, h in p.hreflang) and not prod_host:
        bad.append("hreflang 没有列出自己")
    if row["size"] < 80:
        bad.append(f"初始 HTML 的正文只有 {row['size']} 字，内容可能靠 JavaScript 加载，多数 AI 爬虫看不到")
    for m in must:
        if squash(m) not in squash(text):
            bad.append(f"初始 HTML 的可见正文里没有「{m}」")
    types = []
    for block in p.ld:
        try:
            data = json.loads(block)
        except ValueError:
            bad.append("有一段 JSON-LD 解析不了")
            continue
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack += x
            elif isinstance(x, dict):
                t = x.get("@type")
                types += t if isinstance(t, list) else [t] if t else []
                stack += [v for v in x.values() if isinstance(v, (dict, list))]
    row["schema"] = sorted(set(map(str, types)))
    return row


def run(targets, must=(), pages=8, prod_host=None, get=fetch):
    origin = "{0.scheme}://{0.netloc}".format(up.urlsplit(targets[0]))
    out = {"site": origin, "bots": [], "bad": [], "note": [], "errors": [], "pages": []}
    groups, maps = {}, []
    try:
        code, _, _, body = get(origin + "/robots.txt")
        if code >= 500 or code == 429:
            out["bad"].append(f"robots.txt 返回 {code}，爬虫会先当成全站禁止")
            groups = {"*": [(False, "/")]}
        elif code < 400:
            groups, maps = parse_robots(body[:512_000].decode("utf-8", "replace"))
    except Exception as e:
        out["errors"].append(f"robots.txt：{e}")
        groups = None

    explicit = len(targets) > 1 or path_of(targets[0]) != "/"
    urls = []
    try:
        if not explicit:
            urls = [u for u in sitemap_urls(maps or [origin + "/sitemap.xml"], get)
                    if up.urlsplit(u).scheme in ("http", "https")]
            if not urls:
                out["note"].append("没找到能读的 sitemap")
    except Exception as e:
        out["errors"].append(f"sitemap：{e}")
    foreign = {up.urlsplit(u).netloc for u in urls} - {up.urlsplit(origin).netloc}
    if foreign and not prod_host:
        out["note"].append("sitemap 里有别的域名：" + "、".join(sorted(foreign)[:3]))
    if prod_host:
        base = up.urlsplit(origin)
        urls = [up.urlsplit(u)._replace(scheme=base.scheme, netloc=base.netloc).geturl() for u in urls]
    urls = [u for u in urls if up.urlsplit(u).netloc == up.urlsplit(origin).netloc]
    out["sitemap_urls"] = len(urls)
    chosen = targets if explicit else [targets[0]] + [u for u in sample(urls, pages) if not same(u, targets[0])][:pages - 1]

    if groups is not None:
        for bot, kind, what in BOTS:
            blocked = [u for u in chosen if not allowed(groups, bot, path_of(u))]
            out["bots"].append({"bot": bot, "kind": kind, "what": what, "blocked": blocked, "of": len(chosen)})
    with cf.ThreadPoolExecutor(4) as pool:
        out["pages"] = list(pool.map(lambda u: check_page(u, must, prod_host, get), chosen))
    try:
        code, *_ = get(origin + "/sitecheck-this-page-should-not-exist-7f3a")
        if code == 200:
            out["bad"].append("不存在的地址也返回 200（软 404），搜索引擎可能收进一堆空页")
    except Exception as e:
        out["errors"].append(f"404 测试：{e}")
    titles = {}
    for r in out["pages"]:
        if r.get("title"):
            titles.setdefault(r["title"], []).append(r["url"])
    for t, us in titles.items():
        if len(us) > 1:
            out["bad"].append(f"{len(us)} 个页面标题一样：{t[:40]}")
    return out


def show(o):
    print(f"{o['site']}  查了 {len(o['pages'])} 页" + (f"，sitemap 里有 {o['sitemap_urls']} 个地址" if o["sitemap_urls"] else "") + "\n")
    if o["bots"]:
        print("robots.txt（挡搜索类会失去展示机会；挡训练类只是授权选择）")
        for b in o["bots"]:
            n = len(b["blocked"])
            state = "放行" if not n else "全挡" if n == b["of"] else f"挡了 {n}/{b['of']} 页"
            print(f"  {b['kind']}  {b['bot']:<17}{state}  {b['what']}")
    for x in o["bad"]:
        print(f"  问题：{x}")
    for x in o["note"]:
        print(f"  留意：{x}")
    for r in o["pages"]:
        print(f"\n{r['url']}")
        if "error" in r:
            print(f"  没查成：{r['error']}")
            continue
        if r.get("title") is not None:
            print(f"  {r['title'][:70]}｜正文 {r['size']} 字｜结构化数据 {'、'.join(r['schema']) or '初始 HTML 里没有'}")
        for x in r["bad"]:
            print(f"  问题：{x}")
        for x in r["note"]:
            print(f"  留意：{x}")
    for x in o["errors"]:
        print(f"\n没查成：{x}")


def main(argv=None, get=fetch):
    p = argparse.ArgumentParser(description="看搜索引擎和 AI 爬虫能不能拿到内容")
    p.add_argument("url", nargs="+")
    p.add_argument("--must", action="append", default=[])
    p.add_argument("--pages", type=int, default=8)
    p.add_argument("--prod-host")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    urls = [u if "://" in u else "https://" + u for u in a.url]
    if len({up.urlsplit(u).netloc for u in urls}) > 1:
        p.error("一次只查一个站")
    o = run(urls, a.must, max(1, a.pages), a.prod_host, get)
    print(json.dumps(o, ensure_ascii=False, indent=2)) if a.json else show(o)
    if o["errors"] or any("error" in r for r in o["pages"]):
        return 2
    blocked = any(b["blocked"] for b in o["bots"] if b["kind"] == "搜索")
    return int(blocked or bool(o["bad"]) or any(r["bad"] for r in o["pages"]))


if __name__ == "__main__":
    sys.exit(main())
