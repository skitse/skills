#!/usr/bin/env python3
"""同一个词同时问好几个入口，并分清"真没有"和"没问成"。只读，只用标准库。

    doors.py list                                     有哪些入口
    doors.py ask "词" ["另一种叫法" …] --at hn,so,oc:zhihu   去这些入口问
        --limit 5     每个入口每个词最多几条
        --json        给程序读

入口写法：
    hn  so  v2ex  lemmy        讨论区（so 是 Stack Overflow）
    issues  code  npm          GitHub 的 issue、代码（要装好并登录 gh），npm 包
    cninfo  edgar              A 股和港股公告标题、美股申报全文
    patents  openalex          专利、论文
    app:国家                   应用商店，如 app:cn
    reviews:应用编号:国家      应用的最新评论，按词过滤
    discourse:论坛域名         用 Discourse 搭的论坛，很多产品的官方论坛都是
    tg:频道名                  Telegram 公开频道
    jobs:公司名                公司招聘页（Greenhouse、Lever、Ashby），按词过滤
    sitemap:域名               网站自己列出的全部页面，按词过滤，词写 "" 就全列
    old:网址                   这个网址存过哪些不同的旧版本，词写 ""
    oc:站点                    opencli 的站内搜索，用你浏览器里已有的登录，如 oc:zhihu

每个入口的结果是三种之一：
    有      列出来
    空      问成了，确实没有；脚本会拿一个必有结果的词再试一次，证明入口是好的
    没问成  要登录、被拦、超时、页面变了。不能当成没有

退出码：0 全部问成，1 有没问成的，2 参数不对。
"""
import argparse
import concurrent.futures as cf
import gzip
import html
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
HTTP_WAIT, CLI_WAIT, BIG = 20, 45, 30_000_000


class Shut(Exception):
    """没问成。"""


def fetch(url):
    for turn in (0, 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=HTTP_WAIT) as r:
                b = r.read(BIG)
            if b[:2] == b"\x1f\x8b":
                b = gzip.decompress(b)
            return b.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if turn == 0 and (e.code == 429 or e.code >= 500):
                time.sleep(4)
                continue
            raise Shut(f"HTTP {e.code}") from None
        except (OSError, EOFError) as e:
            raise Shut(f"连不上：{getattr(e, 'reason', e)}") from None


def js(url):
    t = fetch(url)
    try:
        return json.loads(t)
    except ValueError:
        raise Shut("回来的不是数据，多半是验证页") from None


def run(cmd, wait=CLI_WAIT):
    if not shutil.which(cmd[0]):
        raise Shut(f"没装 {cmd[0]}")
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=wait, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise Shut("超时") from None


def clean(s):
    s = html.unescape(str(s or ""))  # 有的接口把标签也转义了一层
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def tidy(u):
    """去掉跟踪参数，同一页才认得出是同一页。"""
    return re.sub(r"[?&](srsltid|pp|utm_\w+|spm|fbclid|gclid)=[^&#]*", "", u or "")


def row(title, url, date="", text=""):
    return {"title": clean(title)[:160], "url": tidy(url), "date": str(date or "")[:10], "text": clean(text)[:300]}


def day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts)) if ts else ""


Q = urllib.parse.quote


def hn(q, n, _):
    d = js(f"https://hn.algolia.com/api/v1/search?query={Q(q)}&tags=(story,comment)&hitsPerPage={n}")
    return [row(h.get("title") or h.get("story_title"), f"https://news.ycombinator.com/item?id={h['objectID']}",
                h.get("created_at"), h.get("comment_text") or h.get("story_text")) for h in d["hits"]]


def so(q, n, _):
    d = js(f"https://api.stackexchange.com/2.3/search/advanced?q={Q(q)}&site=stackoverflow&pagesize={n}&order=desc&sort=relevance")
    return [row(i["title"], i["link"], day(i.get("last_activity_date"))) for i in d["items"]]


def v2ex(q, n, _):
    d = js(f"https://www.sov2ex.com/api/search?q={Q(q)}&size={n}")
    return [row(h["_source"].get("title"), f"https://www.v2ex.com/t/{h['_source'].get('id') or h['_id']}",
                h["_source"].get("created"), h["_source"].get("content")) for h in d["hits"]]


def lemmy(q, n, _):
    d = js(f"https://lemmy.world/api/v3/search?q={Q(q)}&type_=Comments&limit={n}")
    return [row(c["post"]["name"], c["comment"]["ap_id"], c["comment"]["published"], c["comment"]["content"]) for c in d["comments"]]


