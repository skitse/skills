#!/usr/bin/env python3
"""把原件里能量的量出来，写成 measure.json 和几张带时间码的图。

  measure.py video 片.mp4 -o 目录 [--start 秒] [--end 秒]
  measure.py image 图.png -o 目录
  measure.py glb   模型.glb -o 目录
  measure.py frames 片.mp4 --at 1.20-1.45 -o 目录 [--box x,y,w,h]   # 逐帧细看一小段
  measure.py still  片.mp4 --at 0,1.2,3.5 -o 目录                    # 导出原尺寸单帧，当附图用

只在本机跑，不上传。需要 ffmpeg、numpy、Pillow。
每个事件有编号（E01…），后面用 cover.py 核对提示词有没有漏掉它。
"""
import argparse, collections, json, math, os, struct, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageDraw

SW = 320            # 分析时的宽度
CELL = 5            # 一格 5 像素
THR = 14            # 单个像素算"变了"的门槛（0-255）
FULL = 0.35         # 超过这么多格在动，当成整个画面在动
WIDE = 0.4          # 画面分 40 块，超过这么多块里都有东西在动，当成镜头或整个场景在动
MAX_STRIPS = 40


def die(msg):
    sys.exit("measure: " + msg)


def probe(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path],
                       capture_output=True, text=True)
    if p.returncode:
        die("读不了这个文件：" + p.stderr.strip()[:200])
    d = json.loads(p.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    if not v:
        die("里面没有画面")
    a, b = (v.get("avg_frame_rate") or "0/1").split("/")
    fps = float(a) / float(b) if float(b) else 0
    if not fps:
        a, b = v["r_frame_rate"].split("/")
        fps = float(a) / float(b)
    w, h = v["width"], v["height"]
    rot = next((abs(int(s.get("rotation", 0))) for s in v.get("side_data_list", []) if "rotation" in s), 0)
    if rot in (90, 270):
        w, h = h, w
    tags = {**d["format"].get("tags", {}), **v.get("tags", {})}
    return dict(width=w, height=h, fps=round(fps, 4), duration=float(d["format"].get("duration", 0) or 0),
                audio=any(s["codec_type"] == "audio" for s in d["streams"]), tags=tags)


def read_frames(path, info, start, end):
    """逐帧吐出缩小后的画面。固定帧率输出，时间 = start + 序号 / fps。"""
    sh = max(CELL, round(SW * info["height"] / info["width"] / CELL) * CELL)
    cmd = ["ffmpeg", "-v", "error", "-ss", str(start)]
    if end:
        cmd += ["-to", str(end)]
    cmd += ["-i", path, "-an", "-vf", f"fps={info['fps']},scale={SW}:{sh}:flags=area", "-pix_fmt", "rgb24",
            "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = SW * sh * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(sh, SW, 3).astype(np.int16)
    p.stdout.close()
    p.wait()


def cells(mask):
    h, w = mask.shape
    m = mask.reshape(h // CELL, CELL, w // CELL, CELL).sum(axis=(1, 3))
    return m >= 3


def shift(a, b):
    """相位相关：b 相对 a 移动了多少像素 (dx, dy)，以及可信度。"""
    win = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1]))
    A, B = np.fft.fft2((a - a.mean()) * win), np.fft.fft2((b - b.mean()) * win)
    R = np.conj(A) * B
    r = np.real(np.fft.ifft2(R / (np.abs(R) + 1e-6)))
    y, x = np.unravel_index(np.argmax(r), r.shape)
    peak = float(r[y, x])
    if y > r.shape[0] // 2:
        y -= r.shape[0]
    if x > r.shape[1] // 2:
        x -= r.shape[1]
    return int(x), int(y), peak


def camera(a, b):
    """整屏运动：四个角各算一次位移，平均是平移，向外散开是推近。"""
    h, w = a.shape
    H, W = h // 2, w // 2
    out = []
    for sy, sx, oy, ox in ((0, 0, -1, -1), (0, W, -1, 1), (H, 0, 1, -1), (H, W, 1, 1)):
        dx, dy, pk = shift(a[sy:sy + H, sx:sx + W], b[sy:sy + H, sx:sx + W])
        if pk > 0.05:
            out.append((dx, dy, (dx * ox + dy * oy) / 2))
    if len(out) < 3:
        return None
    m = np.median(np.array(out, float), axis=0)
    return m


