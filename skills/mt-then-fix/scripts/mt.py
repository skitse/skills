#!/usr/bin/env python3
"""Machine-translate a text file, paragraph by paragraph, with no LLM involved.

Usage:
  mt.py translate IN OUT --to en [--from zh] [--engine auto|google|deepl]
  mt.py translate IN OUT --to en --from zh --via ja      # detour: zh -> ja -> en
  mt.py roundtrip IN OUT --via en[,ja,...] --from zh [--keep-hops PREFIX]   # zh -> en -> ja -> zh
  mt.py diff MT_FILE FINAL_FILE [--level light|medium|heavy]  # how much of the machine translation was changed

Engines, tried in order: Google's free web endpoint (no key); DeepL if DEEPL_API_KEY
is set; Argos Translate (offline NMT) if installed. --engine picks one. Fenced code blocks pass through untouched.
Paragraphs (blank-line separated) stay aligned 1:1 with the input.
Stdlib only.
"""
import argparse, difflib, json, os, re, sys, time, urllib.parse, urllib.request

GOOGLE_CODES = {"zh": "zh-CN", "zh-cn": "zh-CN", "zh-tw": "zh-TW"}
DEEPL_TARGET = {"en": "EN-US", "zh": "ZH-HANS", "zh-cn": "ZH-HANS", "zh-tw": "ZH-HANT", "pt": "PT-BR"}
CHUNK = 4000  # chars per request
LIMITS = {"light": 0.15, "medium": 0.25, "heavy": 0.40}  # max share of MT changed, per level


def google(text, src, tgt):
    url = "https://translate.googleapis.com/translate_a/single"
    params = {"client": "gtx", "sl": GOOGLE_CODES.get(src.lower(), src), "tl": GOOGLE_CODES.get(tgt.lower(), tgt), "dt": "t"}
    data = urllib.parse.urlencode({"q": text}).encode()
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), data=data,
                                 headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/x-www-form-urlencoded;charset=utf-8"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.loads(r.read().decode("utf-8"))
    return "".join(seg[0] for seg in body[0] if seg and seg[0])


