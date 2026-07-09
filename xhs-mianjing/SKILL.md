---
name: xhs-mianjing
description: 从小红书收藏合集（专辑）批量提取「面经」到本地 markdown。当用户要把小红书某个/多个专辑里的笔记导出成面经、抓取笔记正文、或对图片面经做 OCR 时使用。需用户提供小红书登录 cookie 和专辑 URL（/board/{id}）。
---

# 小红书专辑面经提取

把小红书收藏合集（专辑）里的笔记批量提取成本地 markdown 面经。文字面经直接抽正文，图片面经（截图类搬运帖）用 OCR 识别。

## 何时使用

- 用户要把小红书专辑里的面经导出到本地
- 用户给了小红书专辑链接（`https://www.xiaohongshu.com/board/{id}`）要提取
- 用户要对小红书图片面经做文字识别

## 前置

- Python 3 + Playwright + tesseract（OCR 用）。首次安装：
  ```bash
  pip install -i https://pypi.tuna.tsinghua.edu.cn/simple playwright
  PLAYWRIGHT_DOWNLOAD_HOST=https://cdn.npmmirror.com/binaries/playwright playwright install chromium
  brew install tesseract tesseract-lang   # macOS OCR + 中文包
  ```
- 需要用户的小红书登录 **cookie**（关键含 `web_session`、`a1`、`webId`）。获取方式：Chrome 登录 xiaohongshu.com → F12 → Network → 点任意 `edith.xiaohongshu.com` 请求 → Request Headers 里复制整行 `cookie:` 的值。
- 需要专辑 URL（用户主页「合集/专辑」点进去，地址栏 `/board/{id}`）。专辑列表接口无法自动发现，必须让用户给 URL。

cookie 可通过 `--cookie '...'`、`--cookie-file` 传入，或放到 `{workdir}/.xhs_cookie`。`.xhs_cookie` 已在 .gitignore，不会提交。

## 工作流（在用户指定的工作目录下依次执行）

1. **取专辑笔记列表**：
   ```bash
   python fetch_album.py --cookie '...' --board <URL或ID> [--board ...] --workdir <DIR>
   ```
   - 从 SSR `__INITIAL_STATE__.board.boardFeedsMap[bid].notes` 直接读笔记列表（零 API、不碰风控）。
   - `hasMore=True` 时滚动页面触发 `board/note` 接口翻页补全（页面自身调用正常）。
   - 输出 `{workdir}/data/albums/{board_id}.json`（含 board_name + notes[note_id/title/xsec_token/type/user]）。

2. **抓笔记详情**：
   ```bash
   python fetch_detail.py --cookie '...' --workdir <DIR> [--delay 2]
   ```
   - 逐条开 `/explore/{note_id}?xsec_token=..`，从 DOM 抽 `#detail-desc` 正文 + 图片（先点「展开」）。
   - 笔记详情页不受 board/note 接口风控影响，可稳定抓取。
   - 输出 `{workdir}/data/details/{board_id}.json`，支持断点续跑。

3. **图片面经 OCR**（可选，图文搬运帖才需要）：
   ```bash
   python ocr_notes.py --workdir <DIR> [--threshold 200]
   ```
   - 正文 < threshold 字且有图的笔记：curl 下载 webp → `sips` 转 png → `tesseract -l chi_sim+eng` OCR。
   - 文本写回 detail 的 `ocr` 字段，支持断点续跑。

4. **生成 md**：
   ```bash
   python build_md.py --workdir <DIR> [--outdir <DIR>]
   ```
   - 每专辑一个目录，每条面经一个 `NN_{标题}.md` + `00_索引.md`。
   - 有 `ocr` 用 OCR 文本作正文，否则用 `content`。

## 关键技术点（踩过的坑，别再踩）

- **风控**：连续探测未知接口（如 board/list 专辑列表）会触发 `code:300011 当前账号存在异常`，连带 `board/note` 接口被拦（手动签名 fetch 也被拦）。**但页面自身的 board/note 调用正常**，笔记详情页也不受影响。所以：笔记列表优先读 SSR state，翻页靠滚动页面，不要自己签名调接口。触发风控后需用户真正退出重登拿到**新的 web_session** 才能解除（重登 web_session 不变则标记未消）。
- **SSR state 字段是 camelCase**（noteId/displayTitle/xsecToken），而 board/note API 返回 snake_case（note_id/display_title/xsec_token），两者都已在 fetch_album 里统一成 note_id/title/xsec_token。
- **Vue ref 解包**：`__INITIAL_STATE__` 里的值是 Vue ref（有 `__v_isRef`），要用 `_rawValue`/`value` 解包；且整体有循环引用，不能 `JSON.stringify` 整个 state，只能定向读字段。
- **OCR 路径坑**：tesseract 不认 macOS `/tmp` 符号链接路径（报 `image file not found`），必须 `os.path.realpath()` 转成 `/private/tmp/...`。
- **专辑 total 虚计**：合集显示「笔记・N」含已删除/失效笔记，实际可访问数常少于 N，以抓到的为准。
- **hasMore 分页**：部分专辑 SSR 只装第一批（如 34 条）且 hasMore=True，需滚动触发 board/note 才能装全（如 45 条）。
- **图片 URL 时效**：XHS CDN 图片 URL 带时间签名（约几小时过期），OCR 要在抓详情后尽快做，别隔天。
- **反检测**：launch 加 `--disable-blink-features=AutomationControlled`，init script 把 `navigator.webdriver` 置 undefined、补 `window.chrome`。

## 备注

- 多专辑批量：`--board` 可重复传多个，各步骤自动遍历 `data/albums/` 下全部专辑（`fetch_detail`/`build_md` 不带 `--board` 即处理全部）。
- 输出目录结构：`{workdir}/data/albums/`（列表）、`data/details/`（详情）、`data/ocr_imgs/`（OCR 缓存图）、`output/{专辑名}/`（最终 md）。
- cookie 敏感：`.xhs_cookie`、`data/`、`output/` 已在 .gitignore，不要提交。