def palette(img, k=8):
    """占比最大的几种颜色。先粗分桶，再取桶内平均，桶太近的合并。"""
    a = np.asarray(img.convert("RGB").resize((240, max(1, round(240 * img.height / img.width))), Image.BOX)).reshape(-1, 3)
    q = (a // 16).astype(int)
    key = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
    out = []
    for kk, c in collections.Counter(key.tolist()).most_common(60):
        m = a[key == kk].mean(axis=0)
        for o in out:
            if np.abs(o[0] - m).max() < 18:
                o[1] += c
                break
        else:
            out.append([m, c])
    out.sort(key=lambda o: -o[1])
    return [dict(hex="#%02X%02X%02X" % tuple(int(round(v)) for v in m), share=round(c / len(a), 3))
            for m, c in out[:k] if c / len(a) >= 0.002]


def grab(path, t, width=None):
    vf = ["-vf", f"scale={width}:-2"] if width else []
    p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t):.4f}", "-i", path, "-frames:v", "1", *vf,
                        "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True)
    if not p.stdout:
        return None
    import io
    return Image.open(io.BytesIO(p.stdout)).convert("RGB")


def grabs(path, wants, width=480):
    """wants: [(秒, 标签)]。四个一起取，省时间。"""
    with ThreadPoolExecutor(4) as ex:
        return list(zip(ex.map(lambda w: grab(path, w[0], width), wants), [w[1] for w in wants]))


