"""步骤2：逐条抓笔记详情（标题/正文/图片URL）。

打开每篇笔记的 explore 页，从 DOM 提取正文与图片（先点「展开」）。
笔记详情页不受 board/note 接口风控影响，可稳定抓取。

用法：
  python fetch_detail.py --cookie '...' --workdir <DIR> [--delay 2]

输出：{workdir}/data/details/{board_id}.json  每条追加 content/imgs
支持断点续跑：已有 content 的笔记跳过。
"""
import argparse
import asyncio
import json
import os

from playwright.async_api import async_playwright

from xhs_common import add_common_args, load_cookie, make_context, safe_name

EXTRACT = r"""() => {
  const q=s=>document.querySelector(s); const t=e=>e?(e.innerText||e.textContent||'').trim():'';
  document.querySelectorAll('span,div,button').forEach(e=>{const x=(e.innerText||'').trim(); if(x==='展开'||x==='展开全文')e.click();});
  let title=t(q('#detail-title'))||t(q('.note-content .title'))||t(q('.title'));
  let content=t(q('#detail-desc'))||t(q('.note-content'))||t(q('.desc'))||t(q('.note-text'));
  let imgs=Array.from(document.querySelectorAll('.media-container img,.swiper-slide img,.note-slider img,.note-image img,.swiper img'))
    .map(i=>i.src).filter(s=>s&&!s.includes('avatar')&&!s.includes('emoji')&&!s.includes('logo'));
  return {title,content,imgs:[...new Set(imgs)]};
}"""


async def fetch_note(page, n, delay):
    url = (f"https://www.xiaohongshu.com/explore/{n['note_id']}"
           f"?xsec_token={n.get('xsec_token','')}&xsec_source=pc_board")
    for attempt in range(2):
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_timeout(2200)
            try:
                await page.click("text=展开", timeout=1200)
            except Exception:
                pass
            await page.wait_for_timeout(600)
            d = await page.evaluate(EXTRACT)
            if d.get("title") or d.get("content") or d.get("imgs"):
                return {**n, **d}
        except Exception:
            if attempt == 0:
                await asyncio.sleep(3)
            else:
                return {**n, "err": "fetch_failed"}
    return {**n, "err": "empty"}


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cookie", help="cookie 字符串")
    p.add_argument("--cookie-file", help="cookie 文件路径")
    p.add_argument("--delay", type=float, default=2.0, help="每条笔记间隔秒数")
    p.add_argument("--board", action="append", help="只处理指定 board_id，可重复；默认全部")
    add_common_args(p)
    args = p.parse_args()

    cookie = load_cookie(args)
    albums_dir = os.path.join(args.workdir, "data", "albums")
    details_dir = os.path.join(args.workdir, "data", "details")
    os.makedirs(details_dir, exist_ok=True)

    targets = []
    for f in sorted(os.listdir(albums_dir)):
        if not f.endswith(".json") or f.startswith("_"):
            continue
        rec = json.load(open(os.path.join(albums_dir, f), encoding="utf-8"))
        if args.board and rec["board_id"] not in args.board:
            continue
        targets.append(rec)

    async with async_playwright() as pw:
        browser, ctx = await make_context(pw, cookie)
        page = await ctx.new_page()
        for rec in targets:
            bid, name = rec["board_id"], rec["board_name"]
            out = os.path.join(details_dir, f"{bid}.json")
            details = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else []
            done = {d["note_id"] for d in details if d.get("content") or d.get("ocr")}
            rows = {d["note_id"]: d for d in details}
            print(f"[{name}] {len(rec['notes'])} 条，已完成 {len(done)}")
            for i, n in enumerate(rec["notes"]):
                if n["note_id"] in done:
                    continue
                r = await fetch_note(page, n, args.delay)
                c = r.get("content", "") or ""
                print(f"  [{i+1}/{len(rec['notes'])}] {(r.get('title') or '?')[:30]:32s} "
                      f"len={len(c):5d} imgs={len(r.get('imgs',[]))} {'ERR' if r.get('err') else ''}")
                rows[n["note_id"]] = r
                await asyncio.sleep(args.delay)
            ordered = [rows[n["note_id"]] for n in rec["notes"] if n["note_id"] in rows]
            json.dump(ordered, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            print(f"  -> {out}")
            await asyncio.sleep(2)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
