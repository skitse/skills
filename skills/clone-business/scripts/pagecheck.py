#!/usr/bin/env python3
"""拿参考页和复刻页逐项比，抓前端复刻里的偷懒。需要 Playwright（会自己去找装了它的 Python）。

    pagecheck.py compare 参考网址 复刻网址 [--out 目录]
    pagecheck.py all clone/pages.json               全部页面一起验，没列进来的站内页也会报
        pages.json：{"pages": [{"ref": "https://…/pricing", "clone": "http://localhost:3000/pricing"}],
                    "skip": [{"ref": "https://…/blog/*", "why": "用户说不做博客"}]}
        只来学这一页、不用管那个站其他页面的，加上 "only": true

    pagecheck.py solo 网址 [网址…]                  没有参考页时单独查：死按钮、空链接、坏图、溢出、报错

    pagecheck.py parts clone/pages.json             数出参考页一共有多少段、多少个按钮，交给 full-count 当清单
        写出 parts.jsonl（每项一行）和 front.json（full-count 的清单）。清单由程序数，不手写
    pagecheck.py built clone/pages.json             成品做全了没有：按清单对数，再打开成品逐项核实
        做完一项就往 front.jsonl 追加一行：
        {"id": "清单里的编号", "url": "成品网址", "out": "成品这一段（或按钮）上真能看到的一句字"}
        {"id": "…", "status": "skip", "why": "原因", "approved": "用户的原话"}
        并到别处、故意做得更简单，加 "note": "为什么"，会列给用户看

    --widths 1440,768,390    要比的屏幕宽度
    --controls 60            每页最多试多少个控件（悬停和点击）；没试完算没查成
    --accept 文件.json       认可的差异：[{"id": "报告里的编号", "why": "原因"}]，照样列在报告里

比的是：每段文字、每张图、每个色块在不在，位置、大小、字体、颜色对不对；每个宽度；
悬停和点击有没有反应；会动的地方动不动；链接是不是空的；有没有直接加载原站或整页套壳。
参考页先看两遍，两遍不一样的内容（轮播、时间、广告）不拿来比，但会列出来。

看不了：canvas、WebGL 和视频里面的画面，动画的曲线，登录后的页面。截图留在 --out 里给人看。
all 会把结果写进 pages.json 旁边的 pagecheck.json，总表收工时要看它。
退出码：0 没发现差异，1 有差异，2 没查成或没查完。
"""
import argparse
import fnmatch
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shutil
import sys
import urllib.parse as up

SAFE_CLICK = re.compile(r"delete|remove|buy|pay|order|submit|send|sign ?out|log ?out|删除|购买|支付|下单|提交|发送|退出", re.I)

# 收集页面上看得见的东西。坐标是整页坐标。
COLLECT = r"""() => {
  const out = {items: [], links: [], frames: 0};
  const vis = (e) => {
    if (e.checkVisibility && !e.checkVisibility({opacityProperty: true, visibilityProperty: true})) return false;
    const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1;
  };
  const box = (r) => [r.left + scrollX, r.top + scrollY, r.width, r.height].map(v => Math.round(v * 10) / 10);
  const norm = (s) => s.replace(/\s+/g, ' ').trim();
  const walk = (root) => {
    for (const e of root.querySelectorAll('*')) {
      const tag = e.tagName.toLowerCase();
      if (['script','style','noscript','template','head','title','meta','link'].includes(tag)) continue;
      if (e.shadowRoot) walk(e.shadowRoot);
      if (!vis(e)) continue;
      const c = getComputedStyle(e), r = e.getBoundingClientRect();
      if (r.right + scrollX <= 0 || r.bottom + scrollY <= 0 || r.left + scrollX >= innerWidth) continue;
      if (tag === 'iframe') { out.frames = Math.max(out.frames, r.width * r.height / (innerWidth * innerHeight)); }
      if (e.closest('svg') && tag !== 'svg') continue;
      const text = norm([...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' '))
        || (['input','textarea'].includes(tag) ? norm(e.placeholder || '') : '');
      if (text) {
        const g = document.createRange(); g.selectNodeContents(e); const q = tag === 'input' ? r : g.getBoundingClientRect();
        out.items.push({kind: 'text', text, box: box(q.width ? q : r), style: {size: parseFloat(c.fontSize), weight: +c.fontWeight || 400,
          family: c.fontFamily.split(',')[0].replace(/["']/g, '').toLowerCase(), color: c.color, line: parseFloat(c.lineHeight) || 0,
          spacing: parseFloat(c.letterSpacing) || 0, transform: c.textTransform}});
      }
      const bg = c.backgroundImage.includes('url(');
      if (['img','svg','video','canvas','picture'].includes(tag) && tag !== 'picture' || bg) {
        out.items.push({kind: 'media', type: bg && !['img','svg','video','canvas'].includes(tag) ? 'background' : tag, box: box(r),
          text: e.alt || e.getAttribute('aria-label') || '', src: (e.currentSrc || (bg ? c.backgroundImage : '') || '').slice(0, 300),
          broken: tag === 'img' && e.complete && !e.naturalWidth, empty: tag === 'svg' && !e.querySelector('path,rect,circle,use,line,polygon,polyline,ellipse,image,text'), style: {radius: c.borderTopLeftRadius}});
      }
      const solid = !/rgba?\(0, 0, 0, 0\)|transparent/.test(c.backgroundColor), edge = parseFloat(c.borderTopWidth) > 0 && c.borderTopStyle !== 'none';
      if ((solid || edge || c.boxShadow !== 'none' || c.backgroundImage.includes('gradient')) && r.width > 24 && r.height > 16) {
        out.items.push({kind: 'box', text: '', box: box(r), style: {bg: c.backgroundColor, gradient: c.backgroundImage.includes('gradient'),
          radius: c.borderTopLeftRadius, shadow: c.boxShadow !== 'none', border: edge ? c.borderTopColor : ''}});
      }
      if (tag === 'a') out.links.push({text: norm(e.innerText || e.getAttribute('aria-label') || '').slice(0, 80), raw: e.getAttribute('href') || '', href: e.href || ''});
    }
  };
  walk(document);
  out.height = document.documentElement.scrollHeight; out.overflow = document.documentElement.scrollWidth - innerWidth;
  return out;
}"""

