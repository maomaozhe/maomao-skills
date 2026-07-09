#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
抓全文：列表 content 是截断的，逐条开详情页（SSR）从 DOM 抽全文。
用法: python fetch_full.py --workdir <工作目录>
支持断点续跑（已有 __full_content 的跳过）。
"""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright


def detail_url(rec):
    ct = rec.get("contentType")
    cid = rec.get("contentId")
    if ct == 250 and cid:
        return (f"https://www.nowcoder.com/discuss/{cid}?sourceSSR=users",
                "div.nc-post-content, div.nc-slate-editor-content")
    if ct == 74:
        uuid = (rec.get("momentData") or {}).get("uuid")
        if uuid:
            return (f"https://www.nowcoder.com/feed/main/detail/{uuid}?sourceSSR=users",
                    "div.feed-content-text")
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", default=".")
    args = ap.parse_args()
    workdir = Path(args.workdir).resolve()
    data = workdir / "data" / "collects_raw.json"
    profile = workdir / ".nc_profile"

    records = json.loads(data.read_text(encoding="utf-8"))
    todo = sum(1 for r in records if not r.get("__full_content"))
    print(f"共 {len(records)} 条，待抓全文 {todo} 条")

    done = 0
    fail = []
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(profile), headless=False,
            viewport={"width": 1280, "height": 800},
            args=["--disable-blink-features=AutomationControlled"])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        for i, rec in enumerate(records, 1):
            if rec.get("__full_content"):
                continue
            url, sel = detail_url(rec)
            if not url:
                rec["__full_content"] = None
                continue
            title = ((rec.get("momentData") or {}).get("title")
                     or (rec.get("contentData") or {}).get("title") or "")
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=25000)
                try:
                    page.wait_for_selector(sel, timeout=12000)
                except Exception:
                    pass
                page.wait_for_timeout(800)
                q = page.query_selector(sel)
                txt = q.inner_text() if q else ""
                if (not txt or len(txt) <= 20):  # 重试一次
                    page.wait_for_timeout(3000)
                    try:
                        page.wait_for_selector(sel, timeout=10000)
                    except Exception:
                        pass
                    q = page.query_selector(sel)
                    txt = q.inner_text() if q else ""
                if txt and len(txt) > 20:
                    rec["__full_content"] = txt
                    done += 1
                    tag = f"+{len(txt)}"
                else:
                    rec["__full_content"] = None
                    fail.append(title)
                    tag = "FAIL"
                print(f"  [{i}/{len(records)}] {tag} {title[:30]}")
            except Exception as e:
                rec["__full_content"] = None
                fail.append(title)
                print(f"  [{i}/{len(records)}] ERR {title[:30]} {e.__class__.__name__}")
            if done % 20 == 0 and done:
                data.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

        ctx.close()

    data.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n完成。抓到全文 {done} 条，失败 {len(fail)} 条。")
    for t in fail:
        print("  -", t[:40])


if __name__ == "__main__":
    main()
