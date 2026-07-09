# xhs-mianjing

从小红书收藏合集（专辑）批量提取面经到本地 markdown。文字面经直接抽正文，图片面经（截图类搬运帖）用 OCR 识别。

## 依赖

```bash
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple playwright
PLAYWRIGHT_DOWNLOAD_HOST=https://cdn.npmmirror.com/binaries/playwright playwright install chromium
brew install tesseract tesseract-lang   # macOS，OCR + 中文包
```

## 用法

需要：小红书登录 cookie（含 `web_session`）+ 专辑 URL（`/board/{id}`）。

cookie 获取：Chrome 登录 xiaohongshu.com → F12 → Network → 点 `edith.xiaohongshu.com` 请求 → Request Headers 复制 `cookie:` 整行。可存到工作目录的 `.xhs_cookie`。

```bash
WORKDIR=~/xhs_work
mkdir -p $WORKDIR
echo '你的cookie整行' > $WORKDIR/.xhs_cookie

# 1. 取专辑笔记列表（--board 可重复）
python fetch_album.py --board https://www.xiaohongshu.com/board/<ID> --workdir $WORKDIR

# 2. 抓每条笔记详情
python fetch_detail.py --workdir $WORKDIR

# 3. 图片面经 OCR（图文搬运帖才需要）
python ocr_notes.py --workdir $WORKDIR

# 4. 生成 md
python build_md.py --workdir $WORKDIR
```

输出：`$WORKDIR/output/<专辑名>/NN_<标题>.md` + `00_索引.md`。

## 文件

| 文件 | 作用 |
|---|---|
| `fetch_album.py` | 读专辑笔记列表（SSR state + 滚动翻页） |
| `fetch_detail.py` | 逐条抓笔记正文/图片（DOM 抽取） |
| `ocr_notes.py` | 图片面经 OCR（curl+sips+tesseract） |
| `build_md.py` | 整理成 markdown |
| `xhs_common.py` | 公共工具（cookie/浏览器/路径） |

## 注意

- 风控：别乱探测未知接口，会触发 `300011` 拦截 board/note。笔记列表走 SSR、翻页靠滚动页面即可。
- cookie 敏感，`.xhs_cookie`/`data/`/`output/` 已 gitignore。
- 专辑「笔记・N」含已删帖，实际可抓数常少于 N。