# 一眼的状态：每个看得见的元素的位置、透明度、变形、颜色。前后两次一比就知道有没有反应。
SNAP = r"""() => { const o = [];
  for (const e of document.querySelectorAll('body *')) { const r = e.getBoundingClientRect();
    if (r.width < 2 || r.height < 2 || r.bottom < 0 || r.top > innerHeight) continue;
    const c = getComputedStyle(e); if (c.visibility === 'hidden') continue;
    if (!e.__pc) e.__pc = (window.__pcn = (window.__pcn || 0) + 1);
    o.push([e.__pc, Math.round(r.left + scrollX), Math.round(r.top + scrollY), Math.round(r.width), Math.round(r.height), (+c.opacity).toFixed(2), c.transform,
      [c.color, c.backgroundColor, c.borderTopColor, c.boxShadow, c.textDecorationLine, c.filter].join('|')]); }
  return o; }"""

# 页面脚本运行之前装上，记下哪些元素动过：CSS 动画、过渡、Web Animations，和被脚本一直改 style 的
WATCH = r"""(() => { const hit = window.__pcMoved = new Set(), n = new Map();
  for (const t of ['animationstart', 'transitionrun']) addEventListener(t, e => e.target.nodeType === 1 && hit.add(e.target), true);
  const old = Element.prototype.animate; Element.prototype.animate = function(...a) { hit.add(this); return old.apply(this, a); };
  new MutationObserver(l => { for (const m of l) { const k = (n.get(m.target) || 0) + 1; n.set(m.target, k); if (k > 4) hit.add(m.target); } })
    .observe(document, {subtree: true, attributes: true, attributeFilter: ['style', 'transform']}); })()"""

MOVED = r"""() => [...window.__pcMoved].filter(e => e.isConnected).map(e => { const r = e.getBoundingClientRect();
  return [r.left + scrollX, r.top + scrollY, r.width, r.height].map(Math.round); }).filter(b => b[2] > 1 && b[3] > 1)"""

CONTROLS = r"""() => { const o = []; const seen = new Set();
  for (const e of document.querySelectorAll('button,a,summary,[role=button],[role=tab],[role=menuitem],[aria-haspopup],[aria-expanded]')) {
    if (seen.has(e)) continue; seen.add(e);
    if (e.checkVisibility && !e.checkVisibility({opacityProperty: true, visibilityProperty: true})) continue;
    const r = e.getBoundingClientRect(); if (r.width < 4 || r.height < 4) continue;
    e.setAttribute('data-pc', o.length);
    const tag = e.tagName.toLowerCase();
    o.push({i: o.length, tag, label: (e.innerText || e.getAttribute('aria-label') || e.title || '').replace(/\s+/g, ' ').trim().slice(0, 80),
      y: Math.round(r.top + scrollY), x: Math.round(r.left), w: Math.round(r.width), h: Math.round(r.height),
      click: tag !== 'a' && !(tag === 'button' && e.type === 'submit' && e.form) || (tag === 'a' && /^(#|javascript:)?$/.test(e.getAttribute('href') || ''))}); }
  return o; }"""

# 把页面从上到下切成段。切开会丢东西的就不切，零碎的小块自己算一段
SECTIONS = r"""() => {
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const shown = (e) => !e.checkVisibility || e.checkVisibility({opacityProperty: true, visibilityProperty: true});
  const vis = (e) => { const r = e.getBoundingClientRect(); return shown(e) && r.width > 1 && r.height > 1 && r.right + scrollX > 0 && r.bottom + scrollY > 0 && r.left < innerWidth; };
  const skip = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'LINK', 'META']);
  const media = (e) => [e, ...e.querySelectorAll('*')].filter(x => vis(x) && (['IMG', 'VIDEO', 'CANVAS'].includes(x.tagName)
    || x.tagName === 'svg' && !x.parentElement.closest('svg') && x.getBoundingClientRect().width > 40 || getComputedStyle(x).backgroundImage.includes('url(')));
  const full = (e) => norm(e.innerText) || media(e).length;
  const kids = (e) => [...(e.shadowRoot || e).children].flatMap(c => skip.has(c.tagName) || !shown(c) ? []
    : vis(c) ? [c] : c.children.length ? kids(c) : []).filter(full);
  const out = [], len = (e) => norm(e.innerText).length;
  const add = (e) => {
    const r = e.getBoundingClientRect(), all = [e, ...e.querySelectorAll('*')].filter(vis);
    const head = all.find(x => /^H[1-4]$/.test(x.tagName) && norm(x.innerText));
    const words = all.filter(x => [...x.childNodes].some(n => n.nodeType === 3 && norm(n.textContent)));
    const pics = media(e), acts = all.filter(x => x.matches('a,button,summary,input,select,textarea,[role=button],[role=tab]'));
    const buttons = acts.filter(x => x.matches('button,summary,[role=button],[role=tab]')).map(x => norm(x.innerText || x.getAttribute('aria-label') || x.title).slice(0, 80));
    out.push({title: norm((head || words[0] || e).innerText).slice(0, 80), text: norm(e.innerText), alts: pics.map(x => x.alt || x.getAttribute('aria-label') || '').filter(Boolean),
      labels: acts.map(x => norm(x.getAttribute('aria-label') || x.title)).filter(Boolean), texts: words.length, media: pics.length, acts: acts.length, buttons: [...new Set(buttons.filter(Boolean))],
      y: Math.round(r.top + scrollY), h: Math.round(r.height)});
  };
  const cut = (e) => {
    const ks = kids(e), r = e.getBoundingClientRect();
    const big = ks.filter(k => { const b = k.getBoundingClientRect(); return b.width >= innerWidth * 0.5 && b.height >= 40; });
    const kept = ks.reduce((n, k) => n + len(k), 0) >= len(e) * 0.9;
    if (e === document.body || kept && (big.length === 1 && ks.length === 1 || big.length >= 2 && (e.tagName === 'MAIN' || r.height > innerHeight * 1.2))) ks.forEach(cut);
    else add(e);
  };
  cut(document.body);
  return out.sort((a, b) => a.y - b.y);
}"""


