"""步骤3：对图片面经做 OCR。

正文过短（< threshold，默认 200 字）且有配图的笔记，逐图下载 + sips 转 png + tesseract 中文 OCR，
把识别文本写回 detail 的 ocr 字段。支持断点续跑（已有 ocr 的跳过）。

用法：
  python ocr_notes.py --workdir <DIR> [--threshold 200]

依赖：curl、sips（macOS 自带）、tesseract（brew install tesseract tesseract-lang）。
坑：tesseract 不认 /tmp 符号链接路径，必须用 os.path.realpath 转成 /private/tmp/...。
"""
import argparse
import json
import os
import subprocess

from xhs_common import add_common_args, safe_name


def ocr_image(url, out_png):
    src = out_png + ".webp"
    subprocess.run(["curl", "-s", "-o", src, url], capture_output=True)
    if not os.path.exists(src) or os.path.getsize(src) < 500:
        return None
    subprocess.run(["sips", "-s", "format", "png", src, "--out", out_png], capture_output=True)
    if not os.path.exists(out_png) or os.path.getsize(out_png) < 500:
        return None
    rp = os.path.realpath(out_png)  # 关键：tesseract 不认 /tmp 符号链接，要真实路径
    o = subprocess.run(
        ["tesseract", rp, "stdout", "-l", "chi_sim+eng", "--psm", "6"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace",
    )
    return o.stdout.strip()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--threshold", type=int, default=200,
                   help="正文短于此字数且有图则 OCR，默认 200")
    add_common_args(p)
    args = p.parse_args()

    details_dir = os.path.join(args.workdir, "data", "details")
    ocrdir = os.path.join(args.workdir, "data", "ocr_imgs")
    os.makedirs(ocrdir, exist_ok=True)

    for f in sorted(os.listdir(details_dir)):
        if not f.endswith(".json"):
            continue
        path = os.path.join(details_dir, f)
        details = json.load(open(path, encoding="utf-8"))
        changed = False
        for i, n in enumerate(details):
            if n.get("ocr"):
                continue
            c = len(n.get("content", "") or "")
            imgs = n.get("imgs", []) or []
            if not (c < args.threshold and len(imgs) >= 1):
                continue
            print(f"OCR [{f}] #{i+1} {n.get('title','')[:28]} ({len(imgs)} imgs)")
            texts = []
            for j, u in enumerate(imgs):
                png = os.path.join(ocrdir, f"{f[:-5]}_{i+1:02d}_{j+1}.png")
                t = ocr_image(u, png)
                if t:
                    texts.append(t)
            n["ocr"] = "\n\n".join(texts)
            changed = True
            print(f"   -> ocr len {len(n['ocr'])}")
        if changed:
            json.dump(details, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
