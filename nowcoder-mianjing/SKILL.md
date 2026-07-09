---
name: nowcoder-mianjing
description: 从牛客网个人收藏夹爬取并识别「面经」、抽取完整正文到本地。当用户要把牛客收藏的面经导出、识别哪些收藏是面经、或抓取面经全文时使用。需用户提供牛客 userId（收藏页 URL 里 /users/{uid}/collects 的数字）。
---

# 牛客收藏夹面经提取

把牛客网个人收藏夹里的面经识别出来并抽取完整正文到本地 md 文件。

## 何时使用

- 用户要把牛客收藏夹里的面经导出到本地
- 用户要识别牛客收藏里哪些是面经
- 用户要抓取牛客面经的完整正文（列表接口的 content 是截断的，必须抓详情页）

## 前置

- 需要 Python 3 + Playwright。首次安装：
  ```bash
  pip install -i https://pypi.tuna.tsinghua.edu.cn/simple playwright
  PLAYWRIGHT_DOWNLOAD_HOST=https://cdn.npmmirror.com/binaries/playwright playwright install chromium
  ```
- 需要用户的牛客 `userId`（收藏页 URL `https://www.nowcoder.com/users/{uid}/collects` 里的数字）。
- 首次运行会弹出浏览器，需用户手动登录牛客一次；登录态存到 `{workdir}/.nc_profile`，之后自动复用。

## 工作流（在用户指定的工作目录下依次执行）

所有脚本都接受 `--uid`（牛客 userId）和 `--workdir`（工作目录，默认当前目录）。

1. **取收藏 + 识别面经**（一步到位）：
   ```bash
   python fetch_collects.py --uid <UID> --workdir <DIR>
   ```
   - 用 Playwright 持久化登录态过阿里云 WAF，POST `long-content` 翻页拿全量收藏，GET `content/tags` 拿每条用户标签。
   - 输出 `{workdir}/data/collects_raw.json`（含 title/content/contentType/tags/url 等）。

2. **抓全文**（列表 content 是截断的，必须做）：
   ```bash
   python fetch_full.py --workdir <DIR>
   ```
   - 逐条开详情页（SSR），从 DOM 抽全文写回 `collects_raw.json` 的 `__full_content`。
   - 动态用 `div.feed-content-text`，讨论帖用 `div.nc-post-content, div.nc-slate-editor-content`（新老两种）。
   - 支持断点续跑（已有 `__full_content` 的跳过）。

3. **识别打标**：
   ```bash
   python identify.py --workdir <DIR>
   ```
   - 判定：标签含"面经" 或 标题命中面经模式（一面/二面/HR面/凉经/面筋等）→ 面经。
   - 输出 `{workdir}/output/mianjing_list.csv` 与 `.json`。

4. **抽取正文到 md**：
   ```bash
   python extract.py --workdir <DIR>            # 只抽面经
   python extract.py --workdir <DIR> --all      # 抽全部收藏
   ```
   - 优先用 `__full_content`，清 HTML、表情图转文字，输出 `{workdir}/output/正文/{NNN}_{标题}.md` + `index.md`。

## 关键技术点（踩过的坑，别再踩）

- 收藏页是套了**阿里云 WAF** 的 SPA，curl 只拿到 JS 挑战空壳；必须用 Playwright 真实浏览器过 WAF，再用 `ctx.request` 直连接口。
- `long-content` 是 **POST**，body `{"pageNo":N,"pageSize":20,"userId":UID,"tagNameList":[]}`；`pageSize` 上限 20（50 报"查询数量超限"）；`tagNameList:["面经"]` 按标签筛。
- `total` 字段**虚计**（含已删帖），实取比 total 少 8 左右属正常。
- `interviewExp` 字段（牛客自动面经标记）**不可靠**，明显面经也可能为 null；用用户标签 `content/tags` 判定。
- URL 格式：动态(ct=74) → `/feed/main/detail/{momentData.uuid}?sourceSSR=users`（用 contentId 无效）；讨论帖(ct=250) → `/discuss/{contentId}?sourceSSR=users`。`/feed/{id}` 改版后 404。
- 列表 `content` 截断（以 … 结尾），全文只在详情页 SSR 的 DOM 里，无 JSON 详情接口。
- 老讨论帖正文选择器是 `div.nc-post-content`，新的是 `div.nc-slate-editor-content`，两个都要匹配。

## 备注

- 用户标签：面经/秋招/暑期/简历/经验·感悟/实习建议。"暑期""秋招"下也大量是面经，用户可能只打了过程标签没打"面经"，所以标题兜底必要。
- 配图只记录 URL（在 md 头部），不下载图片本体。
- 登录态 `.nc_profile/` 和 `.venv/` 应加入 `.gitignore`，不要提交。
