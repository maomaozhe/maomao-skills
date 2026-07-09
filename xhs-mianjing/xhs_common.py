"""小红书面经提取 - 公共工具。"""
import argparse
import os
import re


def add_common_args(p):
    p.add_argument("--workdir", default=".", help="工作目录，默认当前目录")
    return p


def parse_cookie_string(s):
    """把 'k1=v1; k2=v2' 解析成 playwright cookie 列表。"""
    out = []
    if not s:
        return out
    for part in s.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        k, v = part.split("=", 1)
        out.append({
            "name": k.strip(), "value": v.strip(),
            "domain": ".xiaohongshu.com", "path": "/",
        })
    return out


def load_cookie(args):
    """从 --cookie 或 --cookie-file 读取 cookie 字符串。"""
    s = getattr(args, "cookie", None)
    if s:
        return s
    cf = getattr(args, "cookie_file", None)
    if cf and os.path.exists(cf):
        return open(cf, encoding="utf-8").read().strip()
    # 默认尝试 workdir/.xhs_cookie
    dflt = os.path.join(args.workdir, ".xhs_cookie")
    if os.path.exists(dflt):
        return open(dflt, encoding="utf-8").read().strip()
    raise SystemExit("未提供 cookie：请用 --cookie '...' 或 --cookie-file，或放 {workdir}/.xhs_cookie")


async def make_context(playwright, cookie_str, headless=True):
    """创建注入 cookie + stealth 的浏览器上下文。"""
    browser = await playwright.chromium.launch(
        headless=headless,
        args=["--disable-blink-features=AutomationControlled"],
    )
    ctx = await browser.new_context(
        user_agent=("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"),
        viewport={"width": 1400, "height": 900}, locale="zh-CN",
    )
    await ctx.add_init_script(
        "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"
        "window.chrome={runtime:{}};"
    )
    if cookie_str:
        await ctx.add_cookies(parse_cookie_string(cookie_str))
    return browser, ctx


def board_id_from(arg):
    """从 URL 或纯 ID 提取 board_id。"""
    m = re.search(r"/board/([0-9a-f]{24})", arg)
    if m:
        return m.group(1)
    if re.fullmatch(r"[0-9a-f]{24}", arg):
        return arg
    raise SystemExit(f"无法识别专辑 ID：{arg}")


def safe_name(t):
    t = re.sub(r'[\\/:*?"<>|\[\]（）()【】\s]+', "_", t or "")
    return re.sub(r"_+", "_", t).strip("_")[:50]
