# nowcoder-mianjing

从牛客网个人收藏夹识别「面经」并抽取完整正文到本地。

## 安装

```bash
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
PLAYWRIGHT_DOWNLOAD_HOST=https://cdn.npmmirror.com/binaries/playwright playwright install chromium
```

## 用法

`<UID>` = 牛客 userId，见收藏页 URL `https://www.nowcoder.com/users/{UID}/collects`。

```bash
# 1. 取收藏 + 每条标签（首次需在弹出的浏览器里登录牛客）
python fetch_collects.py --uid <UID> --workdir ./out

# 2. 抓全文（列表 content 是截断的，必须做；支持断点续跑）
python fetch_full.py --workdir ./out

# 3. 识别面经 -> out/output/mianjing_list.csv/.json
python identify.py --workdir ./out

# 4. 抽正文到 md -> out/output/正文/*.md + index.md
python extract.py --workdir ./out          # 只抽面经
python extract.py --workdir ./out --all    # 抽全部
```

## 输出

```
{workdir}/
  .nc_profile/            # Playwright 登录态（勿提交）
  data/collects_raw.json  # 全量收藏 + 标签 + 全文
  output/
    mianjing_list.csv/.json
    正文/{NNN}_{标题}.md
    正文/index.md
```

## 判定规则

- 标签含「面经」 → 面经（reason=tag）
- 或标题命中 面经/一面/二面/三面/HR面/凉经/面筋 等 → 面经（reason=title）
- 其余非面经

详见 `SKILL.md`。