# ---- 比较。都是纯函数，方便测试

def norm(s):
    return re.sub(r"\s+", "", s or "").lower()


def rgb(s):
    n = [float(x) for x in re.findall(r"[\d.]+", s or "")]
    return (n + [0, 0, 0])[:3] + [n[3] if len(n) > 3 else 1.0]


def color_off(a, b):
    x, y = rgb(a), rgb(b)
    if x[3] < 0.02 and y[3] < 0.02:
        return False
    return max(abs(p - q) for p, q in zip(x[:3], y[:3])) > 12 or abs(x[3] - y[3]) > 0.1


def tag_id(*parts):
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:7]


def pair_text(ref, clone):
    """同样的文字按从上到下的次序配对。返回 (配上的, 缺的, 只是切分不同的)。"""
    pool = {}
    for c in sorted(clone, key=lambda i: (i["box"][1], i["box"][0])):
        pool.setdefault(norm(c["text"]), []).append(c)
    pairs, rest = [], []
    for r in sorted(ref, key=lambda i: (i["box"][1], i["box"][0])):
        q = pool.get(norm(r["text"]))
        if q:
            pairs.append((r, q.pop(0)))
        else:
            rest.append(r)
    left = "\0".join(norm(c["text"]) for q in pool.values() for c in q)
    joined = "".join(norm(c["text"]) for c in sorted(clone, key=lambda i: (i["box"][1], i["box"][0])))
    missing, split = [], []
    for r in rest:
        t = norm(r["text"])
        if len(t) > 3 and t in left:
            left = left.replace(t, "\0", 1)
            split.append(r)
        elif len(t) > 12 and t in joined:
            split.append(r)
        else:
            missing.append(r)
    return pairs, missing, split


def shift_at(pairs):
    """参考页某个高度，在复刻页上大约往下挪了多少。"""
    pts = sorted((r["box"][1], c["box"][1] - r["box"][1]) for r, c in pairs)
    return lambda y: min(pts, key=lambda p: abs(p[0] - y))[1] if pts else 0


def overlap(a, b):
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0
    return w * h / (a[2] * a[3] + b[2] * b[3] - w * h)


def pair_area(ref, clone, shift, least=0.35):
    pairs, missing, left = [], [], list(clone)
    for r in sorted(ref, key=lambda i: -i["box"][2] * i["box"][3]):
        x, y, w, h = r["box"]
        at = [x, y + shift(y), w, h]
        best = max(left, key=lambda c: overlap(at, c["box"]), default=None)
        if best is not None and overlap(at, best["box"]) >= least:
            left.remove(best)
            pairs.append((r, best))
        else:
            missing.append(r)
    return pairs, missing


def text_diffs(pairs, width):
    out, off = [], 0
    for r, c in sorted(pairs, key=lambda p: (p[0]["box"][1], p[0]["box"][0])):
        a, b, why = r["style"], c["style"], []
        if abs(a["size"] - b["size"]) > 0.6:
            why.append(f"字号 {a['size']:g}→{b['size']:g}")
        if abs(a["weight"] - b["weight"]) >= 100:
            why.append(f"粗细 {a['weight']}→{b['weight']}")
        if a["family"] != b["family"]:
            why.append(f"字体 {a['family']}→{b['family']}")
        if color_off(a["color"], b["color"]):
            why.append(f"颜色 {a['color']}→{b['color']}")
        if a["line"] and b["line"] and abs(a["line"] - b["line"]) > 1.5:
            why.append(f"行高 {a['line']:g}→{b['line']:g}")
        if abs(a["spacing"] - b["spacing"]) > 0.3:
            why.append(f"字距 {a['spacing']:g}→{b['spacing']:g}")
        if a["transform"] != b["transform"]:
            why.append(f"大小写 {a['transform']}→{b['transform']}")
        tol = max(6, width * 0.006)
        if abs(r["box"][0] - c["box"][0]) > tol:
            why.append(f"左右偏 {c['box'][0] - r['box'][0]:+.0f}")
        move = c["box"][1] - r["box"][1]
        # 只报从哪里开始错位，后面跟着挪的不重复报
        if abs(move - off) > max(8, r["box"][3] * 0.25):
            why.append(f"上下错位 {move - off:+.0f}")
            off = move
        if why:
            out.append((r, "，".join(why)))
    return out


def area_diffs(pairs, kind):
    out = []
    for r, c in pairs:
        a, b, why = r["style"], c["style"], []
        if kind == "box":
            if color_off(a["bg"], b["bg"]):
                why.append(f"底色 {a['bg']}→{b['bg']}")
            for k, name in (("gradient", "渐变"), ("shadow", "阴影")):
                if a[k] != b[k]:
                    why.append(f"{name}{'没了' if a[k] else '多出来'}")
            if bool(a["border"]) != bool(b["border"]) or a["border"] and color_off(a["border"], b["border"]):
                why.append("边框不同")
        else:
            if c.get("broken"):
                why.append("图片加载失败")
            if c.get("empty"):
                why.append("图标是空的")
            if r["type"] in ("video", "canvas") and c["type"] != r["type"]:
                why.append(f"{r['type']} 换成了 {c['type']}")
        rad = [float((re.findall(r"[\d.]+", s["radius"]) or [0])[0]) for s in (a, b)]
        half = min(r["box"][2:]) / 2
        if abs(min(rad[0], half) - min(rad[1], half)) > 2:
            why.append(f"圆角 {a['radius']}→{b['radius']}")
        for i, name in ((2, "宽"), (3, "高")):
            if abs(r["box"][i] - c["box"][i]) > max(6, r["box"][i] * 0.04):
                why.append(f"{name} {r['box'][i]:.0f}→{c['box'][i]:.0f}")
        if why:
            out.append((r, "，".join(why)))
    return out