def gh(kind, fields):
    def ask(q, n, _):
        p = run(["gh", "search", kind, q, "--limit", str(n), "--json", fields], 30)
        if p.returncode:
            raise Shut(clean(p.stderr)[:120] or "gh 出错")
        out = []
        for i in json.loads(p.stdout or "[]"):
            repo = (i.get("repository") or {}).get("nameWithOwner", "")
            out.append(row(i.get("title") or f"{repo}/{i.get('path')}", i.get("url"), i.get("createdAt"), i.get("body")))
        return out
    return ask


def npm(q, n, _):
    d = js(f"https://registry.npmjs.org/-/v1/search?text={Q(q)}&size={n}")
    return [row(o["package"]["name"], o["package"]["links"].get("npm"), o["package"].get("date"), o["package"].get("description")) for o in d["objects"]]


def cninfo(q, n, _):
    d = js("http://www.cninfo.com.cn/new/fulltextSearch/full?sdate=&edate=&isfulltext=true&sortName=pubdate&sortType=desc"
           f"&pageNum=1&searchkey={Q(q)}")
    return [row(f"{a.get('secName')} {a.get('announcementTitle')}", "http://static.cninfo.com.cn/" + (a.get("adjunctUrl") or ""),
                day((a.get("announcementTime") or 0) / 1000)) for a in (d.get("announcements") or [])[:n]]


def edgar(q, n, _):
    d = js(f"https://efts.sec.gov/LATEST/search-index?q={Q(chr(34) + q + chr(34))}")
    out = []
    for h in d["hits"]["hits"][:n]:
        acc, _, doc = h["_id"].partition(":")
        s = h["_source"]
        out.append(row(f"{'; '.join(s.get('display_names') or [])} {s.get('form', '')}",
                       f"https://www.sec.gov/Archives/edgar/data/{int((s.get('ciks') or ['0'])[0])}/{acc.replace('-', '')}/{doc}", s.get("file_date")))
    return out


def patents(q, n, _):
    d = js("https://patents.google.com/xhr/query?url=" + Q(f"q={Q(q)}", safe=""))
    found = [r for c in d["results"]["cluster"] for r in c.get("result") or []]
    return [row(r["patent"].get("title"), "https://patents.google.com/" + r["id"],
                r["patent"].get("publication_date"), r["patent"].get("snippet")) for r in found[:n]]


def openalex(q, n, _):
    d = js(f"https://api.openalex.org/works?search={Q(q)}&per-page={n}")
    return [row(w.get("display_name"), w.get("doi") or w["id"], w.get("publication_date")) for w in d["results"]]


def app(q, n, arg):
    d = js(f"https://itunes.apple.com/search?term={Q(q)}&country={arg or 'us'}&entity=software&limit={n}")
    return [row(f"{a['trackName']}（{a['trackId']}，{a.get('formattedPrice', '')}，{a.get('userRatingCount', 0)} 个评分）", a["trackViewUrl"],
                a.get("currentVersionReleaseDate"), a.get("description")) for a in d["results"]]


def has(q, *texts):
    return all(w in " ".join(map(str, texts)).lower() for w in q.lower().split())


def reviews(q, n, arg):
    aid, _, land = arg.partition(":")
    d = js(f"https://itunes.apple.com/{land or 'us'}/rss/customerreviews/page=1/id={aid}/sortby=mostrecent/json")
    e = d["feed"].get("entry") or []
    e = [x for x in ([e] if isinstance(e, dict) else e) if "im:rating" in x]
    if not e:
        raise Shut("一条评论都没有，核对应用编号和国家")
    return [row(f"{x['im:rating']['label']} 星 {x['title']['label']}", x["author"]["uri"]["label"], (x.get("updated") or {}).get("label"),
                x["content"]["label"]) for x in e if has(q, x["title"]["label"], x["content"]["label"])][:n]


def discourse(q, n, host):
    d = js(f"https://{host}/search.json?q={Q(q)}")
    names = {t["id"]: t["title"] for t in d.get("topics") or []}
    return [row(names.get(p.get("topic_id")), f"https://{host}/t/{p.get('topic_id')}/{p.get('post_number', 1)}",
                p.get("created_at"), p.get("blurb")) for p in (d.get("posts") or [])[:n]]


