# -*- coding: utf-8 -*-
"""
商品卡套图 · 可量化机检引擎 (v2)
职责：对一套已生成的商品卡图片执行客观检查，输出结构化质检报告。
与 AI 主观评审互补——机检负责数量/比例/重复度/Logo/型号总结图对账等可量化项。
"""
import os, json, re, hashlib, math
import numpy as np
from PIL import Image

IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")


def dhash(path, hash_size=16):
    """差分哈希：用于检测套图之间的构图雷同度。"""
    im = Image.open(path).convert("L").resize((hash_size + 1, hash_size), Image.LANCZOS)
    a = np.asarray(im, dtype=np.int16)
    return (a[:, 1:] > a[:, :-1]).flatten()


def hamming(a, b):
    return int(np.count_nonzero(a != b))


def norm_ratio(w, h):
    g = math.gcd(w, h)
    return f"{w//g}:{h//g}"


def load_json(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def classify_images(folder):
    """扫描商品文件夹，按角色分类图片。返回 dict: role -> [path]。"""
    roles = {"main": [], "sub": [], "sku": [], "detail": [], "reference": [], "other": []}
    for root, _, files in os.walk(folder):
        for f in sorted(files):
            if not f.lower().endswith(IMG_EXT):
                continue
            p = os.path.join(root, f)
            low = f.lower()
            rel = os.path.relpath(p, folder).replace("\\", "/")
            if "sku" in rel.split("/")[0].lower() or re.search(r"_(80|100|120|60|90|140|160)(_|$)", low):
                roles["sku"].append(p)
            elif "detail" in rel.split("/")[0].lower() or "detail" in low or "详情" in rel:
                roles["detail"].append(p)
            elif "主图" in low:
                roles["main"].append(p)
            elif "副图" in low:
                roles["sub"].append(p)
            else:
                roles["reference"].append(p)
    return roles


def parse_sku_name(fname):
    """从 SKU 文件名解析尺寸与颜色，如 CASA_PRIME_TH_100_Brown.png -> (100, 'Brown')。"""
    stem = os.path.splitext(fname)[0]
    size = re.search(r"[_](\d{2,3})[_]", stem)
    size = int(size.group(1)) if size else None
    parts = stem.split("_")
    color = parts[-1] if len(parts) >= 2 else None
    return size, color


def detect_logo_in_corner(img_path, logo_path, corner="top_left", thresh=0.15):
    """
    启发式检测主图角落是否存在店铺 Logo 卡片。
    电商主图的 Logo 常以「浅色圆角卡片」形式置于左上角，与深色背景形成强对比；
    且 Logo 可能被重新排版（横版->竖版），故不做死板的模板匹配，
    而是比较目标角落与其他角落的浅色像素占比差异，最后交由 AI 视觉复核确认品牌正确性。
    """
    im = Image.open(img_path).convert("L")
    w, h = im.size
    cw, ch = int(w * 0.26), int(h * 0.26)
    arr = np.asarray(im, dtype=np.float32)

    def light_ratio(x0, y0, x1, y1):
        patch = arr[y0:y1, x0:x1]
        return float(np.mean(patch > 200))

    tl = light_ratio(0, 0, cw, ch)
    tr = light_ratio(w - cw, 0, w, ch)
    bl = light_ratio(0, h - ch, cw, h)
    br = light_ratio(w - cw, h - ch, w, h)
    other_bg = float(np.median([tr, bl, br]))
    contrast = tl - other_bg
    has_logo = (tl > thresh) and (contrast > 0.08)
    verdict = "左上角存在相对高亮的浅色区块（可能为 Logo 卡片）" if has_logo else "左上角无显著高亮区块（浅色背景下需 AI 复核）"
    detail = (f"左上浅色占比={tl:.3f}，其余角落中位={other_bg:.3f}，差值={contrast:.3f}；"
              f"{verdict}。主图是否带正确店铺 Logo 请由 AI 视觉复核确认")
    return {"corner_light_ratio": round(tl, 3), "contrast": round(contrast, 3), "detail": detail}


def run_qc(folder, country="TH", style="vintage_black_gold", logo_path=None,
           expect_sub=8, expect_detail=9, expect_main=1, duplicate_thresh=0.90):
    """执行机检，返回结果 dict。"""
    roles = classify_images(folder)
    issues = []  # (level, group, item, desc)

    # A 组：数量完整性
    if len(roles["main"]) < expect_main:
        issues.append(("P0", "A", "主图数量", f"期望 {expect_main} 张，实际 {len(roles['main'])} 张"))
    if len(roles["sub"]) < expect_sub:
        issues.append(("P0", "A", "副图数量", f"期望 {expect_sub} 张，实际 {len(roles['sub'])} 张"))
    if len(roles["detail"]) < expect_detail:
        issues.append(("P0", "A", "详情图数量", f"期望 {expect_detail} 张，实际 {len(roles['detail'])} 张"))
    if len(roles["sku"]) == 0:
        issues.append(("P0", "A", "SKU 图数量", "未检测到 SKU 购买选项图"))

    # D 组：比例与尺寸
    ratio_map = {"main": "1:1", "sku": "1:1", "sub": "3:4", "detail": "3:4"}
    ratios = {}
    for role, paths in roles.items():
        ratios[role] = []
        for p in paths:
            w, h = Image.open(p).size
            r = norm_ratio(w, h)
            ratios[role].append((os.path.basename(p), w, h, r))
            if role in ratio_map and r != ratio_map[role]:
                issues.append(("P1", "D", f"{role} 比例", f"{os.path.basename(p)} 为 {r}，期望 {ratio_map[role]}"))

    # B 组：重复度检测（副图之间 / 详情图之间）
    dup_pairs = []
    for group in ("sub", "detail"):
        paths = roles[group]
        hashes = {p: dhash(p) for p in paths}
        for i in range(len(paths)):
            for j in range(i + 1, len(paths)):
                sim = 1 - hamming(hashes[paths[i]], hashes[paths[j]]) / (16 * 16)
                if sim >= duplicate_thresh:
                    dup_pairs.append((group, os.path.basename(paths[i]), os.path.basename(paths[j]), sim))
                    issues.append(("P1", "B", f"{group} 重复度", f"{os.path.basename(paths[i])} 与 {os.path.basename(paths[j])} 构图相似度 {sim:.2f}"))

    # C 组：SKU 矩阵对账 + 型号总结图
    sku_info = [parse_sku_name(os.path.basename(p)) for p in roles["sku"]]
    sizes = sorted({s for s, _ in sku_info if s})
    colors = sorted({c for _, c in sku_info if c})
    if sizes and colors and len(roles["sku"]) < len(sizes) * len(colors):
        issues.append(("P0", "C", "SKU 矩阵完整", f"检测到 {len(sizes)} 尺寸 × {len(colors)} 颜色 = {len(sizes)*len(colors)} 款，但 SKU 图仅 {len(roles['sku'])} 张"))
    # 型号总结图：检查主图/副图中是否出现“N แบบ / N สี / N ขนาด”等总结信号（文件名无法判断时标注需 AI 复核）
    summary_status = "需 AI 视觉复核（总结图通常在主图或独立图中，机检无法仅凭文件名确认其尺寸对应关系）"
    if not sizes:
        issues.append(("P1", "C", "型号总结图对账", "未能从 SKU 文件名解析尺寸，总结图逐条对账需人工/AI 复核"))

    # C 组：主图 Logo —— 机检仅提供客观指标，最终「是否带正确店铺 Logo」由 AI 视觉复核判定（见报告复核项）
    logo_result = None
    if roles["main"]:
        logo_result = detect_logo_in_corner(roles["main"][0], logo_path)

    return {
        "country": country, "style": style,
        "counts": {k: len(v) for k, v in roles.items()},
        "ratios": ratios,
        "sku_matrix": {"sizes": sizes, "colors": colors, "sku_count": len(roles["sku"])},
        "duplicate_pairs": dup_pairs,
        "summary_image": summary_status,
        "logo_check": logo_result,
        "issues": issues,
        "p0": sum(1 for x in issues if x[0] == "P0"),
        "p1": sum(1 for x in issues if x[0] == "P1"),
    }


def render_report(res, out_path):
    lines = ["# 商品卡套图 · 机检报告", "", f"- 国家/语言：{res['country']}  风格包：{res['style']}",
             f"- 数量：{res['counts']}", f"- SKU 矩阵：尺寸 {res['sku_matrix']['sizes']} × 颜色 {res['sku_matrix']['colors']} = {res['sku_matrix']['sku_count']} 张",
             f"- 结论：P0 {res['p0']} 项，P1 {res['p1']} 项", ""]
    lines += ["## 问题清单", ""]
    if not res["issues"]:
        lines.append("机检项全部通过。")
    else:
        lines.append("| 级别 | 组 | 检查项 | 描述 |")
        lines.append("|---|---|---|---|")
        for lvl, grp, item, desc in res["issues"]:
            lines.append(f"| {lvl} | {grp} | {item} | {desc} |")
    lines += ["", "## 需 AI 主观复核项（机检无法覆盖）", "",
              "- B 组：每张图角度/部位/景别是否雷同（全全景或全特写）、对比图是否对齐",
              "- C 组：主图是否带正确店铺 Logo（位置/大小/不压主体）；型号总结图是否逐条正确对应每个尺寸、是否整洁可观",
              "- D 组：产品结构是否忠实原图、文字拼写与尺寸数值是否正确",
              "- A 组：套图之间是否有卖点矛盾、风格是否统一"]
    lines += ["", f"- 型号总结图：{res['summary_image']}"]
    if res["logo_check"]:
        lines.append(f"- 主图 Logo：{res['logo_check']['detail']}")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