def near(a, b, wide=0.35):
    return overlap(a, b) > wide


def pair_controls(ref, clone, shift):
    left, pairs, missing = list(clone), [], []
    for r in ref:
        same = [c for c in left if r["label"] and norm(c["label"]) == norm(r["label"])]
        at = [r["x"], r["y"] + shift(r["y"]), r["w"], r["h"]]
        same = same or [c for c in left if overlap(at, [c["x"], c["y"], c["w"], c["h"]]) > 0.4]
        if same:
            c = min(same, key=lambda c: abs(c["y"] - at[1]) + abs(c["x"] - at[0]))
            left.remove(c)
            pairs.append((r, c))
        else:
            missing.append(r)
    return pairs, missing


def label(item):
    t = item.get("text") or item.get("label") or item.get("type") or "色块"
    b = item.get("box") or [item.get("x", 0), item.get("y", 0), item.get("w", 0), item.get("h", 0)]
    return f"「{t[:40]}」" + f"（y={b[1]:.0f}，{b[2]:.0f}×{b[3]:.0f}）"


def judge_width(w, ref, clone):
    """一个宽度下的全部差异：[(编号, 类别, 说明)]。"""
    out = []

    def add(cat, item, why=""):
        out.append((tag_id(w, cat, item["text"], item.get("type", ""), *(round(v) for v in item["box"])), cat, label(item) + (f" {why}" if why else "")))

    kinds = lambda page, k: [i for i in page["items"] if i["kind"] == k]
    pairs, missing, split = pair_text(kinds(ref, "text"), kinds(clone, "text"))
    shift = shift_at(pairs)
    for r in missing:
        add("缺文字", r)
    for r, why in text_diffs(pairs, w):
        add("文字样式", r, why)
    for kind, lack, differ in (("media", "缺图", "图不对"), ("box", "缺色块", "色块不对")):
        ps, miss = pair_area(kinds(ref, kind), kinds(clone, kind), shift)
        for r in miss:
            add(lack, r)
        for r, why in area_diffs(ps, kind):
            add(differ, r, why)
    if abs(ref["height"] - clone["height"]) > max(40, ref["height"] * 0.03):
        out.append((tag_id(w, "页高"), "页高", f"{ref['height']}→{clone['height']}"))
    if clone["overflow"] > 2 and ref["overflow"] <= 2:
        out.append((tag_id(w, "横向溢出"), "横向溢出", f"多出 {clone['overflow']} 像素"))
    movers = [m for m in ref.get("moving", []) if m[2] * m[3] > 400]
    mine = clone.get("moving", [])
    for m in movers:
        at = [m[0], m[1] + shift(m[1]), m[2], m[3]]
        if not any(near(at, c, 0.2) for c in mine):
            out.append((tag_id(w, "不会动", round(m[1]), round(m[0])), "不会动", f"（x={m[0]:.0f} y={m[1]:.0f}，{m[2]:.0f}×{m[3]:.0f}）参考页这里会动"))
    return out, shift, split


def judge_controls(ref, clone, shift):
    out = []
    pairs, missing = pair_controls(ref, clone, shift)
    for r in missing:
        out.append((tag_id("缺控件", r["label"], r["y"]), "缺控件", label(r)))
    for r, c in pairs:
        if c.get("error") and not r.get("error"):
            out.append((tag_id("够不着", r["label"], r["y"]), "够不着", label(r) + " 被挡住或点不到"))
            continue
        for k, cat in (("hover", "悬停没反应"), ("clicked", "点了没反应")):
            if r.get(k) and c.get(k) is False:
                out.append((tag_id(cat, r["label"], r["y"]), cat, label(r)))
    return out


def judge_page(ref, clone, ref_url, clone_url):
    out, notes, shift = [], [], lambda y: 0
    widths = [w for w in ref["widths"]]
    for n, w in enumerate(widths):
        found, s, split = judge_width(int(w), ref["widths"][w], clone["widths"][w])
        out += [(i, c, f"[{w}] {t}") for i, c, t in found]
        if split:
            notes.append(f"[{w}] {len(split)} 段文字在，但切分方式不同，没比样式")
        shift = s if n == 0 else shift
    out += judge_controls(ref["controls"], clone["controls"], shift)
    live = {l["text"] for l in ref["links"] if not re.match(r"^(#|javascript:.*)?$", l["raw"])}
    for l in clone["links"]:
        if re.match(r"^(#|javascript:.*)?$", l["raw"]) and l["text"] in live:
            out.append((tag_id("空链接", l["text"]), "空链接", f"「{l['text'][:40]}」"))
    a, b = up.urlsplit(ref_url).hostname or "", up.urlsplit(clone_url).hostname or ""
    root = ".".join(a.split(".")[-2:])
    if a != b and root:
        used = sorted({h for h in clone["hosts"] if h == root or h.endswith("." + root)})
        if used:
            out.append((tag_id("直接用原站"), "直接用原站", "复刻页还在从原站加载东西：" + "、".join(used[:5])))
    first = clone["widths"][widths[0]]
    if first["frames"] > 0.5:
        out.append((tag_id("套壳"), "套壳", "大半个屏幕是 iframe"))
    texts = lambda p: sum(len(norm(i["text"])) for i in p["items"] if i["kind"] == "text")
    big = [i for i in first["items"] if i["kind"] == "media" and i["box"][2] > int(widths[0]) * 0.8 and i["box"][3] > first["height"] * 0.5]
    if big and texts(first) < texts(ref["widths"][widths[0]]) * 0.5:
        out.append((tag_id("贴图"), "贴图", "整页像是一张截图"))
    for e in clone["errors"][:5]:
        out.append((tag_id("报错", e), "页面报错", e[:160]))
    stuck = [c["label"] or "没名字" for c in ref["controls"] if c.get("error")]
    if stuck:
        notes.append(f"参考页有 {len(stuck)} 个控件没试成，要自己看：" + "、".join(f"「{t[:16]}」" for t in stuck[:6]))
    if ref["unstable"]:
        notes.append(f"参考页有 {len(ref['unstable'])} 处每次打开都不一样，没比：" + "、".join(f"「{t[:20]}」" for t in ref["unstable"][:5]))
    return out, notes


