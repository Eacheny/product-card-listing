---
name: product-card-listing
description: 为 TikTok Shop / 跨境电商商品卡自动生成整套 listing 图片与文案并反复自检——1 主图 + 8 副图 + 全部 SKU 购买选项图（带尺寸标注）+ 型号/尺寸总结图 + 9 详情图 + 详情文案（预留详情图槽位）。支持切换出售国家/语言与视觉风格包（均不写死），可链接已登录的 ChatGPT（谷歌浏览器）生图与评审，配合可量化机检反复迭代直到无 P0/P1。当用户说"优化商品卡/listing/套图""生成主图副图详情图/SKU图/型号总结图"或指定一个商品文件夹要求做套图时使用。
agent_created: true
---

# 商品卡套图流水线（链接 ChatGPT）

## 何时使用
用户指定一个商品文件夹（如 `E:/aa优化链接/泰国5e/学习桌带脚踏`），要求生成或优化商品卡套图：主图、副图、SKU 图、型号总结图、详情图、详情文案，并可指定出售国家/语言与视觉风格。

## 核心架构（三层分工，不要混淆）
- **外置程序（scripts/）**：确定性工作——素材分类、尺寸/SKU 解析、排版合成（文字/尺寸/Logo）、可量化机检、归档。零幻觉、可复现。
- **本 Skill（SKILL.md）**：编排调度——一句话触发、选配置、调生图、按质检结果驱动迭代。
- **提示词模板（resources/templates/）**：仅在需要模型主观判断的环节使用（套图视觉评审、详情文案、分镜规划）。
- **数据纽带 spec.json**：产品差异全由它承载，换产品只换文件夹，不靠用户口述产品细节。

## 环境
- Python venv：`C:/Users/admin/.workbuddy/binaries/python/envs/default/Scripts/python.exe`（已装 pillow、numpy）
- 浏览器自动化：`agent-browser 0.45.0`（已装），支持 `connect <port>` 通过 CDP 接管已登录的 Chrome
- 生图：优先链接用户已登录的 ChatGPT；也可用 WorkBuddy 内置 `ImageGen`（图生图锁主体）

## 一句话输入如何解析
用户说：`优化「洞洞板书架置物架」，泰国站 + 黑金复古工业`
→ 商品文件夹 = `E:/aa优化链接/泰国5e/洞洞板书架置物架`
→ 国家语言包 = `th_TH`（从 `resources/config/country/` 选，或按用户所说新建）
→ 风格包 = `vintage_black_gold`（从 `resources/config/style/` 选，或按用户所说新建）
→ 默认输出 = `<商品父目录>/输出/<商品>_<国家>_<风格>/`

国家语言与视觉风格**正交解耦**：换国家只加/换 `country/*.json`，换风格只加/换 `style/*.json`，脚本不动。原项目 `新建 文本文档.txt` 仅为风格包参考素材，禁止直接套用其中的固定泰国文案。

---

## 链接已登录的 ChatGPT（关键步骤）

用户已打开的 ChatGPT 在谷歌浏览器里，但 `agent-browser` 默认启动独立 Chromium、不继承登录态。要复用登录态，必须让 Chrome 带调试端口运行：

1. `python scripts/gpt_bridge.py check` —— 检查 `debug_port_open` 与 `agent_browser`。
2. 若 `debug_port_open=false`，执行 `python scripts/gpt_bridge.py launch-cmd` 输出重启命令，引导用户**完全关闭现有 Chrome 后**用原用户数据目录带 `--remote-debugging-port=9222` 重启（登录态保存在用户数据目录，不会丢失）。注意：这一步会短暂关闭当前 Chrome，需用户确认。
3. `agent-browser connect 9222` —— 接管已登录的浏览器；用 `agent-browser snapshot -i` 找到 ChatGPT 标签页与输入框 @ref。
4. 若用户不想重启 Chrome，降级方案：改用 WorkBuddy 内置 `ImageGen` 生图（图生图传参考图 + `input_fidelity` 锁主体），本 Skill 其余流程不变。

> 通过 CDP 与 ChatGPT 交互的通用命令模板见 `python scripts/gpt_bridge.py cmd upload / send / wait / download`；实际 @ref 每次以 `snapshot -i` 结果为准，不要硬编码选择器。

---

## 六步流程（严格按序执行）

### Step 1 · 解析规格
```bash
python scripts/spec_builder.py --product "<商品文件夹>" --country th_TH --style vintage_black_gold
```
产出 `<商品文件夹>/spec.json`：素材分类、SKU 矩阵（尺寸×颜色）、尺寸图/型号表线索、Logo 路径。
**向用户展示 spec.json 中的 SKU 矩阵与需人工确认项**（尺寸数值与单位必须从尺寸图读取，严禁换算/改写），确认后再生成。

