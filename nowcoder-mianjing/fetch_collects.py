#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
牛客收藏夹取数：POST long-content 拿全量收藏 + GET content/tags 拿每条标签。
用法: python fetch_collects.py --uid <牛客userId> --workdir <工作目录>
首次运行弹浏览器，手动登录一次牛客，登录态存 {workdir}/.nc_profile。
"""
import argparse
import json
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "https://gw-c.nowcoder.com/api/sparta/user/collect"
PAGE_SIZE = 20
FALLBACK_TAGS = ["面经", "秋招", "暑期", "简历", "经验/感悟", "实习建议"]


def is_logged_in(page):
    if "/login" in page.url:
        return False
    try:
        if page.query_selector('a:has-text("登录"), button:has-text("登录")'):
            return False
    except Exception:
        pass
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uid", required=True, help="牛客 userId（收藏页 URL 里的数字）")
    ap.add_argument("--workdir", default=".", help="工作目录")
    args = ap.parse_args()

    workdir = Path(args.workdir).resolve()
    profile = workdir / ".nc_profile"
    data_dir = workdir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    collects_url = f"https://www.nowcoder.com/users/{args.uid}/collects"
    uid = args.uid

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(profile), headless=False,
            viewport={"width": 1366, "height": 900},
            args=["--disable-blink-features=AutomationControlled"])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(collects_url, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)

        if not is_logged_in(page):
            print("请在弹出的浏览器窗口登录牛客，脚本自动检测（最多 6 分钟）…")
            deadline = time.time() + 360
            while time.time() < deadline:
                page.wait_for_timeout(3000)
                try:
                    page.goto(collects_url, wait_until="domcontentloaded")
                    page.wait_for_timeout(2000)
                except Exception:
                    pass
                if is_logged_in(page):
                    print("-> 已登录。")
                    break
            else:
                print("-> 登录超时，退出。")
                ctx.close()
                return

        api = ctx.request
        H = {"Referer": collects_url, "Content-Type": "application/json"}

        def post_long(tag_list, page_no):
            body = {"pageNo": page_no, "pageSize": PAGE_SIZE, "userId": int(uid), "tagNameList": tag_list}
            r = api.post(f"{BASE}/long-content", headers=H, data=json.dumps(body))
            return (r.json() or {}).get("data") or {}

        def fetch_all_pages(tag_list, label):
            out = []
            no = 1
            total = None
            while True:
                d = post_long(tag_list, no)
                if total is None:
                    total = d.get("total")
                recs = d.get("records") or []
                out.extend(recs)
                if not recs or len(out) >= (total or 0) or no > 50:
                    break
                no += 1
            print(f"  [{label}] total={total} 实取={len(out)}")
            return out

        print("-> 拉全量收藏…")
        records = {}
        for rec in fetch_all_pages([], "全量"):
            records[rec.get("contentId")] = rec

        print("-> 拉各标签筛选集补缺…")
        tag_names = []
        for ep in ("tag-content-list", "tag-list"):
            try:
                rr = api.get(f"{BASE}/{ep}?userId={uid}", headers={"Referer": collects_url})
                res = ((rr.json() or {}).get("data") or {}).get("result")
                if isinstance(res, list) and res:
                    tag_names = res
                    break
            except Exception:
                pass
        if not tag_names:
            tag_names = FALLBACK_TAGS[:]
            print("  ⚠ 标签接口未返回，用硬编码兜底")
        print(f"  标签: {tag_names}")
        for tag in tag_names:
            for rec in fetch_all_pages([tag], tag):
                cid = rec.get("contentId")
                if cid and cid not in records:
                    records[cid] = rec
        print(f"  合并后去重共 {len(records)} 条")

        recs = list(records.values())
        print(f"-> 取每条标签（共 {len(recs)} 条）…")
        for i, rec in enumerate(recs, 1):
            cd = rec.get("contentData") or {}
            eid = cd.get("entityId") or rec.get("contentId")
            etype = cd.get("entityType") or rec.get("contentType")
            try:
                rr = api.get(f"{BASE}/content/tags?entityId={eid}&entityType={etype}&userId={uid}",
                             headers={"Referer": collects_url})
                tags = (rr.json() or {}).get("data", {}).get("result")
            except Exception:
                tags = None
            rec["__tags"] = tags
            if i % 20 == 0:
                print(f"  已取 {i}/{len(recs)}")

        ctx.close()

    out = data_dir / "collects_raw.json"
    out.write_text(json.dumps(recs, ensure_ascii=False, indent=2), encoding="utf-8")
    mj = sum(1 for r in recs if r.get("__tags") and "面经" in r["__tags"])
    print(f"-> 已写出 {out}（{len(recs)} 条，面经标签 {mj} 条）")


if __name__ == "__main__":
    main()