def tg(q, n, ch):
    t = fetch(f"https://t.me/s/{ch}?q={Q(q)}")
    if "tgme_channel_info" not in t:
        raise Shut("频道不存在或不让网页看")
    out = []
    for b in t.split("tgme_widget_message_wrap")[1:]:
        u, d = re.search(r'data-post="([^"]+)"', b), re.search(r'datetime="([^"]+)"', b)
        x = re.search(r'js-message_text"[^>]*>(.*?)</div>', b, re.S)
        if u and x:
            out.append(row(clean(x[1])[:80], f"https://t.me/{u[1]}", d and d[1], x[1]))
    return out[-n:]


def jobs(q, n, co):
    c, why = Q(co), []
    for url, pick in (
        (f"https://boards-api.greenhouse.io/v1/boards/{c}/jobs?content=true",
         lambda d: [(j["title"], j["absolute_url"], j.get("updated_at"), j.get("content")) for j in d["jobs"]]),
        (f"https://api.lever.co/v0/postings/{c}?mode=json",
         lambda d: [(j["text"], j["hostedUrl"], day(j.get("createdAt", 0) / 1000), j.get("descriptionPlain")) for j in d]),
        (f"https://api.ashbyhq.com/posting-api/job-board/{c}",
         lambda d: [(j["title"], j["jobUrl"], j.get("publishedAt"), j.get("descriptionPlain")) for j in d["jobs"]]),
    ):
        try:
            found = pick(js(url))
        except Shut as e:
            why.append(str(e))
            continue
        if found:
            return [row(*j) for j in found if has(q, j[0], clean(html.unescape(j[3] or "")))][:n]
    raise Shut("三家招聘系统里都没找到这个公司名：" + "，".join(why))


def sitemap(q, n, host):
    todo, seen, out = [f"https://{host}/sitemap.xml"], set(), []
    try:
        todo = re.findall(r"(?im)^sitemap:\s*(\S+)", fetch(f"https://{host}/robots.txt")) or todo
    except Shut:
        pass
    pages = 0
    while todo and len(seen) < 8:
        u = todo.pop(0)
        if u in seen:
            continue
        seen.add(u)
        t = fetch(u)
        if "<sitemapindex" in t:
            todo += [html.unescape(x) for x in re.findall(r"<loc>\s*(.*?)\s*</loc>", t)]
            continue
        for b in re.findall(r"<url>(.*?)</url>", t, re.S):
            loc, mod = re.search(r"<loc>\s*(.*?)\s*</loc>", b), re.search(r"<lastmod>\s*(.*?)\s*</lastmod>", b)
            if loc:
                pages += 1
                link = html.unescape(loc[1])
                if has(q, urllib.parse.unquote(link)):
                    out.append(row(urllib.parse.urlparse(link).path, link, mod and mod[1]))
    if not pages:
        raise Shut("站点地图是空的或格式认不出")
    out.sort(key=lambda r: r["date"], reverse=True)
    if todo and not out:
        raise Shut(f"只看了 {len(seen)} 份分地图，还剩 {len(todo)} 份")
    return out[:n]


def old(q, n, url):
    try:
        d = js(f"https://web.archive.org/cdx/search/cdx?url={Q(url, safe='')}&output=json&collapse=digest&filter=statuscode:200&fl=timestamp,original&limit=-{n * 4}")
    except Shut as e:
        last = (js(f"https://archive.org/wayback/available?url={Q(url, safe='')}").get("archived_snapshots") or {}).get("closest") or {}
        raise Shut(f"版本列表拿不到（{e}）" + (f"，最近一份在 {last['url']}" if last else "")) from None
    rows = [r for r in d[1:] if has(q, r[1])]
    return [row(f"{t[:4]}-{t[4:6]}-{t[6:8]} 的版本", f"https://web.archive.org/web/{t}/{u}", f"{t[:4]}-{t[4:6]}-{t[6:8]}") for t, u in rows][-n:]


def oc(q, n, site):
    p = run(["opencli", site, "search", q, "--limit", str(n), "-f", "json"])
    try:
        d = json.loads(p.stdout)
    except ValueError:
        raise Shut(clean(p.stderr)[:120] or "opencli 没有回数据") from None
    if not d.get("ok"):
        e = d.get("error") or {}
        if re.search(r"EMPTY|NO_RESULT|NOT_FOUND", e.get("code", "")):
            return []
        raise Shut(f"{e.get('code')}：{clean(e.get('message'))[:90]}")
    out, had = [], set()
    for i in d.get("data") or []:
        if not isinstance(i, dict):
            continue
        r = row(i.get("title") or i.get("name") or i.get("text") or i.get("content"), i.get("url") or i.get("link") or i.get("detail_url"),
                i.get("published_at") or i.get("date") or i.get("time") or i.get("created_at"),
                i.get("snippet") or i.get("desc") or i.get("content") or i.get("selftext"))
        if (r["title"], r["url"]) not in had:
            had.add((r["title"], r["url"]))
            out.append(r)
    return out[:n]


