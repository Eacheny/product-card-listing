# product-card-listing · 商品卡套图自动化 Skill

面向 TikTok Shop / 跨境电商的商品卡 listing 自动生成与反复自检工具。

- 一套图包含：**1 主图 + 8 副图 + 全部 SKU 购买选项图（带尺寸标注）+ 型号/尺寸总结图 + 9 详情图 + 详情文案（预留详情图槽位）**
- **国家/语言** 与 **视觉风格** 正交解耦，均不写死，按需切换
- 支持**链接已登录的 ChatGPT**（Chrome 调试端口）生图与评审，也可降级用 WorkBuddy 内置生图
- **反复自检**：可量化机检 + AI 套图主观评审，存在 P0/P1 就定向修订重检，直到清零

## 目录结构
```
product-card-listing/
├── SKILL.md                          Skill 入口：触发词、六步流程、迭代闭环、GPT 连接
├── scripts/
│   ├── spec_builder.py               从商品文件夹自动解析 spec.json（换产品只换文件夹）
│   ├── qc_engine.py                  可量化机检引擎
│   ├── run.py                        机检统一入口
│   └── gpt_bridge.py                 ChatGPT(CDP) 连接探测与命令模板
├── resources/
│   ├── config/
│   │   ├── country/th_TH.json        国家语言包（词库/字体/合规/Logo）
│   │   ├── style/vintage_black_gold.json  风格包（色板/背景/卡片/Logo规则/禁令）
│   │   └── output_spec.json          输出数量与比例（可配）
│   └── templates/
│       ├── 分镜表模板.md             角度/景别/部位规划
│       ├── 详情文案模板.md           预留 [[DETAIL_IMG_01]]..[[DETAIL_IMG_09]] 槽位
│       └── AI套图评审提示词.md        套图主观评审提示词
└── README.md
```

## 安装到 WorkBuddy
把整个 `product-card-listing/` 目录放到：
- 用户级：`~/.workbuddy/skills/product-card-listing/`
- 或项目级：`<项目>/.workbuddy/skills/product-card-listing/`

## 运行环境
- Python 3.13 + `pillow` + `numpy`（推荐隔离 venv）
- `agent-browser`（用于通过 CDP `connect 9222` 接管已登录的 Chrome）

## 链接已登录的 ChatGPT
`agent-browser` 默认独立浏览器不带登录态，需让 Chrome 带调试端口启动：
```bash
python scripts/gpt_bridge.py check       # 探测状态
python scripts/gpt_bridge.py launch-cmd  # 输出带调试端口重启 Chrome 的命令
agent-browser connect 9222              # 接管已登录的 ChatGPT
```
不重启 Chrome 时可改用 WorkBuddy 内置 `ImageGen` 生图，其余流程不变。

## 用法
一句话触发：`优化「商品文件夹」，<国家> + <风格>`

或分步：
```bash
python scripts/spec_builder.py --product "<商品文件夹>" --country th_TH --style vintage_black_gold
python scripts/run.py --product "<成品输出目录>" --country th_TH --style vintage_black_gold --logo "<Logo路径>"
```

## 换产品 / 换国家 / 换风格
- 换产品：只换文件夹，`spec_builder.py` 自动解析 `spec.json` 供核对
- 换国家：在 `resources/config/country/` 新增 `<国家>.json`
- 换风格：在 `resources/config/style/` 新增 `<风格>.json`
- 改比例：改 `resources/config/output_spec.json`

## 分层合成原则
产品主体从实拍/参考图锁定，背景由 AI 生成，文字/尺寸/Logo/卖点卡片由程序化排版叠加——杜绝小语种乱码与尺寸数字被改写，保证套图关联一致性。
