"""步骤1：读取专辑笔记列表。

从 SSR __INITIAL_STATE__.board.boardFeedsMap[bid].notes 直接拿笔记列表（零 API、不碰风控）。
若 hasMore=True，滚动页面触发 board/note 接口翻页补全。

用法：
  python fetch_album.py --cookie '...' --board <URL或ID> [--board ...] --workdir <DIR>

输出：{workdir}/data/albums/{board_id}.json  含 {board_id, board_name, notes:[...]}
"""
import argparse
import asyncio
import json
import os

from playwright.async_api import async_playwright

from xhs_common import add_common_args, load_cookie, make_context, board_id_from, safe_name

JS_NAME = r"""()=>{try{const s=window.__INITIAL_STATE__;const u=v=>(v&&typeof v==='object'&&('__v_isRef' in v))?(v._rawValue??v.value):v;const bd=u(s.board.boardDetails);return bd?bd.name:null}catch(e){return null}}"""

JS_NOTES = r"""(bid) => {
  const s=window.__INITIAL_STATE__;
  const unwrap=v=>(v&&typeof v==='object'&&('__v_isRef' in v))?(v._rawValue??v.value):v;
  const fm=unwrap(s.board.boardFeedsMap)||{};
  const e=fm[bid]?unwrap(fm[bid]):null;
  if(!e) return {notes:[],hasMore:null};
  return {
    notes:(e.notes||[]).map(n=>({note_id:n.noteId, title:n.displayTitle, type:n.type,
             xsec_token:n.xsecToken, user:(n.user||{}).nickName})),
    hasMore:e.hasMore
  };
}"""


async def fetch_board(ctx, bid):
    page = await ctx.new_page()
    api_notes = {}

    async def on_resp(resp):
        if "/api/sns/web/v1/board/note" in resp.url and f"board_id={bid}" in resp.url:
            try:
                j = await resp.json()
                d = j.get("data", j)
                for n in d.get("notes", []) or []:
                    # API 返回 snake_case，统一成 camelCase 风格字段
                    api_notes[n.get("note_id")] = {
                        "note_id": n.get("note_id"),
                        "title": n.get("display_title"),
                        "type": n.get("type"),
                        "xsec_token": n.get("xsec_token"),
                        "user": (n.get("user") or {}).get("nickname"),
                    }
            except Exception:
                pass

    page.on("response", on_resp)
    await page.goto(f"https://www.xiaohongshu.com/board/{bid}",
                    wait_until="domcontentloaded", timeout=60000)
    await page.wait_for_timeout(5000)
    name = await page.evaluate(JS_NAME)

    # SSR 笔记（优先，零 API）
    st = await page.evaluate(JS_NOTES, bid)
    notes = {n["note_id"]: n for n in st["notes"]}
    has_more = st["hasMore"]

    # hasMore=True 时滚动触发 board/note 翻页补全
    if has_more:
        for _ in range(40):
            await page.evaluate("window.scrollBy(0,3000)")
            await page.wait_for_timeout(1500)
            st2 = await page.evaluate(JS_NOTES, bid)
            for n in st2["notes"]:
                notes[n["note_id"]] = n
            if not st2["hasMore"]:
                break

    notes.update(api_notes)  # API 补充的也并进来（去重）
    await page.close()
    return name, list(notes.values())


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cookie", help="cookie 字符串（或用 --cookie-file）")
    p.add_argument("--cookie-file", help="存放 cookie 的文件路径")
    p.add_argument("--board", action="append", required=True,
                   help="专辑 URL 或 ID，可重复")
    add_common_args(p)
    args = p.parse_args()

    cookie = load_cookie(args)
    os.makedirs(os.path.join(args.workdir, "data", "albums"), exist_ok=True)

    async with async_playwright() as pw:
        browser, ctx = await make_context(pw, cookie)
        index = []
        for arg in args.board:
            bid = board_id_from(arg)
            name, notes = await fetch_board(ctx, bid)
            name = name or bid
            rec = {"board_id": bid, "board_name": name, "notes": notes}
            out = os.path.join(args.workdir, "data", "albums", f"{bid}.json")
            json.dump(rec, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            print(f"[{name}] {bid}  笔记 {len(notes)} 条 -> {out}")
            index.append({"board_id": bid, "board_name": name, "count": len(notes)})
            await asyncio.sleep(3)
        json.dump(index, open(os.path.join(args.workdir, "data", "albums", "_index.json"), "w"),
                  ensure_ascii=False, indent=2)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