def deepl(text, src, tgt):
    key = os.environ.get("DEEPL_API_KEY")
    if not key:
        raise RuntimeError("DEEPL_API_KEY not set")
    host = "api-free.deepl.com" if key.endswith(":fx") else "api.deepl.com"
    form = {"text": text, "target_lang": DEEPL_TARGET.get(tgt.lower(), tgt.upper()), "preserve_formatting": "1"}
    if src and src != "auto":
        form["source_lang"] = src.split("-")[0].upper()
    req = urllib.request.Request(f"https://{host}/v2/translate", data=urllib.parse.urlencode(form).encode(),
                                 headers={"Authorization": f"DeepL-Auth-Key {key}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))["translations"][0]["text"]


def argos(text, src, tgt):
    """Offline NMT (not an LLM). Needs `pip install argostranslate`; downloads the
    language-pair model (~100MB) on first use. Pivots through English if needed."""
    try:
        import argostranslate.package, argostranslate.translate
    except ImportError:
        raise RuntimeError("argostranslate not installed (pip install argostranslate)")
    s, t = src.split("-")[0].lower(), tgt.split("-")[0].lower()
    if s == "auto":
        raise RuntimeError("argos needs --from")
    installed = {(p.from_code, p.to_code) for p in argostranslate.package.get_installed_packages()}
    need = [(s, t)] if s == "en" or t == "en" else [(s, "en"), ("en", t)]
    if any(pair not in installed for pair in need):
        argostranslate.package.update_package_index()
        avail = argostranslate.package.get_available_packages()
        for pair in need:
            if pair in installed:
                continue
            pkg = next((p for p in avail if (p.from_code, p.to_code) == pair), None)
            if pkg is None:
                raise RuntimeError(f"no argos model for {pair[0]}->{pair[1]}")
            argostranslate.package.install_from_path(pkg.download())
    return argostranslate.translate.translate(text, s, t)


def translate_chunk(text, src, tgt, engine):
    order = {"auto": [google, deepl, argos], "google": [google], "deepl": [deepl], "argos": [argos]}[engine]
    errors = []
    for fn in order:
        for attempt in range(3):
            try:
                return fn(text, src, tgt), fn.__name__
            except Exception as e:  # network, rate limit, missing key
                errors.append(f"{fn.__name__}: {e}")
                if "not set" in str(e) or "not installed" in str(e) or "needs --from" in str(e) or "no argos model" in str(e):
                    break
                time.sleep(1.5 * (attempt + 1))
    raise SystemExit("translation failed:\n  " + "\n  ".join(errors))


def split_paragraphs(text):
    """Blank-line separated blocks; a fenced code block stays one block."""
    blocks, cur, in_fence = [], [], False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            in_fence = not in_fence
        if not in_fence and line.strip() == "" and cur:
            blocks.append("\n".join(cur)); cur = []
        elif not (line.strip() == "" and not cur and not in_fence):
            cur.append(line)
    if cur:
        blocks.append("\n".join(cur))
    return blocks


def pieces(block):
    """Split an over-long block at sentence ends so each request stays under CHUNK."""
    if len(block) <= CHUNK:
        return [block]
    sents = re.split(r"(?<=[。！？!?.；;])", block)
    out, cur = [], ""
    for s in sents:
        if len(cur) + len(s) > CHUNK and cur:
            out.append(cur); cur = ""
        cur += s
    if cur:
        out.append(cur)
    return out


def translate_text(text, src, tgt, engine):
    out, used = [], set()
    for block in split_paragraphs(text):
        if block.lstrip().startswith("```"):
            out.append(block); continue
        parts = []
        for p in pieces(block):
            t, name = translate_chunk(p, src, tgt, engine)
            parts.append(t); used.add(name)
            time.sleep(0.3)
        out.append("".join(parts))
    return "\n\n".join(out) + "\n", used


def change_ratio(a, b):
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    changed = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal")
    return changed / max(len(a), 1)


def run_chain(text, langs, engine, keep_hops=None):
    """Translate through langs[0] -> langs[1] -> ... ; save each intermediate hop."""
    used, cur = set(), text
    for n, (a, b) in enumerate(zip(langs, langs[1:]), 1):
        if a == "auto" and n > 1:
            a = langs[n - 1]
        cur, u = translate_text(cur, a, b, engine)
        used |= u
        if keep_hops and n < len(langs) - 1:
            open(f"{keep_hops}.{n}.{b}.md", "w", encoding="utf-8").write(cur)
    return cur, used


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("translate", "roundtrip"):
        p = sub.add_parser(name)
        p.add_argument("infile"); p.add_argument("outfile")
        p.add_argument("--from", dest="src", default="auto")
        p.add_argument("--engine", default="auto", choices=["auto", "google", "deepl", "argos"])
        p.add_argument("--keep-hops", metavar="PREFIX", help="save each intermediate text as PREFIX.N.LANG.md")
        if name == "translate":
            p.add_argument("--to", dest="tgt", required=True)
            p.add_argument("--via", default="", help="optional detour languages before the target, e.g. ja or ja,de")
        else:
            p.add_argument("--via", required=True, help="pivot language(s), comma-separated for a chain, e.g. en or en,ja")
    d = sub.add_parser("diff"); d.add_argument("mt"); d.add_argument("final")
    d.add_argument("--level", default="light", choices=list(LIMITS))
    a = ap.parse_args()

    if a.cmd == "diff":
        mt, final = open(a.mt, encoding="utf-8").read(), open(a.final, encoding="utf-8").read()
        r = change_ratio(mt, final)
        print(f"changed: {r:.1%} of the machine translation")
        lim = LIMITS[a.level]
        if r > lim:
            print(f"WARNING: over {lim:.0%} ({a.level}). Recheck each edit; revert any outside this level's scope.")
        return

    text = open(a.infile, encoding="utf-8").read()
    via = [x.strip() for x in a.via.split(",") if x.strip()]
    if a.cmd == "translate":
        langs = [a.src] + via + [a.tgt]
    else:
        if a.src == "auto":
            sys.exit("roundtrip needs --from (the language to come back to)")
        langs = [a.src] + via + [a.src]
    if len(langs) > 2 and a.src == "auto":
        sys.exit("a chain needs --from")
    result, used = run_chain(text, langs, a.engine, a.keep_hops)
    open(a.outfile, "w", encoding="utf-8").write(result)
    print(f"wrote {a.outfile} ({len(result)} chars) via {', '.join(sorted(used))}; path {' -> '.join(langs)}")


if __name__ == "__main__":
    main()
