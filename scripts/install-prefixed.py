#!/usr/bin/env python3
"""Install this repo's skills into a harness skills dir with a name prefix.

The repo keeps the original names. Each skill is copied to <target>/<prefix><name>/
and only the copy's frontmatter `name:` is rewritten. Default is dry-run.

  install-prefixed.py                     # dry-run, target ~/.codex/skills
  install-prefixed.py --apply
  install-prefixed.py --target ~/x/skills --prefix skit- --apply

Safety: it only ever deletes directories that carry the marker file it wrote
itself (.prefixed-install). Unprefixed entries with the same skill name are
reported as duplicates and never touched.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

MARKER = ".prefixed-install"
SKIP = {".git", ".DS_Store", "__pycache__", "node_modules"}
NAME_RE = re.compile(r"^name:\s*(.+?)\s*$", re.M)


def frontmatter_name(skill_md: Path):
    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    m = NAME_RE.search(text[: end + 1])
    return m.group(1).strip("\"'") if m else None


def discover(src: Path):
    """Every dir with a SKILL.md (nested ones included), skipping .git etc."""
    found = []
    for md in sorted(src.rglob("SKILL.md")):
        if any(p in SKIP for p in md.relative_to(src).parts):
            continue
        name = frontmatter_name(md)
        if name:
            found.append((name, md.parent))
        else:
            print(f"! skip (no frontmatter name): {md}", file=sys.stderr)
    return found


def copy_tree(src: Path, dst: Path):
    shutil.copytree(
        src, dst, ignore=shutil.ignore_patterns(*SKIP), symlinks=True
    )


def rewrite_name(skill_md: Path, new_name: str):
    text = skill_md.read_text(encoding="utf-8")
    end = text.find("\n---", 3)
    head, tail = text[: end + 1], text[end + 1 :]
    head = NAME_RE.sub(f"name: {new_name}", head, count=1)
    skill_md.write_text(head + tail, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(Path(__file__).resolve().parent.parent / "skills"))
    ap.add_argument("--target", default="~/.codex/skills")
    ap.add_argument("--prefix", default="skit-")
    ap.add_argument("--apply", action="store_true", help="actually write (default: dry-run)")
    a = ap.parse_args()

    src = Path(a.src).expanduser()
    tgt = Path(a.target).expanduser()
    skills = discover(src)
    want = {f"{a.prefix}{n}": d for n, d in skills}

    print(f"{'APPLY' if a.apply else 'DRY-RUN'}  src={src}  target={tgt}  prefix={a.prefix!r}\n")

    # stale: ours (marker present) but no longer in the repo
    stale = [
        p for p in sorted(tgt.glob(f"{a.prefix}*"))
        if p.is_dir() and (p / MARKER).exists() and p.name not in want
    ]
    for p in stale:
        print(f"  remove stale   {p.name}")
        if a.apply:
            shutil.rmtree(p)

    for new, d in want.items():
        dst = tgt / new
        if dst.exists() or dst.is_symlink():
            if dst.is_dir() and (dst / MARKER).exists():
                verb = "refresh"
            else:
                print(f"  ! CONFLICT     {new}: exists and is not ours, skipped")
                continue
        else:
            verb = "create "
        print(f"  {verb}        {new}  <-  {d.relative_to(src)}")
        if a.apply:
            if verb == "refresh":
                shutil.rmtree(dst)
            tgt.mkdir(parents=True, exist_ok=True)
            copy_tree(d, dst)
            rewrite_name(dst / "SKILL.md", new)
            (dst / MARKER).write_text("generated; do not edit. source: " + str(d) + "\n")

    # duplicates: same skill still present unprefixed in target
    dups = []
    for n, _ in skills:
        p = tgt / n
        if p.exists() or p.is_symlink():
            kind = f"-> {p.resolve()}" if p.is_symlink() else "real dir"
            dups.append((n, kind))
    if dups:
        print("\nUnprefixed copies still in target (not touched, remove by hand if unwanted):")
        for n, kind in dups:
            print(f"  {n}  ({kind})")

    if not a.apply:
        print("\n(dry-run: nothing written. add --apply)")


if __name__ == "__main__":
    main()
