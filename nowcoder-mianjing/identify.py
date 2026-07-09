#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
面经识别：标签含"面经" 或 标题命中面经模式 -> 面经。
用法: python identify.py --workdir <工作目录>
"""
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

TITLE_PAT = re.compile(r"面经|面筋|一面|二面|三面|四面|HR面|hr面|凉经|热经")
CT_NAME = {74: "动态/moment", 250: "讨论帖"}


def get_tags(x):
    return x.get("__tags") or []

def get_title(x):
    return (x.get("momentData") or {}).get("title") or (x.get("contentData") or {}).get("title") or ""

def get_url(x):
    ct = x.get("contentType"); cid = x.get("contentId")
    if ct == 250 and cid:
        return f"https://www.nowcoder.com/discuss/{cid}?sourceSSR=users"
    if ct == 74:
        uuid = (x.get("momentData") or {}).get("uuid")
        if uuid:
            return f"https://www.nowcoder.com/feed/main/detail/{uuid}?sourceSSR=users"
    return ""

def get_time(x):
    md = x.get("momentData") or {}; cd = x.get("contentData") or {}
    return md.get("createdAt") or cd.get("createTime") or md.get("showTime") or ""

def classify(x):
    tags = get_tags(x)
    if tags and "面经" in tags:
        return True, "tag"
    if TITLE_PAT.search(get_title(x)):
        return True, "title"
    return False, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", default=".")
    args = ap.parse_args()
    workdir = Path(args.workdir).resolve()
    data = workdir / "data" / "collects_raw.json"
    out_dir = workdir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    records = json.loads(data.read_text(encoding="utf-8"))
    rows, tag_counter, reason_counter = [], Counter(), Counter()
    for rec in records:
        is_mj, reason = classify(rec)
        tags = get_tags(rec)
        board = "/".join(tags) if tags else "(未打标签)"
        if not tags:
            tag_counter["(未打标签)"] += 1
        for t in tags:
            tag_counter[t] += 1
        reason_counter[reason or "no"] += 1
        rows.append({
            "title": get_title(rec), "url": get_url(rec), "board": board,
            "item_type": CT_NAME.get(rec.get("contentType"), str(rec.get("contentType"))),
            "time": get_time(rec), "is_mianjing": is_mj, "reason": reason,
        })

    csv_path = out_dir / "mianjing_list.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["title", "url", "board", "item_type", "time", "is_mianjing", "reason"])
        w.writeheader(); w.writerows(rows)
    (out_dir / "mianjing_list.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

    mj = sum(1 for r in rows if r["is_mianjing"])
    print(f"-> 已写出 {csv_path} 与 mianjing_list.json")
    print(f"   总数 {len(rows)} | 面经 {mj}（标签 {reason_counter.get('tag',0)} + 标题 {reason_counter.get('title',0)}）")
    print("   标签分布：")
    for t, c in tag_counter.most_common():
        print(f"     {c:4d}  {t}")


if __name__ == "__main__":
    main()