def judge_solo(page):
    out = []
    for w, p in page["widths"].items():
        if p["overflow"] > 2:
            out.append((tag_id(w, "横向溢出"), "横向溢出", f"[{w}] 多出 {p['overflow']} 像素"))
        for i in p["items"]:
            if i.get("broken") or i.get("empty"):
                out.append((tag_id(w, "坏图", *i["box"]), "坏图", f"[{w}] {label(i)}"))
    for l in page["links"]:
        if re.match(r"^(#|javascript:.*)?$", l["raw"]):
            out.append((tag_id("空链接", l["text"]), "空链接", f"「{l['text'][:40]}」可能只是占位"))
    for c in page["controls"]:
        if c.get("error"):
            out.append((tag_id("够不着", c["label"], c["y"]), "够不着", label(c)))
        elif c.get("clicked") is False:
            out.append((tag_id("点了没反应", c["label"], c["y"]), "点了没反应", label(c)))
    return out + [(tag_id("报错", e), "页面报错", e[:160]) for e in page["errors"]]


# ---- 成品做全了没有：清单从参考页数出来，对数用 full-count

def tally():
    """full-count 的对数脚本。装在同一个 skills 目录里。"""
    here = pathlib.Path(__file__)
    for root in (here.resolve().parents[2], here.absolute().parents[2], pathlib.Path.home() / ".claude/skills"):
        f = root / "full-count/scripts/tally.py"
        if f.is_file():
            spec = importlib.util.spec_from_file_location("tally", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise RuntimeError("没找到 full-count，前端要靠它对数，先把它装到同一个 skills 目录")


def list_parts(pages):
    """[(网址, look 的结果)] → 清单。几页共用的页头页脚只算一次。"""
    out, seen = [], set()
    for url, page in pages:
        for s in page["sections"]:
            same = norm(s["text"]) or "|".join(s["alts"]) or f"{url}{s['y']}"
            if same in seen:
                continue
            seen.add(same)
            title = s["title"] or "没有文字的一段"
            # 参考页自己在哪些宽度下看得到这一段，成品就要在哪些宽度下有
            at = [w for w, p in page["widths"].items() if not s["title"] or norm(s["title"]) in p["said"]]
            out.append(dict(id=tag_id(url, "段", same), page=url, kind="段", title=title, texts=s["texts"], media=s["media"], acts=s["acts"], buttons=len(s["buttons"]), widths=at))
            # 一段里按钮太多，多半是嵌进来的产品演示，逐个列没有意义，只比数量
            for b in s["buttons"] if len(s["buttons"]) <= 12 else []:
                if (url, norm(b)) not in seen:
                    seen.add((url, norm(b)))
                    out.append(dict(id=tag_id(url, "按钮", norm(b)), page=url, kind="按钮", title=b, inside=title))
    return out


def judge_built(parts, res, looks):
    """清单里每一项，成品里是不是真有。looks：成品网址 → look 的结果。返回 (问题, 说明过的)。"""
    out, told, used = [], [], {}
    for p in parts:
        r = res.get(p["id"])
        if not r or r.get("status", "done") != "done" or not norm(r.get("out")):
            continue  # 没做、跳过由 full-count 报
        name, say = f"{p['kind']}「{p['title'][:30]}」{p['id']}", norm(r["out"])
        page = looks.get(r.get("url"))
        if page is None:
            out.append((tag_id(p["id"], "网址"), "成品打不开", f"{name}：{r.get('url') or '没写成品网址'}"))
            continue
        doubt = []
        if p["kind"] == "段":
            hit = [s for s in page["sections"] if say in norm(s["text"]) or say in map(norm, s["alts"])]
            gone = [w for w in p["widths"] if w in page["widths"] and say not in page["widths"][w]["said"]
                    and not any(say == norm(i["text"]) for i in page["widths"][w]["items"])]
            if not hit:
                out.append((tag_id(p["id"], "没有"), "成品里没有", f"{name}：页面上找不到「{r['out'][:40]}」"))
                continue
            if gone:
                out.append((tag_id(p["id"], "宽度"), "这个宽度下没有", f"{name}：{'、'.join(gone)}"))
            mine = max(hit, key=lambda s: s["texts"] + s["media"])
            if p["texts"] >= 4 and mine["texts"] < p["texts"] * 0.5:
                doubt.append(f"文字 {p['texts']} 处→{mine['texts']} 处")
            if p["media"] and not mine["media"]:
                doubt.append(f"参考有 {p['media']} 张图，这里一张没有")
            if p["acts"] and not mine["acts"]:
                doubt.append("参考能点能填，这里不能")
            if p["buttons"] > 12 and len(mine["buttons"]) < p["buttons"] * 0.5:
                doubt.append(f"按钮 {p['buttons']} 个→{len(mine['buttons'])} 个")
            key = (r["url"], mine["y"])
        else:
            if not any(say == norm(b) for s in page["sections"] for b in s["buttons"] + s["labels"]) \
                    and not any(say == norm(x["text"]) for x in page["links"] if x["raw"]):
                out.append((tag_id(p["id"], "没有"), "成品里没有", f"{name}：没有叫「{r['out'][:40]}」的按钮或链接"))
                continue
            key = (r["url"], say)
        if key in used:
            doubt.append(f"和「{used[key][:20]}」指的是同一处")
        used.setdefault(key, p["title"])
        if len(say) > 12 and say == norm(p["title"]):
            doubt.append("文案和参考站一字不差")
        if doubt:
            text = f"{name}：{'；'.join(doubt)}"
            if str(r.get("note") or "").strip():
                told.append(f"{text}。说明：{r['note']}")
            else:
                out.append((tag_id(p["id"], "薄"), "做薄了", text + "。补上，或用 note 写明为什么"))
    return out, told


def look_all(urls, a, prefix):
    """几个页面同时看，最多四个。返回 {网址: 结果或异常}。"""
    from concurrent.futures import ThreadPoolExecutor

    def one(u):
        try:
            return solo(u, a, a.out / (prefix + tag_id(u)))
        except Exception as e:
            return e
    with ThreadPoolExecutor(4) as pool:
        return dict(zip(urls, pool.map(one, urls)))


def cmd_parts(a):
    t, here = tally(), a.pages.parent
    plan, listing = here / "front.json", here / "parts.jsonl"
    if plan.exists() and not a.again:
        raise RuntimeError(f"{plan} 已经有了；页面真的变了才用 --again 重数")
    pages = json.loads(a.pages.read_text(encoding="utf-8")).get("pages") or []
    # 只来学一点的页面不算总数，它们的好处记在功能总表里
    todo = [x for x in pages if not x.get("only")] or pages
    if not todo:
        raise RuntimeError("pages.json 里一个页面都没有")
    a.controls, got = 0, []
    for url, page in look_all(list(dict.fromkeys(x["ref"] for x in todo)), a, "parts-").items():
        if isinstance(page, Exception):
            raise RuntimeError(f"{url}：{page}")
        if sum(s["texts"] for s in page["sections"]) < 3:
            raise RuntimeError(f"{url} 上几乎没有文字，可能被拦了或要登录")
        got.append((url, page))
    parts = list_parts(got)
    listing.write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in parts), encoding="utf-8")
    made = t.make("rows", [str(listing)], "id")
    plan.write_text(json.dumps(made, ensure_ascii=False, indent=1), encoding="utf-8")
    (here / "parts.json").write_text(json.dumps({"pages": digest(a.pages), "parts": digest(listing), "total": len(parts)}), encoding="utf-8")
    for url, _ in got:
        print(f"\n{url}")
        for p in parts:
            if p["page"] == url:
                more = f"（文字 {p['texts']}，图 {p['media']}，能点的 {p['acts']}）" if p["kind"] == "段" else ""
                print(f"  {p['id']} {p['kind']}「{p['title'][:40]}」{more}")
    print(f"\n前端一共 {len(parts)} 项：{sum(p['kind'] == '段' for p in parts)} 段，{sum(p['kind'] == '按钮' for p in parts)} 个按钮。把这个数告诉用户")
    return 0


