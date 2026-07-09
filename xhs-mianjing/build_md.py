"""步骤4：把详情整理成 markdown 文件。

每个专辑一个目录，每条面经一个 md（正文或 OCR 文本）+ 一个索引。
图片面经用 ocr 字段作为正文，文字面经用 content 字段。

用法：
  python build_md.py --workdir <DIR> [--outdir <DIR>]

输出：{outdir}/{专辑名}/NN_{标题}.md + 00_索引.md
"""
import argparse
import json
import os

from xhs_common import add_common_args, safe_name


def build_album(details, album_name, outdir):
    album_dir = os.path.join(outdir, album_name)
    os.makedirs(album_dir, exist_ok=True)
    idx = [f"# {album_name} 面经索引\n", f"共 {len(details)} 条\n", ""]
    for i, n in enumerate(details):
        title = n.get("title") or "无标题"
        fn = f"{i+1:02d}_{safe_name(title)}.md"
        L = [f"# {title}\n"]
        L.append(f"- 来源：https://www.xiaohongshu.com/explore/{n['note_id']}"
                 f"?xsec_token={n.get('xsec_token','')}&xsec_source=pc_board")
        if n.get("user"):
            L.append(f"- 作者：{n['user']}")
        body = (n.get("content") or "").strip()
        ocr = (n.get("ocr") or "").strip()
        if ocr:
            L.append(f"- 配图 {len(n.get('imgs',[]))} 张（正文由图片 OCR 识别）\n")
            L.append("```")
            L.append(ocr)
            L.append("```\n")
            if body and len(body) > 30:
                L.append(f"**作者附言**：{body}\n")
        else:
            L.append(f"- 配图 {len(n.get('imgs',[]))} 张\n")
            L.append("```")
            L.append(body)
            L.append("```\n")
        open(os.path.join(album_dir, fn), "w", encoding="utf-8").write("\n".join(L))
        idx.append(f"{i+1:02d}. {title}  →  {album_name}/{fn}")
    open(os.path.join(album_dir, "00_索引.md"), "w", encoding="utf-8").write("\n".join(idx))
    print(f"[{album_name}] {len(details)} 条 -> {album_dir}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--outdir", help="输出根目录，默认 {workdir}/output")
    add_common_args(p)
    args = p.parse_args()

    outdir = args.outdir or os.path.join(args.workdir, "output")
    details_dir = os.path.join(args.workdir, "data", "details")
    albums_dir = os.path.join(args.workdir, "data", "albums")
    os.makedirs(outdir, exist_ok=True)

    for f in sorted(os.listdir(details_dir)):
        if not f.endswith(".json"):
            continue
        bid = f[:-5]
        details = json.load(open(os.path.join(details_dir, f), encoding="utf-8"))
        album_name = bid
        album_idx = os.path.join(albums_dir, f"{bid}.json")
        if os.path.exists(album_idx):
            album_name = json.load(open(album_idx, encoding="utf-8")).get("board_name", bid)
        build_album(details, safe_name(album_name) or bid, outdir)


if __name__ == "__main__":
    main()
