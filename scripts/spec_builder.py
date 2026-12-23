# -*- coding: utf-8 -*-
"""
从商品文件夹自动解析 spec.json —— 让"更换产品"只需换文件夹。
读取尺寸图/SKU 命名/参考图，产出结构化规格供后续生成与核对。
用法：
  python scripts/spec_builder.py --product "E:/aa优化链接/泰国5e/洞洞板书架置物架" --country th_TH --style vintage_black_gold
"""
import os, sys, json, argparse, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc_engine import classify_images, parse_sku_name, load_json, IMG_EXT
from PIL import Image

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONF = os.path.join(SKILL_ROOT, "resources", "config")


def collect_files(folder):
    out = []
    for root, _, files in os.walk(folder):
        for f in sorted(files):
            if f.lower().endswith(IMG_EXT):
                out.append(os.path.join(root, f))
    return out


def guess_logo(product, country_cfg):
    """从产品名或默认配置推断店铺 Logo。"""
    parent = os.path.dirname(os.path.abspath(product))
    cand = os.path.join(parent, country_cfg.get("brand_logo_default", "CASA-logo.png"))
    return cand if os.path.exists(cand) else None


def build(product, country, style):
    country_cfg = load_json(os.path.join(CONF, "country", country + ".json"))
    style_cfg = load_json(os.path.join(CONF, "style", style + ".json"))
    roles = classify_images(product)
    all_imgs = collect_files(product)

    # 从 SKU 文件名解析尺寸×颜色
    skus = []
    for p in roles["sku"]:
        size, color = parse_sku_name(os.path.basename(p))
        skus.append({"filename": os.path.basename(p), "size": size, "color": color,
                     "path": os.path.relpath(p, product).replace("\\", "/")})
    sizes = sorted({s["size"] for s in skus if s["size"]})
    colors = sorted({s["color"] for s in skus if s["color"]})

    # 尺寸图 / 参考图 / 型号表线索
    dim_clues = [os.path.basename(p) for p in all_imgs if re.search(r"尺寸|尺寸图|dimension|cm|ซม", os.path.basename(p), re.I)]
    model_clues = [os.path.basename(p) for p in all_imgs if re.search(r"型号|所有|颜色|变体|sku|model", os.path.basename(p), re.I)]

    spec = {
        "product": os.path.basename(product),
        "product_dir": os.path.abspath(product),
        "country": country_cfg["code"],
        "language_pack": country_cfg["locale"],
        "style_pack": style_cfg["code"],
        "brand_logo": guess_logo(product, country_cfg),
        "asset_counts": {k: len(v) for k, v in roles.items()},
        "sku_matrix": {"sizes": sizes, "colors": colors, "expected": len(sizes) * len(colors),
                       "actual": len(skus), "complete": len(sizes) * len(colors) == len(skus) and len(skus) > 0,
                       "skus": skus},
        "dimension_image_clues": dim_clues,
        "model_summary_clues": model_clues,
        "requires_summary_image": len(sizes) * len(colors) >= 2,
        "all_images": [os.path.relpath(p, product).replace("\\", "/") for p in all_imgs],
        "needs_human_confirm": [
            "尺寸图上的具体数值与单位（严禁换算/改写，需从尺寸图人工或 OCR 读取）",
            "各型号与颜色的对应关系是否正确",
            "店铺 Logo 是否为该商品对应店铺"
        ]
    }
    return spec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--product", required=True)
    ap.add_argument("--country", default="th_TH")
    ap.add_argument("--style", default="vintage_black_gold")
    ap.add_argument("--out", default=None, help="spec.json 输出路径，默认 <product>/spec.json")
    args = ap.parse_args()
    spec = build(args.product, args.country, args.style)
    out = args.out or os.path.join(args.product, "spec.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=2)
    print(json.dumps({"out": out, "asset_counts": spec["asset_counts"],
                      "sku_matrix": {k: spec["sku_matrix"][k] for k in ("sizes", "colors", "expected", "actual", "complete")},
                      "dimension_clues": spec["dimension_image_clues"],
                      "model_clues": spec["model_summary_clues"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
