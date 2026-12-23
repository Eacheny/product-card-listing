# -*- coding: utf-8 -*-
"""
商品卡套图流水线 · 机检统一入口
用法：
  python scripts/run.py --product "E:/aa优化链接/泰国5e/学习桌带脚踏" --country th_TH --style vintage_black_gold --logo "E:/aa优化链接/泰国5e/CASA-logo.png"
产出：<输出目录>/report.json 与 机检报告.md
"""
import os, sys, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc_engine import run_qc, render_report, load_json

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONF = os.path.join(SKILL_ROOT, "resources", "config")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--product", required=True, help="商品文件夹路径")
    ap.add_argument("--country", default="th_TH", help="国家语言包文件名(不含扩展名)")
    ap.add_argument("--style", default="vintage_black_gold", help="风格包文件名(不含扩展名)")
    ap.add_argument("--logo", default=None, help="店铺 Logo 图片路径")
    ap.add_argument("--out", default=None, help="输出目录，默认 <商品父目录>/输出")
    ap.add_argument("--name", default=None, help="输出子目录名")
    args = ap.parse_args()

    country_cfg = load_json(os.path.join(CONF, "country", args.country + ".json"))
    style_cfg = load_json(os.path.join(CONF, "style", args.style + ".json"))
    spec = load_json(os.path.join(CONF, "output_spec.json"))

    out_root = args.out or os.path.join(os.path.dirname(os.path.abspath(args.product)), "输出")
    out_dir = os.path.join(out_root, args.name or f"{os.path.basename(args.product)}_{country_cfg['code']}_{style_cfg['code']}")
    os.makedirs(out_dir, exist_ok=True)

    res = run_qc(args.product, country=country_cfg["code"], style=style_cfg["code"], logo_path=args.logo,
                 expect_sub=spec["sub"]["count"], expect_detail=spec["detail"]["count"],
                 expect_main=spec["main"]["count"])
    with open(os.path.join(out_dir, "report.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    render_report(res, os.path.join(out_dir, "机检报告.md"))
    print(json.dumps({"out": out_dir, "counts": res["counts"], "p0": res["p0"], "p1": res["p1"],
                      "sku_matrix": res["sku_matrix"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
