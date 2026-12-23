import email.message, io, pathlib, sys, unittest
from contextlib import redirect_stdout
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import sitecheck as s

BODY = "<p>" + "这是正文内容" * 30 + "</p>"


def site(pages, headers=None):
    def get(url):
        code, body = pages.get(url, (404, ""))
        if isinstance(body, Exception):
            raise body
        h = email.message.Message(); h["Content-Type"] = "text/html; charset=utf-8"
        for k, v in (headers or {}).items(): h[k] = v
        return code, url, h, body.encode()
    return get


def html(head="", body=BODY, title="标题"):
    return f"<html lang=zh><head><title>{title}</title>{head}</head><body><h1>x</h1>{body}</body></html>"


class Robots(unittest.TestCase):
    def ok(self, text, bot, path="/a"):
        return s.allowed(s.parse_robots(text)[0], bot, path)

    def test_named_group_replaces_star(self):
        t = "User-agent: *\nDisallow: /\n\nUser-agent: OAI-SearchBot\nAllow: /\n"
        self.assertTrue(self.ok(t, "OAI-SearchBot")); self.assertFalse(self.ok(t, "PerplexityBot"))

    def test_shared_group_longest_and_tie(self):
        t = "User-agent: A\nUser-agent: GPTBot\nDisallow: /a\nAllow: /a/b\nDisallow: /c\nAllow: /c\n"
        self.assertFalse(self.ok(t, "GPTBot", "/a/x")); self.assertTrue(self.ok(t, "GPTBot", "/a/b/1")); self.assertTrue(self.ok(t, "GPTBot", "/c"))

    def test_wildcard_end_and_empty(self):
        t = "User-agent: *\nDisallow: /*.pdf$\nDisallow:\n"
        self.assertFalse(self.ok(t, "x", "/f.pdf")); self.assertTrue(self.ok(t, "x", "/f.pdf?a"))


class Pages(unittest.TestCase):
    def one(self, page, must=(), prod=None, headers=None):
        return s.check_page("https://e.com/a", must, prod, site({"https://e.com/a": (200, page)}, headers))

    def test_clean(self):
        self.assertEqual(self.one(html('<link rel=canonical href="/a">'))["bad"], [])

    def test_noindex_meta_and_header(self):
        self.assertTrue(self.one(html('<meta name=robots content="NOINDEX">'))["bad"])
        self.assertTrue(self.one(html(), headers={"X-Robots-Tag": "noindex"})["bad"])

    def test_js_shell_and_style_is_not_text(self):
        r = self.one(html(body="<style>" + "color flex " * 200 + "</style><div id=root></div>"))
        self.assertTrue(any("JavaScript" in x for x in r["bad"]))

    def test_fact_only_in_jsonld_is_missing(self):
        page = html('<script type="application/ld+json">{"@type":"Product","price":"¥199"}</script>')
        r = self.one(page, ["¥199"])
        self.assertTrue(any("¥199" in x for x in r["bad"])); self.assertEqual(r["schema"], ["Product"])

    def test_staging_canonical(self):
        page = html('<link rel=canonical href="http://localhost:3000/a">')
        self.assertTrue(any("正式域名" in x for x in self.one(page, prod="e.com")["bad"]))

    def test_block_is_not_a_finding(self):
        r = s.check_page("https://e.com/a", (), None, site({"https://e.com/a": (403, "")}))
        self.assertIn("error", r); self.assertEqual(r["bad"], [])

    def test_cjk_size(self):
        self.assertEqual(s.size("你好 hello world"), 4)


class Whole(unittest.TestCase):
    def run_main(self, pages, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = s.main(["https://e.com", *args], get=site(pages))
        return code, out.getvalue()

    def test_site(self):
        sm = "<urlset>" + "".join(f"<url><loc>https://e.com/{p}</loc></url>" for p in ("b/1", "b/2", "p/1")) + "</urlset>"
        pages = {"https://e.com/robots.txt": (200, "User-agent: PerplexityBot\nDisallow: /\nSitemap: https://e.com/s.xml"),
                 "https://e.com/s.xml": (200, sm), "https://e.com": (200, html(title="首页")),
                 "https://e.com/b/1": (200, html(title="b")), "https://e.com/p/1": (200, html(title="p"))}
        code, out = self.run_main(pages, "--pages", "3")
        self.assertEqual(code, 1); self.assertIn("PerplexityBot    全挡", out); self.assertIn("/p/1", out); self.assertNotIn("/b/2\n", out)

    def test_html_instead_of_sitemap(self):
        code, out = self.run_main({"https://e.com": (200, html('<link rel=canonical href="/">')), "https://e.com/sitemap.xml": (200, "<!DOCTYPE html><p>x")})
        self.assertEqual(code, 0); self.assertIn("没找到能读的 sitemap", out)

    def test_given_pages_skip_sitemap(self):
        o = s.run(["https://e.com/a"], get=site({"https://e.com/a": (200, html()), "https://e.com/sitemap.xml": (0, OSError("慢"))}))
        self.assertEqual(o["errors"], [])

    def test_unreachable_is_2(self):
        self.assertEqual(self.run_main({"https://e.com": (0, OSError("超时"))})[0], 2)

    def test_robots_5xx_means_blocked(self):
        code, out = self.run_main({"https://e.com/robots.txt": (503, ""), "https://e.com": (200, html())})
        self.assertIn("全站禁止", out); self.assertIn("全挡", out)


if __name__ == "__main__":
    unittest.main()