# 名字: (函数, 一定有结果的词；None 表示不用试), 冒号后面必须写的参数
DOORS = {
    "hn": (hn, "python"), "so": (so, "python"), "v2ex": (v2ex, "mac"), "lemmy": (lemmy, "linux"),
    "issues": (gh("issues", "title,url,createdAt,body"), "error"), "code": (gh("code", "path,url,repository"), "import"),
    "npm": (npm, "react"), "cninfo": (cninfo, "年度报告"), "edgar": (edgar, "revenue"),
    "patents": (patents, "battery"), "openalex": (openalex, "cell"), "app": (app, "weather"),
    "discourse": (discourse, "error"), "oc": (oc, "手机"),
    "reviews": (reviews, None), "tg": (tg, None), "jobs": (jobs, None), "sitemap": (sitemap, None), "old": (old, None),
}
NEEDS = {"reviews", "discourse", "tg", "jobs", "sitemap", "old", "oc"}


def visit(door, words, n):
    """一个入口按顺序问完所有词；同一站点不并发，免得给登录账号惹风控。"""
    name, _, arg = door.partition(":")
    ask, sure = DOORS[name]
    out, proved = [], None
    for k, w in enumerate(words):
        if name == "oc" and k:
            time.sleep(3)
        r = {"door": door, "q": w, "state": "没问成", "why": "", "rows": []}
        try:
            r["rows"] = ask(w, n, arg)
            r["state"] = "有" if r["rows"] else "空"
            if r["state"] == "空" and sure:
                if proved is None:
                    try:
                        proved = bool(ask(sure, 1, arg))
                    except Shut:
                        proved = False
                if not proved:
                    r.update(state="没问成", why=f"连「{sure}」都搜不到，入口可能坏了")
        except Shut as e:
            r["why"] = str(e)
        except (KeyError, TypeError, ValueError, IndexError, AttributeError) as e:
            r["why"] = f"返回的格式变了（{type(e).__name__}）"
        out.append(r)
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="do", required=True)
    s.add_parser("list")
    a = s.add_parser("ask")
    a.add_argument("words", nargs="+")
    a.add_argument("--at", required=True)
    a.add_argument("--limit", type=int, default=5)
    a.add_argument("--json", action="store_true")
    o = p.parse_args(argv)
    if o.do == "list":
        print(__doc__.split("入口写法：")[1].split("每个入口的结果")[0].rstrip())
        return 0
    doors = list(dict.fromkeys(d.strip() for d in o.at.split(",") if d.strip()))
    for d in doors:
        name, _, arg = d.partition(":")
        if name not in DOORS or (name in NEEDS and not arg):
            print(f"不认识或没写全的入口：{d}。用 doors.py list 看写法。", file=sys.stderr)
            return 2
    web, cli = [d for d in doors if not d.startswith("oc:")], [d for d in doors if d.startswith("oc:")]
    with cf.ThreadPoolExecutor(12) as x, cf.ThreadPoolExecutor(4) as y:
        jobs_ = {d: (y if d in cli else x).submit(visit, d, o.words, o.limit) for d in web + cli}
        res = [r for d in doors for r in jobs_[d].result()]
    if o.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        for r in res:
            print(f"\n[{r['door']}] {r['q'] or '（全部）'}：{r['state']}" + (f" {len(r['rows'])} 条" if r["rows"] else "") + (f"，{r['why']}" if r["why"] else ""))
            for i in r["rows"]:
                print(f"  {i['date'] or '日期不明'}  {i['title']}\n      {i['url']}" + (f"\n      {i['text'][:160]}" if i["text"] else ""))
        shut = [f"{r['door']}（{r['q']}）" for r in res if r["state"] == "没问成"]
        if shut:
            print("\n没问成，不能当成没有：" + "、".join(shut))
    return int(any(r["state"] == "没问成" for r in res))


if __name__ == "__main__":
    sys.exit(main())