def cmd_built(a, accepted):
    t, here = tally(), a.pages.parent
    if not (here / "front.json").exists():
        raise RuntimeError("还没有清单，先运行 parts")
    if json.loads((here / "parts.json").read_text(encoding="utf-8"))["pages"] != digest(a.pages):
        raise RuntimeError("pages.json 在数过之后又改了，用 parts --again 重数")
    done = here / "front.jsonl"
    done.touch()
    before = digest(done)
    plan = json.loads((here / "front.json").read_text(encoding="utf-8"))
    now, off = t.source_now(plan)
    res, broken = t.results(str(done))
    ok = lambda r: r.get("status") == "skip" and all(str(r.get(k) or "").strip() for k in ("why", "approved"))
    skipped = {i: r for i, r in res.items() if ok(r) and i in now}
    rest = dict(plan, items=[i for i in plan["items"] if i["id"] not in skipped])
    undone, bad = t.judge(rest, {i: r for i, r in res.items() if i not in skipped}, now, False)
    parts = [json.loads(v) for v in now.values()]
    title = {p["id"]: f"{p['kind']}「{p['title'][:40]}」" for p in parts}
    looks, found, failed = {}, [], 0
    urls = sorted({r["url"] for i, r in res.items() if i in now and i not in skipped and r.get("url")})
    for u, page in look_all(urls, a, "built-").items():
        if isinstance(page, Exception):
            print(f"{u}\n  没查成：{str(page).splitlines()[0][:200]}")
            failed += 1
            continue
        looks[u] = page
        failed += unfinished(looks[u], u)
        found += [(tag_id(u, i), c, f"{u} {x}") for i, c, x in judge_solo(looks[u])]
    wrong, told = judge_built(parts, res, looks)
    found = [f for f in {f[0]: f for f in wrong + found}.values() if f[0] not in accepted]
    left = {i["id"] for i in rest["items"] if i["id"] not in res or res[i["id"]].get("status", "done") != "done"}
    print(f"\n成品前端：该做 {len(plan['items'])} 项，说做了 {len(rest['items']) - len(left)}，没做 {len(left)}，用户同意跳过 {len(skipped)}")
    for head, rows in (("对不上", off + broken + bad), ("没做", [title.get(i["id"], i["id"]) + " " + i["id"] for i in rest["items"] if i["id"] in left]),
                       ("打开成品看，不对的", [f"{c} {i} {x}" for i, c, x in found]), ("说明过的", told)):
        if rows:
            print(f"\n{head} {len(rows)}：")
            print("\n".join(f"  {x}" for x in rows[:60]) + (f"\n  ……还有 {len(rows) - 60} 条" if len(rows) > 60 else ""))
    open_ = len(off + broken + bad) + len(undone) + len(found)
    (here / "built.json").write_text(json.dumps(
        {"parts": digest(here / "parts.jsonl"), "results": before, "total": len(plan["items"]), "open": open_, "unfinished": failed,
         "skipped": [f"{title[i]}：{r['why']}；用户原话：{r['approved']}" for i, r in skipped.items()], "told": told,
         "accepted": accepted, "widths": a.widths}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{f'还有 {open_} 处，{failed} 页没查完' if open_ or failed else '每一项都在成品里找到了；再用 full-count 的 draw 抽几项细看'}")
    return 2 if failed else int(open_ > 0)


# ---- 用浏览器看页面

def reacted(calm, before, after):
    """除了本来就在动的，有没有东西变了、出现了或消失了。"""
    rows = lambda snap: {i[0]: tuple(i[1:]) for i in snap}
    c, b, a = rows(calm), rows(before), rows(after)
    busy = {i for i in c.keys() | b.keys() if c.get(i) != b.get(i)}
    return any(b.get(i) != a.get(i) for i in (b.keys() | a.keys()) - busy)


def settle(page, ms=400):
    try:
        page.wait_for_load_state("networkidle", timeout=6000)
    except Exception:
        pass
    page.evaluate("document.fonts && document.fonts.ready.then(() => 1)")
    page.wait_for_timeout(ms)


def sweep(page):
    """慢慢滚到底，把懒加载和滚动动画都触发一遍，返回动过的地方。"""
    y, step = 0, int(page.viewport_size["height"] * 0.7)
    while y < min(page.evaluate("document.documentElement.scrollHeight"), 40000):
        page.mouse.wheel(0, step)
        page.wait_for_timeout(220)
        y += step
    page.wait_for_timeout(500)
    page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
    try:
        page.wait_for_function("scrollY < 1", timeout=3000)
    except Exception:
        pass
    page.wait_for_timeout(500)
    uniq = []
    for m in page.evaluate(MOVED):
        if not any(near(m, u, 0.6) for u in uniq):
            uniq.append(m)
    return uniq


def try_controls(page, url, limit):
    """逐个悬停和点击，看有没有反应。点击时拦下一切会改数据的请求。"""
    found = page.evaluate(CONTROLS)
    todo = found[:limit]
    page.route("**/*", lambda r: r.continue_() if r.request.method in ("GET", "HEAD") else r.abort())
    for c in todo:
        sel = page.locator(f'[data-pc="{c["i"]}"]').first
        try:
            sel.scroll_into_view_if_needed(timeout=1500)
            page.mouse.move(1, 1)
            page.wait_for_timeout(200)
            calm = page.evaluate(SNAP)
            page.wait_for_timeout(120)
            before = page.evaluate(SNAP)
            sel.hover(timeout=1500)
            page.wait_for_timeout(300)
            after = page.evaluate(SNAP)
            c["hover"] = reacted(calm, before, after)
            if c["click"] and not SAFE_CLICK.search(c["label"]):
                at = page.url
                sel.click(timeout=1500)
                page.wait_for_timeout(400)
                gone = page.url.split("#")[0] != at.split("#")[0]
                c["clicked"] = gone or page.url != at or reacted(calm, after, page.evaluate(SNAP))
                if c["clicked"]:
                    page.goto(url, wait_until="load", timeout=30000)
                    settle(page, 200)
                    page.evaluate(CONTROLS)
        except Exception as e:
            c["error"] = type(e).__name__
    return todo, max(0, len(found) - limit)


def look(browser, url, widths, out, name, limit, twice):
    data = {"url": url, "widths": {}, "hosts": [], "errors": [], "unstable": []}
    for n, w in enumerate(widths):
        ctx = browser.new_context(viewport={"width": w, "height": 900 if w > 600 else 844})
        ctx.add_init_script(WATCH)
        page = ctx.new_page()
        if n == 0:
            page.on("request", lambda r: data["hosts"].append(up.urlsplit(r.url).hostname or ""))
            page.on("pageerror", lambda e: data["errors"].append(str(e)))
        res = page.goto(url, wait_until="load", timeout=45000)
        if res and res.status >= 400:
            raise RuntimeError(f"{url} 返回 {res.status}")
        settle(page)
        moving = sweep(page)
        shot = page.evaluate(COLLECT)
        links = shot.pop("links")
        shot["moving"] = moving
        shot["said"] = norm(page.evaluate("document.body.innerText"))
        page.screenshot(path=str(out / f"{name}-{w}.png"), full_page=True)
        if twice:
            page.reload(wait_until="load")
            settle(page)
            both = sweep(page)
            # 两次都动的才算参考页的动效
            shot["moving"] = [m for m in moving if any(near(m, x, 0.3) for x in both)]
            again = {norm(i["text"]) for i in page.evaluate(COLLECT)["items"] if i["kind"] == "text"}
            wob = [i for i in shot["items"] if i["kind"] == "text" and norm(i["text"]) not in again]
            data["unstable"] += [i["text"] for i in wob if i["text"] not in data["unstable"]]
            shot["items"] = [i for i in shot["items"] if i not in wob]
        data["widths"][str(w)] = shot
        if n == 0:
            data["links"] = links
            data["sections"] = page.evaluate(SECTIONS)
            data["controls"], data["untried"] = try_controls(page, url, limit)
        ctx.close()
    data["hosts"] = sorted(set(data["hosts"]))
    data["errors"] = sorted(set(data["errors"]))
    (out / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def solo(url, a, out):
    from playwright.sync_api import sync_playwright
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        try:
            return look(b, url, a.widths, out, "page", a.controls, False)
        finally:
            b.close()


def compare(ref_url, clone_url, a, out):
    from concurrent.futures import ThreadPoolExecutor
    from playwright.sync_api import sync_playwright
    out.mkdir(parents=True, exist_ok=True)

    def one(args):
        url, name, twice = args
        with sync_playwright() as p:
            b = p.chromium.launch()
            try:
                return look(b, url, a.widths, out, name, a.controls, twice)
            finally:
                b.close()
    with ThreadPoolExecutor(2) as pool:
        ref, clone = pool.map(one, [(ref_url, "ref", True), (clone_url, "clone", False)])
    if sum(i["kind"] == "text" for i in ref["widths"][str(a.widths[0])]["items"]) < 3:
        raise RuntimeError("参考页上几乎没有文字，可能被拦了或要登录，看一眼 ref 的截图")
    found, notes = judge_page(ref, clone, ref_url, clone_url)
    found = list({f[0]: f for f in found}.values())
    return ref, found, notes


def show(ref_url, clone_url, found, notes, accepted, out):
    open_ = [f for f in found if f[0] not in accepted]
    print(f"\n{ref_url}\n  对 {clone_url}")
    groups = {}
    for i, cat, text in open_:
        groups.setdefault(cat, []).append((i, text))
    for cat, rows in groups.items():
        print(f"  {cat} {len(rows)}")
        for i, text in rows[:12]:
            print(f"    {i} {text}")
        if len(rows) > 12:
            print(f"    ……还有 {len(rows) - 12} 处，见 {out / 'diff.json'}")
    for i, cat, text in found:
        if i in accepted:
            print(f"  认可的差异 {cat} {text}：{accepted[i]}")
    for n in notes:
        print(f"  留意：{n}")
    print(f"  {'还有 ' + str(len(open_)) + ' 处差异' if open_ else '没发现差异'}；截图在 {out}")
    (out / "diff.json").write_text(json.dumps([dict(id=i, kind=c, what=t, accepted=accepted.get(i)) for i, c, t in found],
                                              ensure_ascii=False, indent=1), encoding="utf-8")
    return len(open_)


def clean(url):
    p = up.urlsplit(url)
    return f"{p.scheme}://{p.netloc}{p.path.rstrip('/')}"


def unlisted(refs, listed, skip):
    """参考页上链到的站内页，既没列进来，也没写为什么不做。"""
    have, out = {clean(u) for u in listed}, set()
    for ref in refs:
        host = up.urlsplit(ref["url"]).netloc
        for l in ref["links"]:
            u = clean(l["href"])
            if up.urlsplit(u).netloc == host and u not in have and not any(fnmatch.fnmatch(u, s.rstrip("/")) for s in skip) \
                    and not re.search(r"\.(pdf|zip|png|jpe?g|svg|xml|dmg|exe)$", u):
                out.add(u)
    return sorted(out)


def main(argv=None):
    p = argparse.ArgumentParser(description="逐项比参考页和复刻页")
    s = p.add_subparsers(dest="cmd", required=True)
    c = s.add_parser("compare")
    c.add_argument("ref")
    c.add_argument("clone")
    m = s.add_parser("all")
    m.add_argument("pages", type=pathlib.Path)
    o = s.add_parser("solo")
    o.add_argument("urls", nargs="+")
    q = s.add_parser("parts")
    q.add_argument("--again", action="store_true")
    v = s.add_parser("built")
    for x in (q, v):
        x.add_argument("pages", type=pathlib.Path)
    for x in (c, m, o, q, v):
        x.add_argument("--widths", type=lambda v: [int(i) for i in v.split(",")], default=[1440, 768, 390])
        x.add_argument("--controls", type=int, default=60)
        x.add_argument("--accept", type=pathlib.Path)
        x.add_argument("--out", type=pathlib.Path, default=pathlib.Path("clone/pagecheck"))
    a = p.parse_args(argv)
    accepted = {}
    if a.accept:
        for x in json.loads(a.accept.read_text(encoding="utf-8")):
            if not str(x.get("why", "")).strip():
                p.error(f"--accept 里 {x.get('id')} 没写原因")
            accepted[x["id"]] = x["why"]
    if a.cmd in ("parts", "built"):
        try:
            return cmd_parts(a) if a.cmd == "parts" else cmd_built(a, accepted)
        except Exception as e:
            print(f"没查成：{str(e).splitlines()[0][:300]}", file=sys.stderr)
            return 2
    if a.cmd == "solo":
        bad = failed = 0
        for u in a.urls:
            out = a.out / ("solo-" + tag_id(u))
            try:
                page = solo(u, a, out)
            except Exception as e:
                print(f"\n{u}\n  没查成：{str(e).splitlines()[0][:200]}")
                failed += 1
                continue
            bad += show(u, "（单独查）", judge_solo(page), [], accepted, out)
            failed += unfinished(page, u)
        return 2 if failed else int(bad > 0)
    if a.cmd == "compare":
        pages, skip = [{"ref": a.ref, "clone": a.clone}], None
    else:
        spec = json.loads(a.pages.read_text(encoding="utf-8"))
        pages, skip = spec["pages"], []
        if not pages:
            p.error("pages.json 里一个页面都没有")
        for x in spec.get("skip", []):
            if not str(x.get("why", "")).strip():
                p.error(f"skip 里 {x.get('ref')} 没写原因")
            skip.append(x["ref"])
    bad, failed, refs = 0, 0, []
    for x in pages:
        out = a.out / (tag_id(x["ref"]) + "-" + (re.sub(r"\W+", "-", up.urlsplit(x["ref"]).path).strip("-") or "home")[:40])
        try:
            ref, found, notes = compare(x["ref"], x["clone"], a, out)
        except Exception as e:
            print(f"\n{x['ref']}\n  没查成：{str(e).splitlines()[0][:200]}")
            failed += 1
            continue
        if not x.get("only"):
            refs.append(ref)
        bad += show(x["ref"], x["clone"], found, notes, accepted, out)
        failed += unfinished(ref, "参考页")
    if skip is not None:
        more = unlisted(refs, [x["ref"] for x in pages], skip)
        if more:
            bad += len(more)
            print(f"\n参考站还有 {len(more)} 个页面没列进来，也没写为什么不做：")
            for u in more[:30]:
                print(f"  {u}")
        a.pages.with_name("pagecheck.json").write_text(json.dumps(
            {"pages": digest(a.pages), "count": len(pages), "open": bad, "unfinished": failed, "accepted": accepted,
             "widths": a.widths}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n共 {len(pages)} 页，{bad} 处没解决，{failed} 页没查成或没查完")
    return 2 if failed else int(bad > 0)


def digest(path):
    return hashlib.sha1(pathlib.Path(path).read_bytes()).hexdigest()


def unfinished(page, name):
    if page["untried"]:
        print(f"  没查完：{name}还有 {page['untried']} 个控件没试，加大 --controls")
    return int(page["untried"] > 0)


def find_playwright():
    """当前 Python 没装 Playwright 时，换到装了它的那个。"""
    try:
        import playwright  # noqa: F401
        return
    except ImportError:
        pass
    exe = shutil.which("playwright")
    if exe and not os.environ.get("PAGECHECK_REEXEC"):
        first = open(exe, "rb").readline().decode("utf-8", "replace").strip()
        if first.startswith("#!") and "python" in first:
            os.environ["PAGECHECK_REEXEC"] = "1"
            py = first[2:].split()
            os.execv(py[0], [*py, os.path.abspath(__file__), *sys.argv[1:]])
    sys.exit("没找到 Playwright。装法：pip install playwright && playwright install chromium")


if __name__ == "__main__":
    find_playwright()
    sys.exit(main())
