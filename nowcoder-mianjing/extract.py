#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
正文抽取：从 collects_raw.json 抽面经正文到本地 md。
用法: python extract.py --workdir <工作目录> [--all]
"""
import argparse
import html
import json
import re
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
TITLE_PAT = re.compile(r"面经|面筋|一面|二面|三面|四面|HR面|hr面|凉经|热经")
ILLEGAL = re.compile(r'[\\/:*?"<>|\n\r\t]')


def tags(x): return x.get("__tags") or []
def title(x): return (x.get("momentData") or {}).get("title") or (x.get("contentData") or {}).get("title") or ""
def content(x):
    if x.get("__full_content"):
        return x["__full_content"]
    return (x.get("momentData") or {}).get("content") or (x.get("contentData") or {}).get("content") or ""
def url(x):
    ct = x.get("contentType"); cid = x.get("contentId")
    if ct == 250 and cid: return f"https://www.nowcoder.com/discuss/{cid}?sourceSSR=users"
    if ct == 74:
        u = (x.get("momentData") or {}).get("uuid")
        if u: return f"https://www.nowcoder.com/feed/main/detail/{u}?sourceSSR=users"
    return ""
def time_of(x):
    md = x.get("momentData") or {}; cd = x.get("contentData") or {}
    return md.get("createdAt") or cd.get("createTime") or md.get("showTime") or ""
def images(x):
    md = x.get("momentData") or {}; cd = x.get("contentData") or {}; out = []
    for im in (md.get("imgMoment") or []):
        if im.get("src"): out.append(im["src"])
    for im in (cd.get("contentImageUrls") or []):
        s = im.get("src") if isinstance(im, dict) else im
        if s: out.append(s)
    return out

def is_mianjing(x):
    if tags(x) and "面经" in tags(x): return True, "tag"
    if TITLE_PAT.search(title(x)): return True, "title"
    return False, ""

def clean(s):
    if not s: return ""
    s = re.sub(r'<img[^>]*data-card-emoji="([^"]*)"[^>]*>', r'\1', s)
    s = re.sub(r'<img[^>]*>', '', s)
    s = re.sub(r'<[^>]+>', '', s)
    s = html.unescape(s)
    lines = [ln.strip() for ln in s.split("\n")]
    out, blank = [], 0
    for ln in lines:
        if ln: out.append(ln); blank = 0
        else:
            blank += 1
            if blank <= 1: out.append("")
    return "\n".join(out).strip()

def safe_name(t, i):
    t = ILLEGAL.sub("_", t).strip().strip(".")
    t = re.sub(r"\s+", "_", t)[:50]
    return f"{i:03d}_{t or 'untitled'}.md"

def fmt_time(ms):
    if isinstance(ms, int):
        import datetime
        try: return datetime.datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d %H:%M")
        except Exception: return str(ms)
    return str(ms or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", default=".")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    workdir = Path(args.workdir).resolve()
    data = workdir / "data" / "collects_raw.json"
    out = workdir / "output" / "正文"
    out.mkdir(parents=True, exist_ok=True)

    records = json.loads(data.read_text(encoding="utf-8"))
    picks = []
    for x in records:
        mj, reason = is_mianjing(x)
        if args.all or mj:
            picks.append((x, mj, reason))

    index = []
    for i, (x, mj, reason) in enumerate(picks, 1):
        t = title(x); c = clean(content(x)); u = url(x); tg = tags(x); imgs = images(x)
        fname = safe_name(t, i)
        h = [f"# {t}", "", f"- URL: {u}", f"- 标签: {'/'.join(tg) if tg else '(未打标签)'}",
             f"- 类型: {'面经' if mj else '非面经'}（{reason or 'n/a'}）",
             f"- contentType: {x.get('contentType')}  时间: {fmt_time(time_of(x))}"]
        if imgs:
            h.append("- 配图:")
            for im in imgs: h.append(f"  - {im}")
        h += ["", "---", ""]
        (out / fname).write_text("\n".join(h) + c + "\n", encoding="utf-8")
        index.append({"i": i, "title": t, "url": u, "tags": "/".join(tg) if tg else "",
                      "reason": reason or "", "is_mianjing": mj, "file": fname})

    lines = ["# 面经正文索引", "", f"共 {len(index)} 条", "",
             "| # | 标题 | 标签 | 来源 | 链接 |", "|---|---|---|---|---|"]
    for it in index:
        lines.append(f"| {it['i']} | {it['title'][:30]} | {it['tags']} | {it['reason']} | [原帖]({it['url']}) |")
    (out / "index.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"-> 抽取 {len(index)} 条到 {out}/（面经 {sum(1 for it in index if it['is_mianjing'])}）")


if __name__ == "__main__":
    main()