### Step 2 · 规划分镜表
按 `resources/templates/分镜表模板.md` 为该商品填分镜表，锁定每张图的角度/景别/部位/决策点。目的：从源头防止「全组同角度/同部位/全全景或全特写」。
- 多样性：不同图之间角度/景别/部位要有变化；
- 一致性：前后对比、SKU 系列、型号总结图缩略图角度对齐、可比。

### Step 3 · 分层生成整套图（链接 ChatGPT 或 ImageGen）
遵循**分层合成**原则，不要让生图模型写字或重画产品：
- **产品主体**：从实拍/参考图抠出，或图生图高 `input_fidelity` 锁定，保证结构不增不减；
- **场景背景**：AI 生成，符合当前风格包；
- **文字/尺寸/Logo/卖点卡片**：程序化排版叠加，按当前国家语言包渲染，杜绝乱码与尺寸被改。

生成清单（数量以 `resources/config/output_spec.json` 为准）：
| 类别 | 数量 | 比例 | 硬性要求 |
|---|---|---|---|
| 主图 | 1 | 1:1 | **必须带店铺 Logo**，缩略图可辨识 |
| 副图 | 8 | 3:4（可配） | 按分镜表各担一个决策点 |
| 型号/尺寸总结图 | 1 | 1:1 | SKU≥2 必交，全型号缩略图 + 尺寸逐条对应、整洁可观 |
| SKU 购买选项图 | =SKU 数 | 1:1 | 同角度、居中、带尺寸标注与款式名 |
| 详情图 | 9 | 3:4 | 按转化叙事，全景/特写/信息图交替 |

> 生图会消耗额度（ImageGen 每张约 5–10 credits；整套约 19 张起），开跑前必须告知用户预计消耗。

### Step 4 · 机检（可量化）
```bash
python scripts/run.py --product "<输出目录>" --country th_TH --style vintage_black_gold --logo "<Logo路径>"
```
机检输出 `report.json` 与 `机检报告.md`：数量完整性、比例、构图重复度(dHash)、SKU 矩阵对账、Logo 角落客观指标。
注意：机检输入应为**已生成的成品输出目录**（结构与 product 一致：主图/副图/sku/详情）；若成品尚未分目录，先按 `output_spec.json` 的命名归档再跑。

### Step 5 · AI 套图主观评审
读取 `resources/templates/AI套图评审提示词.md`，代入当前产品/国家/风格/分镜表，把**整套图**（不只单张）交给 ChatGPT 或由本 Agent 视觉复核，逐组打分并输出结构化问题清单（级别/组/图号/描述/修订建议）。
重点检查你强调的关联项：
- 套图间重复、矛盾、SKU 对账、风格一致性；
- **每张图角度/部位是否雷同、是否全全景或全特写、对比图是否对齐**；
- **型号总结图是否存在、是否逐条正确对应每个尺寸、是否整洁可观**；
- **主图是否带正确店铺 Logo**（位置/大小/不压主体）。

### Step 6 · 迭代闭环（反复自检的核心）
合并机检 + AI 评审为《质检报告》。**只要存在任一 P0 或 P1，就按问题清单定向重做对应图，回到 Step 4 重新全检**，直到 P0=P1=0 才定稿。
- 默认上限 5 轮，每轮留存报告与版本，可回溯；
- 严禁只看单图就宣布通过；严禁在有 P0/P1 时给出"可交付"结论。

### 交付
最终把所有图 + 详情文案（基于 `resources/templates/详情文案模板.md`，预留 `[[DETAIL_IMG_01]]..[[DETAIL_IMG_09]]` 槽位）+ 质检报告统一输出到 `输出/<商品>_<国家>_<风格>/`，并用 `present_files` 呈现结果。

---

## 快速参考：换产品 / 换国家 / 换风格
- **换产品**：只需新文件夹路径，Step 1 自动解析 spec.json，用户核对尺寸即可。
- **换国家**：在 `resources/config/country/` 新增 `<国家>.json`（语言/词库/字体/合规/Logo），调用时 `--country <国家>`。
- **换风格**：在 `resources/config/style/` 新增 `<风格>.json`（色板/背景/卡片/Logo规则/禁令），调用时 `--style <风格>`。
- **改比例**：改 `resources/config/output_spec.json`（如副图要 1:1 就改 `sub.ratio`）。