def sheet(items, out, cols=4, width=480):
    """items: [(图, 标签)]。标签写在图下面，不盖住画面。"""
    items = [(i, l) for i, l in items if i]
    if not items:
        return None
    cols = min(cols, len(items))
    hs = max(round(width * i.height / i.width) for i, _ in items)
    rows = math.ceil(len(items) / cols)
    S = Image.new("RGB", (cols * (width + 8), rows * (hs + 26)), "#202020")
    d = ImageDraw.Draw(S)
    for n, (i, l) in enumerate(items):
        x, y = (n % cols) * (width + 8), (n // cols) * (hs + 26)
        S.paste(i.resize((width, round(width * i.height / i.width)), Image.LANCZOS), (x, y))
        d.text((x + 6, y + hs + 5), l, fill="#FFE066", font_size=15)
    S.save(out, quality=90)
    return os.path.basename(out)


# ---------- 事件 ----------

def components(active, gap):
    """把时间上相差不超过 gap 帧、位置相邻的格子连成一件事。active: {帧: {(y, x)}}"""
    parent, where, comps = {}, {}, collections.defaultdict(list)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    last = {}            # (y, x) -> 最近一次活动的 (帧, 组)
    nid = 0
    for f in sorted(active):
        todo = active[f]
        here = {}
        for y, x in sorted(todo):
            near = set()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    k = (y + dy, x + dx)
                    if k in here:
                        near.add(find(here[k]))
                    if k in last and f - last[k][0] <= gap:
                        near.add(find(last[k][1]))
            if near:
                r = min(near)
                for o in near:
                    parent[o] = r
            else:
                r = nid
                parent[r] = r
                nid += 1
            here[(y, x)] = r
        for k, r in here.items():
            last[k] = (f, r)
            where[(f, *k)] = r
    for (f, y, x), r in where.items():
        comps[find(r)].append((f, y, x))
    return list(comps.values())


def ease_guess(curve):
    """curve: 0..1 的进度。只给估计，慢速收尾小于一个像素时看不见，结尾会偏早。"""
    c = np.array(curve, float)
    if len(c) < 5 or abs(c[-1] - c[0]) < 1e-6:
        return None
    p = (c - c[0]) / (c[-1] - c[0])
    half = next(i for i, v in enumerate(p) if v >= 0.5) / (len(p) - 1)
    if p.max() > 1.04:
        return "走到头又往回一点（多半是回弹，幅度看图量）"
    return "先快后慢" if half < 0.4 else "先慢后快" if half > 0.6 else "接近匀速或两头慢"


def describe_motion(comp, fps, sx, sy, gridw, gridh):
    by = collections.defaultdict(list)
    for f, y, x in comp:
        by[f].append((y, x))
    fr = sorted(by)
    cx = [np.mean([x for _, x in by[f]]) + .5 for f in fr]
    cy = [np.mean([y for y, _ in by[f]]) + .5 for f in fr]
    dx, dy = (cx[-1] - cx[0]) * CELL * sx, (cy[-1] - cy[0]) * CELL * sy
    ys, xs = [c[1] for c in comp], [c[2] for c in comp]
    box = [round(min(xs) * CELL * sx), round(min(ys) * CELL * sy),
           round((max(xs) - min(xs) + 1) * CELL * sx), round((max(ys) - min(ys) + 1) * CELL * sy)]
    far = max(abs(dx), abs(dy))
    out = dict(box=box)
    if far > 0.04 * max(gridw * CELL * sx, gridh * CELL * sy):
        out["moves"] = f"{'右' if dx > 0 else '左'} {abs(round(dx))}px" if abs(dx) >= abs(dy) else \
                       f"{'下' if dy > 0 else '上'} {abs(round(dy))}px"
        g = ease_guess(cx if abs(dx) >= abs(dy) else cy)
        if g:
            out["ease_guess"] = g
    else:
        out["moves"] = "原地变化（旋转、缩放、显隐、变色或文字更新，看图判断）"
    return out


def bundle(ev, win):
    """同一瞬间开始的局部变化有六处以上，多半是一件事（镜头刚停、灯光变了、一批东西一起动），合成一条。"""
    out, loc = [e for e in ev if e["kind"] != "局部在动"], [e for e in ev if e["kind"] == "局部在动"]
    while loc:
        g = [e for e in loc if e["start"] - loc[0]["start"] <= win + 1e-6]
        loc = loc[len(g):]
        if len(g) < 6:
            out += g
            continue
        x, y = min(e["box"][0] for e in g), min(e["box"][1] for e in g)
        out.append(dict(kind="多处一起在动", start=g[0]["start"], end=max(e["end"] for e in g),
                        moves=f"{len(g)} 处，看图判断是一件事还是几件事",
                        box=[x, y, max(e["box"][0] + e["box"][2] for e in g) - x, max(e["box"][1] + e["box"][3] for e in g) - y],
                        places=[e["box"] for e in g[:20]]))
    return sorted(out, key=lambda e: (e["start"], e["end"]))


def video(a):
    info = probe(a.file)
    start, end = a.start, a.end
    os.makedirs(a.out, exist_ok=True)
    fps = info["fps"]
    sh = max(CELL, round(SW * info["height"] / info["width"] / CELL) * CELL)
    sx, sy = info["width"] / SW, info["height"] / sh
    gw, gh = SW // CELL, sh // CELL
    active, full, cuts, flashes = {}, [], [], []
    prev = pg = None
    pend = None                               # 突变：(帧号, 突变前的画面)
    jumps, level = {}, []                     # 突变帧的整屏位移；每帧平均变化量
    still, n = [], 0
    grays = collections.deque(maxlen=6)       # 隔 5 帧比一次，慢速移动才看得出来
    slow, spread = {}, []
    for n, f in enumerate(read_frames(a.file, info, start, end)):
        g = f.mean(axis=2)
        level.append(0.0)
        spread.append(0.0)
        grays.append(g)
        if prev is not None:
            d = np.abs(f - prev).max(axis=2)
            m = d > THR
            c = cells(m)
            frac = float(c.mean())
            by, bx = max(1, c.shape[0] // 5), max(1, c.shape[1] // 8)
            blocks = [c[y:y + by, x:x + bx].any() for y in range(0, c.shape[0], by) for x in range(0, c.shape[1], bx)]
            spread[n] = float(np.mean(blocks))
            level[n] = float(d.mean())
            jump = frac > 0.6 and float(d.mean()) > 22
            if pend and (n - pend[0]) <= 6 and float(np.abs(f - pend[1]).mean()) < 6 and \
                    float(np.abs(prev - pend[1]).mean()) > 12:
                flashes.append((pend[0], n))
                jumps.pop(pend[0], None)
                pend = None
            elif jump:
                jumps[n] = camera(pg, g)
                if not pend or n - pend[0] > 6:
                    pend = (n, prev)
            elif frac > FULL:
                full.append((n, camera(pg, g)))
            elif c.any():
                active[n] = set(zip(*(v.tolist() for v in np.nonzero(c))))
            else:
                still.append(n)
        if len(grays) == 6 and n % 5 == 0 and np.median(spread[-6:]) > WIDE:
            slow[n] = camera(grays[0], g)
        prev, pg = f, g
    total = n + 1
    T = lambda k: round(start + k / fps, 3)
    # 硬切要比前后几帧都突出得多；快速平移时每一帧都变得厉害，不算切
    for k, cam in jumps.items():
        near = max(np.median(level[max(1, k - 3):k] or [0]), np.median(level[k + 1:k + 4] or [0]))
        if level[k] > 2.2 * near and not (cuts and k - cuts[-1] <= 1):
            cuts.append(k)
        else:
            full.append((k, cam))
    have = {k for k, _ in full} | set(cuts)
    for k in list(active):
        if k not in have and np.median(spread[max(0, k - 5):k + 6]) > WIDE:
            full.append((k, None))
            del active[k]
    full.sort(key=lambda q: q[0])

    ev = []
    for k in cuts:
        ev.append(dict(kind="硬切", start=T(k), end=T(k)))
    for s, e in flashes:
        ev.append(dict(kind="闪一下", start=T(s), end=T(e), frames=e - s))
    # 整屏运动按连续段合并，切点处断开
    seg = []
    for k, cam in full:
        if seg and k - seg[-1][-1][0] <= max(3, fps * 0.2) and not any(seg[-1][-1][0] < q <= k for q in cuts):
            seg[-1].append((k, cam))
        else:
            seg.append([(k, cam)])
    for s in seg:
        if len(s) < 3:
            continue
        e = dict(kind="整屏在动", start=T(s[0][0] - 1), end=T(s[-1][0]))
        lo, hi = s[0][0], s[-1][0]
        v = [c for k, c in slow.items() if lo + 4 <= k <= hi and c is not None]
        if len(v) < max(1, (hi - lo) // 5 * 0.6):          # 移动太快，隔 5 帧已经对不上，改用逐帧的
            v = [c for _, c in s if c is not None]
            v = v if len(v) >= max(3, len(s) // 3) else []
        if v:
            tot = np.sum(v, axis=0) * [sx, sy, (sx + sy) / 2]
            pan = []
            if abs(tot[0]) > 0.03 * info["width"]:
                pan.append(f"画面内容向{'右' if tot[0] > 0 else '左'}移约 {abs(round(tot[0]))}px")
            if abs(tot[1]) > 0.03 * info["height"]:
                pan.append(f"画面内容向{'下' if tot[1] > 0 else '上'}移约 {abs(round(tot[1]))}px")
            if abs(tot[2]) > 0.03 * info["width"]:
                pan.append("向外散开（推近或放大）" if tot[2] > 0 else "向内收（拉远或缩小）")
            e["camera_guess"] = "；".join(pan) or "没有明显的整体平移或缩放，可能是主体在动或画面在变"
        ev.append(e)
    # 局部运动按切点分段再连通
    bounds = [0, *cuts, total]
    for lo, hi in zip(bounds, bounds[1:]):
        part = {k: v for k, v in active.items() if lo <= k < hi and k not in cuts}
        for comp in components(part, gap=max(2, round(fps * 0.1))):
            fr = [c[0] for c in comp]
            if len(comp) < 6 or max(fr) == min(fr) and len(comp) < 20:
                continue
            ev.append(dict(kind="局部在动", start=T(min(fr) - 1), end=T(max(fr)),
                           **describe_motion(comp, fps, sx, sy, gw, gh)))
    ev = bundle(sorted(ev, key=lambda e: (e["start"], e["end"])), 3 / fps)
    dropped = 0
    if len(ev) > 400:
        keep = sorted(ev, key=lambda e: (e["kind"] == "局部在动", -(e["end"] - e["start"])))[:400]
        dropped = len(ev) - 400
        ev = sorted(keep, key=lambda e: e["start"])
    for i, e in enumerate(ev, 1):
        e["id"] = f"E{i:02d}"
        e["dur"] = round(e["end"] - e["start"], 3)

    # 图：总览，再给每个事件一条连续帧
    dur = total / fps
    step = max(1.0, dur / 24)
    ts = sorted({round(start + min(dur - 1 / fps, x), 3) for x in np.arange(0, dur, step)} |
                {round(T(k) + 0.5 / fps, 3) for k in cuts[:24]})
    over = grabs(a.file, [(t, f"{t:.2f}s") for t in ts])
    files = [sheet(over, os.path.join(a.out, "overview.jpg"))]
    order = sorted(ev, key=lambda e: {"闪一下": 0, "硬切": 1, "整屏在动": 2}.get(e["kind"], 3))[:MAX_STRIPS]
    for e in order:
        pad = 2 / fps
        s, t = e["start"] - pad, e["end"] + pad
        k = int(min(8, max(4, round((t - s) * fps) + 1)))
        shots = []
        for x in np.linspace(max(start, s), min(start + dur - 1 / fps, t), k):
            fr = round((x - start) * fps)
            shots.append((start + (fr + 0.25) / fps, f"{start + fr / fps:.3f}s  f{fr}"))
        e["strip"] = sheet(grabs(a.file, shots), os.path.join(a.out, f"{e['id']}.jpg"))
    marks = [start + dur * q for q in (0.02, 0.25, 0.5, 0.75, 0.98)] + [T(k) + 2 / fps for k in cuts[:20]]
    pal = []
    for im, t in grabs(a.file, [(min(t, start + dur - 1.5 / fps), t) for t in sorted(marks)], None):
        if im:
            pal.append(dict(t=round(t, 2), colors=palette(im)))
    out = dict(type="video", file=os.path.abspath(a.file), info=info, frames=total, analysed=[start, round(start + dur, 3)],
               events=ev, palette=pal, sheets=[f for f in files if f], audio=sound(a.file, start, end) if info["audio"] else None,
               still_share=round(len(still) / max(1, total - 1), 3), dropped_events=dropped,
               no_strip=[e["id"] for e in ev if "strip" not in e])
    save(out, a.out)


def sound(path, start, end):
    cmd = ["ffmpeg", "-v", "error", "-ss", str(start)] + (["-to", str(end)] if end else []) + \
          ["-i", path, "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"]
    x = np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.int16).astype(np.float32) / 32768
    k = 160                                    # 20 毫秒
    if len(x) < k * 10:
        return None
    r = 20 * np.log10(np.sqrt((x[:len(x) // k * k].reshape(-1, k) ** 2).mean(axis=1)) + 1e-5)
    hits, last = [], -99
    for i in range(3, len(r)):
        if r[i] > -45 and r[i] - r[i - 3:i].mean() > 9 and i - last > 5:
            hits.append(round(start + i * 0.02, 2))
            last = i
    return dict(onsets=hits[:200], silent_share=round(float((r < -50).mean()), 3),
                note="onsets 是声音突然变响的时刻，用来对画面；听不出是什么声音")


def frames(a):
    info = probe(a.file)
    s, t = (float(v) for v in a.at.split("-"))
    os.makedirs(a.out, exist_ok=True)
    fps = info["fps"]
    lo, hi = math.floor(s * fps), math.ceil(t * fps)
    if hi - lo + 1 > 48:
        die(f"这一段有 {hi - lo + 1} 帧，一次最多看 48 帧，把范围缩小")
    box = [int(v) for v in a.box.split(",")] if a.box else None
    shots = []
    for im, l in grabs(a.file, [((f + 0.25) / fps, f"{f / fps:.3f}s  f{f}") for f in range(lo, hi + 1)], None):
        if im and box:
            im = im.crop((box[0], box[1], box[0] + box[2], box[1] + box[3]))
        shots.append((im, l))
    name = f"frames_{s:.2f}-{t:.2f}.jpg"
    print(os.path.join(a.out, sheet(shots, os.path.join(a.out, name), cols=4, width=480) or "没有画面"))


def still(a):
    info = probe(a.file)
    os.makedirs(a.out, exist_ok=True)
    for t in (float(v) for v in a.at.split(",")):
        fr = round(t * info["fps"])
        im = grab(a.file, (fr + 0.25) / info["fps"])
        if not im:
            print(f"{t:g} 秒没有画面，片长 {info['duration']:.2f} 秒", file=sys.stderr)
            continue
        p = os.path.join(a.out, f"f{fr:04d}_{fr / info['fps']:.2f}s.png")
        im.save(p)
        print(p)


# ---------- 图片和模型文件 ----------

RECIPE = ("parameters", "prompt", "workflow", "negative_prompt", "sd-metadata", "invokeai_metadata", "dream",
          "comment", "description", "usercomment", "imagedescription", "software", "xml:com.adobe.xmp")


def image(a):
    os.makedirs(a.out, exist_ok=True)
    im = Image.open(a.file)
    meta = {str(k): str(v)[:20000] for k, v in im.info.items() if str(k).lower() in RECIPE}
    try:
        from PIL.ExifTags import TAGS
        ex = im.getexif()
        for k, v in {**ex, **ex.get_ifd(0x8769)}.items():
            if str(TAGS.get(k, k)).lower() in RECIPE:
                v = v.decode("utf-8", "replace") if isinstance(v, bytes) else str(v)
                meta.setdefault(str(TAGS.get(k, k)), v[:20000])
    except Exception:
        pass
    raw = open(a.file, "rb").read()
    im = im.convert("RGB")
    crops = []
    for r in range(3):
        for c in range(3):
            w, h = im.width / 3, im.height / 3
            n = f"crop_{r + 1}{c + 1}.png"
            q = im.crop((round(max(0, (c - .06) * w)), round(max(0, (r - .06) * h)),
                         round(min(im.width, (c + 1.06) * w)), round(min(im.height, (r + 1.06) * h))))
            if max(q.size) < 1000:
                z = 1000 / max(q.size)
                q = q.resize((round(q.width * z), round(q.height * z)), Image.LANCZOS)
            q.save(os.path.join(a.out, n))
            crops.append(n)
    save(dict(type="image", file=os.path.abspath(a.file), info=dict(width=im.width, height=im.height),
              recipe=meta, c2pa=b"c2pa" in raw, palette=[dict(t=0, colors=palette(im, 12))], crops=crops, events=[]), a.out)


def glb(a):
    b = open(a.file, "rb").read()
    if b[:4] == b"glTF":
        n = struct.unpack("<I", b[12:16])[0]
        j = json.loads(b[20:20 + n])
    else:
        j = json.loads(b)
    acc = j.get("accessors", [])
    meshes = []
    for m in j.get("meshes", []):
        ps = m["primitives"]
        pos = [acc[p["attributes"]["POSITION"]] for p in ps if "POSITION" in p.get("attributes", {})]
        meshes.append(dict(name=m.get("name"), vertices=sum(p["count"] for p in pos),
                           triangles=sum(acc[p["indices"]]["count"] // 3 for p in ps if "indices" in p),
                           size=[round(max(p["max"][i] for p in pos) - min(p["min"][i] for p in pos), 4) for i in range(3)]
                           if pos and all("max" in p and "min" in p for p in pos) else None,
                           materials=sorted({p["material"] for p in ps if "material" in p})))
    nodes = [dict(i=i, **{k: v[k] for k in ("name", "mesh", "children", "translation", "rotation", "scale") if k in v})
             for i, v in enumerate(j.get("nodes", []))]
    anim = []
    for x in j.get("animations", []):
        t = [acc[s["input"]].get("max", [0])[0] for s in x["samplers"]]
        anim.append(dict(name=x.get("name"), seconds=round(max(t, default=0), 3),
                         targets=sorted({f"{c['target'].get('node')}.{c['target']['path']}" for c in x["channels"]})[:60],
                         interpolation=sorted({s.get("interpolation", "LINEAR") for s in x["samplers"]})))
    os.makedirs(a.out, exist_ok=True)
    save(dict(type="glb", file=os.path.abspath(a.file), info=dict(generator=j.get("asset", {}).get("generator")),
              nodes=nodes, meshes=meshes, materials=j.get("materials", []), animations=anim,
              extensions=j.get("extensionsUsed", []), events=[], palette=[]), a.out)


def save(d, out):
    p = os.path.join(out, "measure.json")
    json.dump(d, open(p, "w"), ensure_ascii=False, indent=1)
    print(p)
    i = d["info"]
    if d["type"] == "video":
        print(f"{i['width']}x{i['height']} {i['fps']}fps {d['frames']} 帧，静止帧占 {d['still_share']:.0%}")
        for e in d["events"][:80]:
            more = " ".join(str(e[k]) for k in ("moves", "ease_guess", "camera_guess") if e.get(k))
            print(f"{e['id']} {e['start']:.3f}-{e['end']:.3f}s {e['kind']} {more} {e.get('box', '')}")
        if len(d["events"]) > 80:
            print(f"… 共 {len(d['events'])} 个，其余见 measure.json")
        if d["dropped_events"]:
            print(f"注意：事件太多，丢了 {d['dropped_events']} 个小的。用 --start/--end 分段量。")
    elif d["type"] == "image":
        print(f"{i['width']}x{i['height']}，文件里{'带着生成信息：' + '、'.join(d['recipe']) if d['recipe'] else '没有留下生成信息'}")
    else:
        print(f"{len(d['nodes'])} 个节点，{len(d['meshes'])} 个网格，{len(d['animations'])} 段动画")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["video", "image", "glb", "frames", "still"])
    ap.add_argument("file")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float)
    ap.add_argument("--at")
    ap.add_argument("--box")
    a = ap.parse_args()
    if not os.path.exists(a.file):
        die("没有这个文件：" + a.file)
    if a.what in ("frames", "still") and not a.at:
        die("frames 要写 --at 起-止，still 要写 --at 秒,秒")
    dict(video=video, image=image, glb=glb, frames=frames, still=still)[a.what](a)


if __name__ == "__main__":
    main()
