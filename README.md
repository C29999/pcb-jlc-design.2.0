# PCB-JLC-Design

**PCB 设计与嘉立创全流程 · PCB Design with JLCEDA Pro**

从板卡需求、交互原理图到嘉立创EDA专业版原生工程的可复用 AI 辅助设计工作流。

A reusable AI-assisted workflow from board requirements and interactive schematics to native JLCEDA Pro projects.

作者 / Author：春之雪（C29999） · [MIT License](LICENSE)

#嘉立创EDA AI生态热身赛

点击下方语言标题，在本页展开完整说明；展开另一种语言时会自动收起当前版本。

Choose a language below to read the full guide on this page. Opening one language collapses the other.

<details name="readme-language">
<summary><strong>简体中文 · 点击展开 / 收起</strong></summary>

`pcb-jlc-design` 是一个面向开发板、控制板、接口板和传感器板的 Codex Skill。它将需求分析、MCU 与器件选型、引脚和电源预算、原理图、PCB、验证与交付组织为可复用流程，并提供 Python 工具、HTML/SVG 模板和完整工程示例。

当前开发仓库为 [C29999/pcb-jlc-design.2.0](https://github.com/C29999/pcb-jlc-design.2.0)，技能调用名称为 `pcb-jlc-design`。

## 能做什么

| 能力 | 主要交付 |
| --- | --- |
| 需求与硬件方案 | 外设清单、可编辑 SVG 系统框图、HTML 方案页、MCU 选型依据 |
| 引脚与电源规划 | GPIO/接口资源分配、电源树、负载预算和待确认事项 |
| 交互原理图 | 一张整板 SVG、左侧导航、功能分区、真实连线、跨模块同网高亮、端点查看与复制 |
| 嘉立创原生绘板 | 通过可用 CLI/MCP 操作原生工程，核对器件与封装映射、布局布线、保存及读回 |
| 一致性检查 | JSON 网表逐引脚比较、SVG 连线几何检查、HTML 交付检查 |
| 验证与交接 | 静态检查、对应版本的仿真、原生规则检查、运行记录和交付缺项 |
| 焊接与分组调试 | 双面器件定位、装配顺序、独立的焊接/测试记录及有证据的采购追溯 |

工作流可以从已有阶段继续：

需求与外设 → SVG 方案框图 → 引脚与电源预算 → 器件与封装 → 原理图 → 验证 → PCB → 制造输出 → 样板调试。

新板的 MCU、脚号、电压、器件、机械尺寸和制造规则均按本板重新确认。生成器负责包装已有图纸与连接数据，不会自行决定电路或自动生成可投板设计。

## 快速开始

### 1. 获取工程

克隆时使用与技能名称一致的目录名：

```sh
git clone https://github.com/C29999/pcb-jlc-design.2.0.git pcb-jlc-design
cd pcb-jlc-design
```

### 2. 查看完整示例（可选）

用本地浏览器打开 [无人船控制板 demo 首页](demos/boat-controller/index.html)，即可查看方案、原理图、选型和 PCB 页面。查看已生成页面不需要服务器、Node.js 或 Python；在 GitHub 文件页直接点击 HTML 会看到源码，需克隆或下载后在本地打开。

示例的版本、依赖、重建步骤和已知问题见 [demo README](demos/boat-controller/README.md)。

### 3. 运行三个离线案例（可选）

需要 **Python 3.10+**，只使用标准库，无需 EDA、模型 API 密钥或第三方 Python 包。在仓库根目录运行：

```sh
python -X utf8 scripts/run_contest_cases.py --case all --out ../pcb-contest-cases
```

输出目录必须尚不存在；再次运行时换一个新目录。其他系统可将 `python` 替换为本机的 Python 3 命令。

| 案例 | 检查内容 | 预期结果 |
| --- | --- | --- |
| 01：完整原理图 | 从合成 SVG/JSON 生成单张整板阅读器 | 生成带左侧导航的 HTML，图形检查通过 |
| 02：引脚网络变更 | 将测试输入的 `J1.1` 从 `3V3` 改为 `INPUT_CHANGED` | 准确识别一个引脚及两个受影响网络的变化 |
| 03：导线断开 | 将导线起点移离 `U1.3` 引脚端点 | 检出 `unwired_pin` 并拒绝生成错误交付页 |

三个案例的预期状态均为 `passed`。其中案例 03 的通过表示正确检测到了故障。运行结果位于 `../pcb-contest-cases/summary.json`；案例 01 的页面位于 `../pcb-contest-cases/01/site/schematic.html`。

这些案例使用合成电路，仅验证工具行为，不调用模型或 EDA，也不验证真实电路或浏览器交互。逐案例命令和判据见 [案例说明](competition/README.md)。

## 作为 Skill 使用

将完整仓库放入 Codex 的技能目录，保持以下结构；也可以在任务中直接指定本仓库 `SKILL.md` 的路径：

```text
skills/
└── pcb-jlc-design/
    ├── SKILL.md
    ├── agents/
    ├── assets/
    ├── references/
    ├── scripts/
    ├── tests/
    ├── competition/
    └── demos/
```

安装后的调用示例：

```text
使用 $pcb-jlc-design，从当前开发板工程所在阶段继续工作。
```

新板可以这样开始：

```text
使用 $pcb-jlc-design，为新的传感器板整理需求、方案和电源预算。
参考 demo 的 HTML/SVG 交付方式，按本板外设选择 MCU 并分配引脚。
缺少的参数列为待确认事项。
```

已有工程也可以指定“检查原理图与封装映射”“只完成布局”或“检查某次改动的网表差异”。建议为每块板复制一份 [项目工作记录](assets/project-record.md)，记录范围、输入版本、约束、决策、证据和未决项。

文档整理、HTML 生成和网表比较可以离线进行。编辑原生工程需要本机安装嘉立创EDA专业版，并具备可用的 CLI/MCP 连接；本仓库不分发 EDA 软件或连接桥。接入与保存读回流程见 [嘉立创操作](references/lceda-operations.md)。

### 两种 PCB 交付模式

选一段提示词，替换【用途与功能】、【电压与来源】和【尺寸、接口位置或参考图】即可。

**模式一：先审阅方案，确认后进入嘉立创**

```text
用 $pcb-jlc-design 设计【用途与功能】板，供电【电压与来源】，布局要求【尺寸、接口位置或参考图】。先离线交付 HTML 整板原理图和 PCB 布局参考图，标出板框、固定孔、接口及关键器件朝向，交给我审阅。等我明确确认后，再接入嘉立创 EDA，绘制原生原理图和 PCB，完成布局并设置逐网线宽规则。交付检查后的待布线工程，由我手动布线。
```

**模式二：一步到位**

```text
用 $pcb-jlc-design 设计【用途与功能】板，供电【电压与来源】，布局要求【尺寸、接口位置或参考图】。直接接入嘉立创 EDA，调用子智能体完成选型、原理图和 PCB 布局。普通信号首选 6 mil，按工况设置其他网络的线宽规则，交给我手动布线。保存并重开工程，核对网表与 DRC，交付可编辑的原生工程、HTML 原理图、BOM 和检查结果。
```

### 一句话制作一块板，会交付什么？

输入“制作一块51单片机流水灯”可启动新板流程，默认目标为**原理图完成、PCB布局完成、待布线**。未指定的MCU具体型号由Agent依据本板条件查证选型；影响供电、接口和下载的关键歧义需澄清，不能从“51”猜封装和脚序。阻容仍优先0603。

交付包含：可编辑的嘉立创原生完整工程（原理图+已布局PCB及库依赖）、HTML方案与单张交互原理图、独立SVG/连接数据、BOM、引脚到焊盘映射、原生网表、布局截图、检查报告、操作源码与中文打开说明。板框、规则、真实封装/网络和布局落实并独立重开核对后，才报告“待布线完成”；未布线网络保留为预期项。之后仍需布线/覆铜、最终DRC与制造审核，不能直接投板。

新增CLI模板支持空PCB首次导入、带旧值校验的坐标布局、PCB及焊盘/分页飞线/完整DRC读回，以及逐页保存原理图和PCB后导出整工程。具体交付树、参数与阶段判据见 [待布线交付](references/ready-for-routing.md)。模板是流程工具，布局方案和电气判断仍由Agent依据真实资料完成。

本轮仅完成技能维护和离线软件检查，未测试流水灯板；历史导出权限与独立重开问题仍待实际环境复测，尚不承诺“一句话稳定完成原生板卡交付”。

### 布局与布线方法

新板沿用用户的机械偏好：**板框尽可能小，四角各一个M3螺钉固定孔**。先预留四孔及螺钉头、垫圈、支柱和工具空间，再在电气、散热、可布性与装配约束内缩板；记录最终尺寸、面积及继续缩小的限制。成品孔径和公差按五金与加工条件确定，不把M3直接当成3.0mm孔。已有机壳/板框/孔位约定优先；具体流程与原生孔读回要求见 [机械布局规则](references/pcb.md#紧凑板框与四角m3固定孔)。此次更新规则与记录模板，尚未通过实际板卡验证。

[PCB实施流程](references/pcb.md) 已加入从实际板卡学习并提炼的方法：根据真实引脚与网络确定器件朝向和通道，按电源脚及回流安排去耦，核对网络类/差分对/时序组的成员与有效规则，再按授权范围分组扇出、分层布线、补长和读回。用 [布线计划模板](assets/routing-plan.md) 记录约束来源、计划、实际结果和长度/时延统计覆盖。

简单控制板只应用相关步骤；阻容仍优先0603，不继承参考板的层数、细线宽或小封装。默认“待布线”交付只进行布局与通道规划。此次增加的是技能指令和记录模板，未新增自动布线算法，也未进行新的原生板卡或实板验证。

结合用户提供的PCB经验文章，进一步补齐装配工艺、端接位置、热与敏感区域、测试可达性、串扰检查和覆铜后复验，并同步到布线计划模板。固定线宽/孔径/间距需按本板条件确认；资料读取状态、原厂核对依据与未采纳的经验值见 [来源与适用边界](references/layout-routing-sources.md)。

已按重点章节学习用户提供的10份PDF，并核对关键布局图，新增 [电源回路与采样布局](references/pcb-power-layout.md) 和 [高速通道布局](references/pcb-high-speed.md)：区分开关换流回路与SW节点、检查反馈/Kelvin取样和热路径，按通道分段核对损耗、局部失配、过孔残桩与焊盘不连续。布线计划增加相应可选记录，普通流水灯板不套用PCIe规则；0603英制仍为阻容偏好，高速例外需有具体依据。

[资料学习记录](references/layout-routing-library.md) 列出阅读页码、版本、SHA-256和未采用的经验值，注明中英译文差异、样章范围及论文混页。1份CAJ尚未取得正文，未算作已学习；原PDF/CAJ不上传仓库。这部分资料学习只更新指令与记录模板，当时检查了格式、引用和同步一致性，未运行demo、原生EDA、仿真或实板测试。

### FOC实际反馈带来的布局与选型改进

依据用户提供的FOC记录和已有R05/R06/R08报告，新增 [案例复盘](references/cases/2026-12-10-foc-layout-selection.md)，将实际问题落实为以下改动：

- **选型**：完整MPN、厂家封装、EDA绑定分开确认；[BOM模板](assets/bom.csv) 分列身份/映射/电气/机械状态与应转、已入PCB情况，[映射表](assets/pin-pad-map.csv) 支持合并焊盘和独立焊线焊盘。阻容仍优先0603，不预置案例中的功率器件或工况。
- **布局**：按用户当前板框和真实引脚分组，先验证一个重复通道；分别比较关键端点、单条长飞线、交叉/拥挤与阻容排列，记录改善和退步。核心板下方/底层空间需有高度与通孔依据，直接焊线接口需核对网络及焊接空间。
- **代码**：`place-pcb.js` 增加必填 `baseline.document/source`，板框或固定邻件等源码变化会阻止旧计划；批内部分失败保留记录，不自动重放。旧参数文件需按 [新参数说明](references/ready-for-routing.md#模板参数) 更新；源码检查不是并发事务锁。

本次26项PCB模板离线检查通过（含6项新增回归），并检查格式、引用及CSV结构；本机安装副本同步后逐文件核对哈希。没有修改FOC工程或运行demo、原生EDA、仿真、实板测试；旧报告不计为本次原生或比赛验收，更新后的实际布局效果待用户复测。

### 由用户测试，按反馈改进 Skill

可以直接指定“只修改 Skill，我来测试并反馈”。Agent 根据问题修改技能、模板或脚本，完成约定范围内的离线检查并交付更新版本；原生 EDA、浏览器或实板测试按分工由用户执行，结果标为待用户复测。反馈时说明做了什么、预期结果和实际现象即可，已有报错、截图或日志可一起提供，无需先填完整材料。

处理规则见 [反馈修复](references/feedback.md)。流水灯等小板可作为用户自己的测试项目，器件和电气参数按该板确定；无需先运行完整 demo 或比赛案例。软件回归、用户报告和原生/实板验收分别记录。

### 双面焊接助手与逐组测试

[焊接助手指南](references/soldering-assistant.md) 介绍怎样在现有工程网站加入正反面定位、器件高亮、引脚与极性、同网追踪、焊接顺序和进度恢复。每件焊后做无电检查。整组焊齐后核对测试前提，按测点和判据记录结果，装配进度与实测分开保存。

查找料袋或商家时，用位号、完整MPN、封装和C编号关联BOM、分商家清单与订单证据，区分配单、下单、付款、发货和到货。两类任务均有可直接使用的 [提示词](assets/prototype-review-prompts.md) 与 [记录模板](assets/prototype-test-record.md)。

指南和记录模板可在不同板卡间复用。生成 HTML 时需接入目标项目的数据与页面生成代码。硬件测试结果需以实际样板测量为准。

## 常用工具

以下命令均从仓库根目录执行；`../my-board/`、`before.json` 和 `after.json` 需替换为实际项目路径。输入格式和检查范围见对应说明。

### 直接调用嘉立创 CLI

无需 MCP 服务器即可通过 Python 入口驱动已安装客户端。先运行只读检测，再查连接和会话：

```powershell
python -X utf8 scripts/lceda_cli.py detect --out ../eda-log/01-detect
python -X utf8 scripts/lceda_cli.py doctor --out ../eda-log/02-doctor
python -X utf8 scripts/lceda_cli.py sessions --out ../eda-log/03-sessions
```

不在 PATH 时，后续命令添加 `--cli "检测返回的executable路径"`。同时安装国内/国际版时按任务选择，不能混用会话。支持 API/格式查询、独立打开副本、明确目标执行 JS、参数与日志冻结、业务失败和超时识别。Source API 可用工程/原理图/页三段身份定位；画布 API 可检查活动工程及页面。

调用方式、JS 模板和错误处理见 [CLI入口](references/cli-runner.md)。检测器取自官方 `easyeda/easyeda-cli-skill` 固定提交，保留 [Apache-2.0与来源](third_party/easyeda-cli/UPSTREAM.md)，不替换本技能的设计和验收流程。

电阻、电容默认优先 **0603（英制，1608公制）**，已有工程或明确指定优先；电气/热条件不满足时说明封装例外。[优选器件索引](references/preferred-parts.md) 已收录三种有历史查询证据的阻容，并提供按C编号去重、批量核对库身份和参数的只读JS模板。同料号在本次任务内复用查询结果；索引不是原生离线库，也不代表本板电气或焊盘映射已通过。

2026-12-09 已通过真实客户端完成 R1 放置、Source 连线、逐脚网表读回和原生区域渲染，准确检出两处预期改动。工程导出遇到权限错误，独立会话重开失败，DRC保留两条悬空端告警。见 [CLI实测记录](competition/evidence/cli-smoke-20261209/README.md)，这项小测试不计作真实小板 A/B/C 通过。

### 接入嘉立创开放平台（业务查询）

新增Python只读API入口，按官方JOP协议签名，提供Windows当前用户加密凭据、明确业务结果检查和脱敏回执。它与EDA CLI选封装、绘板分开；当前仅支持两条已观察到的PCB订单查询路径，不包含商品、库存或SMT接口。

用户在本机终端配置同一应用的AppID、AccessKey和SecretKey，输入不回显，凭据保存在仓库外：

```powershell
python -X utf8 scripts/jlc_open.py configure
python -X utf8 scripts/jlc_open.py doctor
```

`doctor`只检查配置，不宣称已连接。首次请求还需按已授权接口文档确认请求字段与成功码；详见 [开放平台接入](references/jlc-open-platform.md)。2026-12-09完成13项离线检查，包含官方签名向量与Windows加密存取；真实鉴权和业务调用待本机配置后验证。

### 生成交互原理图

先准备符合输入约定的单张整板 SVG 和连接 JSON，再检查并生成 HTML：

```sh
python -X utf8 scripts/check_schematic_delivery.py --svg ../my-board/board.svg --data ../my-board/connections.json --report ../my-board/drawing-check.json
python -X utf8 scripts/build_html_schematic.py --svg ../my-board/board.svg --data ../my-board/connections.json --out ../my-board/site/schematic.html
```

输出包含 HTML、CSS/JS、独立 SVG、连接 JSON 和检查报告。分享或移动页面时保留这些配套文件。生成器会拒绝图形检查失败的输入；覆盖已确认的派生文件需显式使用 `--overwrite`。

阅读器支持缩放、平移、模块定位、位号/网络检索、同网高亮、端点查看，以及网名、端点表、器件信息和已有嘉立创 C 编号的复制。`--scheme`、`--pcb` 可连接方案页和 PCB 页，路径必须指向输出目录内已存在的 HTML 文件。

详细字段、SVG 标注、模板和交互验收见 [统一 HTML 交付](references/html-delivery.md)。

### 比较逻辑网表

```sh
python -X utf8 scripts/compare_netlists.py before.json after.json --out audit.json
```

工具只读输入，比较器件增删、支持的身份/属性字段、引脚名称和网络，以及网络端点集合。退出码 `0` 表示所比较字段无差异，`1` 表示存在差异，`2` 表示输入或输出错误。

默认按位号匹配。确认两份输入来自同一身份体系且每个器件有显式稳定ID时，添加 `--match-by stable-id`：位号改名单列，不制造虚假的器件增删或网络变化；缺失/重复/冲突ID会报错。

它接受约定结构的 JSON 网表；其他 EDA 格式须先进行明确的字段映射。输入示例、字段覆盖和输出格式见 [网表审计说明](references/netlist-audit.md)。

## 完整工程示例

[无人船控制板](demos/boat-controller/README.md) 保留方案、引脚规划、选型、HTML/SVG 原理图、JSON/TEL/BOM、PCB 布局示意、仿真及嘉立创原生 `.epro` 快照，可用于学习工作流或从已有阶段继续设计。

两个版本需分别使用：

| 内容 | Rev F 网页、生成器与仿真 | 后续原生工程快照 |
| --- | --- | --- |
| 电源器件 U902 | TPS62132RGT | TPS563201DDCR |
| PCB 状态 | 无布线的布局示意 | 含实际布局、走线、过孔和铜皮 |
| 验证范围 | 对应 Rev F 的静态检查与行为/DC 仿真 | 历史 DRC 记录仍有 233 条明细，未完成生产验收 |

旧版仿真不覆盖后续原生电源替换，示例尚不可直接投板。具体问题见 [原生阶段说明](demos/boat-controller/native/README.md) 和 [交付缺项](demos/boat-controller/docs/handoff.md)。

需要重建示例时，准备 **Node.js 24+** 和 **Python 3.10+**，从仓库根目录执行：

```sh
cd demos/boat-controller
npm ci --ignore-scripts
npm run build
npm test
python -X utf8 scripts/check_native_archive.py
```

构建使用锁文件中的 `jsdom` 开发依赖。仿真另需 ngspice 47，绘图依赖及运行步骤见 [仿真说明](demos/boat-controller/docs/simulation.md)。示例参数不作为其他板卡的默认值。

## 目录与文档

| 路径 | 内容 |
| --- | --- |
| [SKILL.md](SKILL.md) | 技能入口、阶段路由和交付要求 |
| [agents/openai.yaml](agents/openai.yaml) | Codex 显示名称与默认提示词 |
| [references/architecture.md](references/architecture.md) | 方案、MCU 选型、引脚与电源预算 |
| [references/schematic.md](references/schematic.md) | 器件证据、封装与原理图 |
| [references/html-delivery.md](references/html-delivery.md) | HTML/SVG 模板、数据约定和验收 |
| [references/lceda-operations.md](references/lceda-operations.md) | 原生 EDA 接入、编辑、保存与读回 |
| [references/cli-runner.md](references/cli-runner.md) | 直接调用CLI、Source目标核对、JS模板和执行日志 |
| [references/pcb.md](references/pcb.md) | 布局、叠层、规则、布线与丝印 |
| [references/pcb-power-layout.md](references/pcb-power-layout.md) | 开关电源回路、反馈、热路径与Kelvin采样 |
| [references/pcb-high-speed.md](references/pcb-high-speed.md) | 高速通道、局部匹配、过孔与焊盘不连续 |
| [references/layout-routing-library.md](references/layout-routing-library.md) | 本地资料阅读范围、文件指纹与适用边界 |
| [references/verification.md](references/verification.md) | 静态检查、仿真、实板验证与交付 |
| [references/prototype-validation.md](references/prototype-validation.md) | 同版制造资料、双面装配、首板测试与问题关闭流程；附 [记录模板](assets/prototype-test-record.md) 与 [维护/审查提示词](assets/prototype-review-prompts.md) |
| [references/soldering-assistant.md](references/soldering-assistant.md) | 双面焊接页面、装配/测试状态、进度备份、测量指导与采购证据 |
| [references/netlist-audit.md](references/netlist-audit.md) | JSON 网表比较工具 |
| [references/agent-evidence.md](references/agent-evidence.md) | 真实模型运行的输入准备与证据检查 |
| [assets/](assets/) | HTML 阅读器、项目记录、引脚表、BOM 和交接模板 |
| [scripts/](scripts/)、[tests/](tests/) | Python 工具、合成电路与回归检查 |
| [competition/](competition/README.md) | 参赛目标、离线案例、真实 Agent 案例和视频提纲 |
| [demos/boat-controller/](demos/boat-controller/README.md) | 完整无人船工程示例 |

## AI 生态热身赛与运行证据

计划参加 **AI Agent 赛道（Agent Skill / Workflow）**，演示主线为“需求与方案 → 单张交互原理图 → 嘉立创原生工程 → 保存读回与网络核验”。当前工具与离线案例可运行；真实模型及原生工程端到端证据、演示视频仍待补齐。当前未声明赛事验收完成或任何模型厂商全套通过。

真实运行使用以下辅助流程。`probe` 需要本机已有 CLI；`prepare` 前须按 [运行准备说明](references/agent-evidence.md) 和 [Agent 案例](competition/agent-cases.md) 建立专用输入目录，输出目录须尚不存在：

```sh
python -X utf8 scripts/agent_evidence.py probe --out ../eda-probe
python -X utf8 scripts/agent_evidence.py prepare --case A --inputs ../board-case-a --out ../openai-case-a
```

由模型实际执行任务、保存原生工程并填写 `run.json` 后，再检查材料：

```sh
python -X utf8 scripts/agent_evidence.py check ../openai-case-a/run.json
```

`prepare` 只冻结输入并创建 `not_run` 记录；`check` 检查字段、引用和哈希，不认证电气正确。普通板卡开发无需额外生成比赛材料。

目标与缺项见 [验收表](competition/acceptance.md)，规则来源与开发历史说明见 [比赛适配](references/competition.md)。历史示例、赛期新增工作和实际模型运行分别记录，保留真实提交历史。

## 开发与检查

从仓库根目录运行 Python 回归检查：

```sh
python -X utf8 -m unittest discover -s scripts -p "test_*.py" -v
python -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

阅读器的自动浏览器检查另需 Playwright Python 和本机 Chrome/Edge。将浏览器路径替换为实际可执行文件路径，并使用独立输出目录：

```sh
python -X utf8 tests/check_reader_browser.py --browser "/path/to/chrome-or-edge" --out ../reader-browser-check
```

浏览器检查使用合成电路，剪贴板 API 使用测试桩，不等同于操作系统剪贴板实测。查看和生成正常 HTML 不需要这些浏览器测试依赖。

提交前核对本地文档链接与 Skill 参考路径，检查变更中是否包含私有工程、账号、令牌或采购信息。若环境提供 `skill-creator`，还可使用其 `scripts/quick_validate.py` 校验技能格式。

## 验证边界

HTML/SVG 表达设计，JSON/TEL 描述逻辑连接，SPICE 验证给定模型下的行为；这些产物不能单独证明原生工程已保存、封装已绑定或实板可用。生产交付仍需针对同一版本完成原生保存读回、器件到焊盘映射、ERC/DRC、制造输出和必要的实板测试。

每次交付记录实际检查范围、输入版本和未完成项，区分静态检查、仿真和实测结果。

## 许可证

原创代码与文档采用 [MIT 许可证](LICENSE)。官方CLI检测脚本保留 [Apache-2.0许可证及来源](third_party/easyeda-cli/UPSTREAM.md)。示例中的第三方内容与来源见 [第三方说明](demos/boat-controller/THIRD_PARTY_NOTICES.md) 和 [来源记录](demos/boat-controller/docs/provenance.json)。

Copyright (c) 2026 春之雪 (C29999)

</details>

<details name="readme-language">
<summary><strong>English · Click to expand / collapse</strong></summary>

<!-- Keep this English section synchronized with README.en.md. -->

`pcb-jlc-design` is a Codex Skill for development boards, controllers, interface boards, and sensor boards. It organizes requirements analysis, MCU and component selection, pin and power budgeting, schematic design, PCB implementation, verification, and handoff into a reusable workflow, with Python tools, HTML/SVG templates, and a complete example project.

The current development repository is [C29999/pcb-jlc-design.2.0](https://github.com/C29999/pcb-jlc-design.2.0). The skill invocation name is `pcb-jlc-design`.

Most detailed guides and demo pages are currently in Chinese. This README provides the English overview and usage instructions; existing file names are preserved in links and commands.

## What it provides

| Capability | Main deliverables |
| --- | --- |
| Requirements and hardware architecture | Peripheral list, editable SVG system diagram, HTML architecture page, MCU selection rationale |
| Pin and power planning | GPIO/interface allocation, power tree, load budgets, and open questions |
| Interactive schematics | One full-board SVG, left navigation, functional sections, actual wires, cross-module net highlighting, endpoint inspection, and copying |
| Native JLCEDA implementation | Native project operations through an available CLI/MCP connection, component and footprint mapping, placement, routing, saving, and readback |
| Consistency checks | Pin-by-pin JSON netlist comparison, SVG wire geometry checks, and HTML delivery checks |
| Verification and handoff | Static checks, revision-specific simulations, native rule checks, execution records, and outstanding work |
| Soldering and staged tests | Two-sided component navigation, assembly order, separate soldering/test records, and evidence-based purchasing traceability |

Start with a new board or continue from an existing stage:

Requirements and peripherals → SVG architecture → Pin and power budgets → Components and footprints → Schematic → Verification → PCB → Manufacturing outputs → Prototype testing.

MCUs, pin numbers, voltages, components, mechanical dimensions, and manufacturing rules must be confirmed for each board. The generator packages existing drawings and connection data; it does not select a circuit or automatically produce a fabrication-ready design.

## Quick start

### 1. Get the project

Use a checkout directory that matches the skill name:

```sh
git clone https://github.com/C29999/pcb-jlc-design.2.0.git pcb-jlc-design
cd pcb-jlc-design
```

### 2. Explore the complete demo (optional)

Open the [boat controller demo homepage](demos/boat-controller/index.html) in a local browser to explore the architecture, schematic, component selection, and PCB pages. Viewing the generated pages requires no server, Node.js, or Python. GitHub displays HTML source in its file viewer, so clone or download the repository and open the files locally.

See the [demo README](demos/boat-controller/README.md) for revisions, dependencies, rebuild instructions, and known issues.

### 3. Run the three offline cases (optional)

Requires **Python 3.10+** and its standard library only. No EDA installation, model API key, or third-party Python package is needed. Run from the repository root:

```sh
python -X utf8 scripts/run_contest_cases.py --case all --out ../pcb-contest-cases
```

The output directory must not already exist. Choose a new directory for each run. Replace `python` with your system's Python 3 command if needed.

| Case | What it checks | Expected result |
| --- | --- | --- |
| 01: Complete schematic | Generate a full-board reader from synthetic SVG/JSON inputs | Produce HTML with left navigation and pass the drawing checks |
| 02: Pin/net change | Change test pin `J1.1` from `3V3` to `INPUT_CHANGED` | Identify exactly one changed pin and the two affected nets |
| 03: Disconnected wire | Move a wire start away from the `U1.3` pin endpoint | Detect `unwired_pin` and reject the invalid HTML delivery |

All three cases are expected to report `passed`. For case 03, passing means the fault was detected correctly. Results are written to `../pcb-contest-cases/summary.json`; the case 01 page is at `../pcb-contest-cases/01/site/schematic.html`.

These cases use synthetic circuits and verify tool behavior only. They do not call a model or EDA, validate a real circuit, or exercise browser interactions. See the [case guide](competition/README.md) for individual commands and criteria.

## Use as a Skill

Place the complete repository in your Codex skills directory with the following structure. You can also point a task directly to this repository's `SKILL.md`:

```text
skills/
└── pcb-jlc-design/
    ├── SKILL.md
    ├── agents/
    ├── assets/
    ├── references/
    ├── scripts/
    ├── tests/
    ├── competition/
    └── demos/
```

Example invocation after installation:

```text
Use $pcb-jlc-design to continue from the current stage of this board project.
```

For a new board:

```text
Use $pcb-jlc-design to define the requirements, architecture, and power budget
for a new sensor board. Follow the demo's HTML/SVG delivery format, select the
MCU and allocate pins based on this board's peripherals, and list missing
parameters as open questions.
```

For an existing project, specify a scope such as reviewing schematics and footprint mappings, completing placement only, or comparing netlists after a particular change. Create a [project record](assets/project-record.md) for each board to track scope, input revisions, constraints, decisions, evidence, and open items.

Documentation, HTML generation, and netlist comparison can run offline. Editing native projects requires a local JLCEDA Pro installation and a working CLI/MCP connection. This repository does not distribute the EDA application or connection bridge. See [JLCEDA operations](references/lceda-operations.md) for connection, saving, and readback procedures.

### Two PCB delivery modes

Copy one prompt and replace the three bracketed fields.

**Mode 1 — Review the design before opening EasyEDA Pro**

```text
Use $pcb-jlc-design to design a board for [purpose and functions], powered by [voltage and source], with [dimensions, connector locations, or reference image]. First work offline and send me an HTML schematic of the whole board and a PCB placement sketch. Show the board outline, mounting holes, connectors, and orientation of key components. Wait for my explicit approval before opening EasyEDA Pro. Then create the native schematic and PCB, finish placement, assign the trace width rules, and check the board. Hand it over for me to route manually.
```

**Mode 2 — Complete the board in one pass**

```text
Use $pcb-jlc-design to design a board for [purpose and functions], powered by [voltage and source], with [dimensions, connector locations, or reference image]. Start directly in EasyEDA Pro. Use subagents for part selection, schematic design, and placement. Set the preferred width of ordinary signals to 6 mil and assign widths to other nets from their design conditions. I will route the board manually. Save and reopen the project, verify the netlist, and review the DRC results. Deliver the editable native project, HTML schematic, BOM, and check results.
```

### What does a one-sentence board request deliver?

A request such as "Make an 8051 LED chaser board" starts a workflow whose default endpoint is **a completed schematic and placed PCB, ready for routing**. The agent selects a documented MCU variant for the actual requirements and resolves critical power, interface and programming ambiguities. Resistors and capacitors still prefer 0603; the 8051 family name does not establish a package or pinout.

The handoff includes an editable native project with schematic, placed PCB and library dependencies; HTML architecture and interactive schematic pages; SVG and connection data; BOM and pin-to-pad mapping; native netlists, placement screenshots, reports, source and operation logs. Board outline, rules, footprints, networks and placement must be implemented and independently reopened before declaring this stage complete. Expected unrouted nets remain; routing, copper pours, final DRC and manufacturing review are still required.

New CLI templates support first import into an empty PCB, placement with baseline checks, native pad/ratline/DRC readback, and saving every schematic page plus the PCB before whole-project export. See the [routing-stage handoff guide](references/ready-for-routing.md) for parameters and acceptance criteria. Circuit decisions and placement planning still require actual engineering work.

This update has offline software checks only. No LED chaser board was tested; previously observed export-permission and independent-reopen failures remain pending validation. Reliable end-to-end native delivery has not yet been demonstrated.

### Placement and routing methods

New boards follow the user's mechanical preference: **make the outline as compact as practical and place one M3 screw mounting hole at each of the four corners**. Reserve fastener and tool clearance before reducing the outline, while preserving electrical, thermal, routing and assembly requirements. Record final dimensions, area and the constraints preventing further reduction. Choose finished hole diameter and tolerance from the actual hardware and fabrication conditions; M3 does not directly specify a 3.0 mm hole. Existing enclosure, outline and hole-position requirements take precedence. See the [mechanical placement workflow](references/pcb.md#紧凑板框与四角m3固定孔) for native-hole readback and handoff requirements. This change updates instructions and record templates; actual board validation remains pending.

The [PCB workflow](references/pcb.md) now includes methods distilled from an inspected board: use actual pins and nets to choose component orientation and routing corridors, place decoupling around supply pins and return paths, verify net-class/differential-pair/timing-group membership and effective rules, then fan out, route by group and layer, tune lengths, and read back within the authorized scope. The [routing-plan template](assets/routing-plan.md) records constraint sources, plans, actual results, and length/delay measurement coverage.

Simple controllers use only relevant steps. Resistors and capacitors still prefer 0603; reference-board layer counts, fine tracks, and small packages are not defaults. The default ready-for-routing handoff stops after placement and corridor planning. These changes improve instructions and record templates; they add no autorouting algorithm and have not undergone new native-board or hardware validation.

The workflow and planning template also cover assembly processes, termination placement, thermal and sensitive regions, test access, coupling checks, and verification after copper fill. Article-based trace, hole, and spacing values require board-specific justification. See [sources and applicability](references/layout-routing-sources.md) for reading status, manufacturer references, and heuristics that were not adopted as defaults.

Selected sections and key figures from ten user-provided PDFs inform two conditional guides: [power loops and sensing](references/pcb-power-layout.md) and [high-speed channels](references/pcb-high-speed.md). They cover switching loops versus SW nodes, feedback/Kelvin pickup and thermal paths, channel budgets, local skew compensation, via stubs and pad discontinuities. Optional planning fields record the evidence. Simple LED boards do not inherit PCIe rules; 0603 imperial remains the passive preference, with documented exceptions for specific high-speed parts.

The [reading record](references/layout-routing-library.md) lists page coverage, versions, SHA-256 fingerprints, translation discrepancies and scope limits. One CAJ file remains unread. Source PDFs/CAJ are not redistributed. This update changes instructions and templates only; validation covers format, links and installation consistency, with no demo, native EDA, simulation or hardware tests.

### Improve the Skill through user testing

You can specify: "Only update the Skill; I will test and report problems." The agent updates instructions, templates, or scripts, performs agreed offline checks, and delivers the revised version. Native EDA, browser, or hardware checks assigned to the user remain pending user retest. Describe the action, expected behavior, and observed result; include any available error, screenshot, or log without having to complete a reporting form.

See the [feedback workflow](references/feedback.md). A small board such as an LED chaser can be the user's test project, with its own confirmed components and electrical parameters. Running the full demo or competition cases is optional. Software regression results, user reports, and native/hardware acceptance are recorded separately.

### Two-sided soldering assistance and staged tests

The [soldering guide](references/soldering-assistant.md) covers both board faces, part and pin details, polarity, net navigation, assembly order and progress recovery. Inspect each part with power off. After a group is complete, check the test prerequisites and record measurements separately from assembly progress.

To find a part bag or supplier, match the designator, full MPN, package and LCSC part number across the BOM, supplier lists and order records. Report allocation, ordering, payment, shipment and receipt separately. Use the [prompts](assets/prototype-review-prompts.md) and [record template](assets/prototype-test-record.md) for either workflow.

Use these instructions and templates with the project’s existing data and page generator. Hardware results require measurements on the actual board.

## Tools

Run the following commands from the repository root. Replace `../my-board/`, `before.json`, and `after.json` with actual project paths. The linked guides define the input formats and check coverage.

### Drive the native CLI directly

The Python entry point calls the installed desktop CLI without an MCP server:

```sh
python -X utf8 scripts/lceda_cli.py detect --out ../eda-log/01-detect
python -X utf8 scripts/lceda_cli.py doctor --out ../eda-log/02-doctor
python -X utf8 scripts/lceda_cli.py sessions --out ../eda-log/03-sessions
```

Use `--cli` with the detected executable when it is not on PATH or when multiple editions exist. The runner records commands, frozen JavaScript/arguments, raw output and hashes; it checks explicit canvas or Source targets and never automatically retries writes. See the [CLI guide](references/cli-runner.md).

Resistors and capacitors prefer **0603 imperial (1608 metric)** unless an existing design, an explicit choice, or electrical/thermal requirements dictate otherwise. The [preferred-parts index](references/preferred-parts.md) contains three historically queried passives and a read-only JavaScript template that deduplicates C codes and checks library identities and listed properties in batches. Reuse results for repeated parts within a task; this index is not an importable offline library or proof of electrical suitability or pin-to-pad mapping.

The [December 9, 2026 native smoke test](competition/evidence/cli-smoke-20261209/README.md) verified resistor placement, Source wires, two expected pin/net changes and native region rendering. Project export failed with a permission error, independent reopening failed, and two dangling-wire warnings remain. This is not a completed board or an A/B/C model acceptance run.

### Connect JLC Open Platform (business queries)

The Python read-only adapter implements official JOP signing, Windows user-bound encrypted credentials, explicit business-result checks, and redacted receipts. This is separate from EDA CLI footprint selection and drawing. Only two observed PCB order-query paths are currently allowed; product, inventory, and SMT endpoints are not included.

Enter the AppID, AccessKey, and matching SecretKey in your own terminal. Input is hidden and credentials are stored outside the repository:

```sh
python -X utf8 scripts/jlc_open.py configure
python -X utf8 scripts/jlc_open.py doctor
```

`doctor` checks configuration only and does not claim a connection. Obtain request fields and the success code from the authorized API's current documentation before the first call; see [Open Platform integration](references/jlc-open-platform.md). Thirteen offline checks passed on December 9, 2026, including the official signing vector and Windows encrypted storage. Live authentication and business calls remain pending local configuration.

### Generate an interactive schematic

Prepare a single full-board SVG and connection JSON that follow the input contract, then check and package them:

```sh
python -X utf8 scripts/check_schematic_delivery.py --svg ../my-board/board.svg --data ../my-board/connections.json --report ../my-board/drawing-check.json
python -X utf8 scripts/build_html_schematic.py --svg ../my-board/board.svg --data ../my-board/connections.json --out ../my-board/site/schematic.html
```

The output includes HTML, CSS/JS, a standalone SVG, connection JSON, and a check report. Keep the companion files together when sharing or moving the page. The generator rejects inputs that fail the drawing checks. Use `--overwrite` explicitly when rebuilding confirmed derived files.

The reader supports zooming, panning, module navigation, reference/net search, net highlighting, endpoint inspection, and copying net names, endpoint tables, component information, and existing LCSC C codes. Optional `--scheme` and `--pcb` arguments link to architecture and PCB pages; each path must reference an existing HTML file within the output directory.

See [HTML delivery](references/html-delivery.md) for fields, SVG annotations, templates, and interaction acceptance checks.

### Compare logical netlists

```sh
python -X utf8 scripts/compare_netlists.py before.json after.json --out audit.json
```

The tool leaves its inputs unchanged and compares added/removed components, supported identity/property fields, pin names and nets, and net endpoint sets. Exit code `0` means no differences in the compared fields, `1` means differences were found, and `2` means an input or output error.

Matching uses references by default. Add `--match-by stable-id` when both inputs share an identity system and every component has an explicit stable ID. Renames are then reported separately without false component or network changes; missing, duplicate, or conflicting IDs are errors.

It accepts JSON netlists using the documented schema. Other EDA formats require an explicit field mapping first. See [netlist auditing](references/netlist-audit.md) for input examples, field coverage, and report structure.

## Complete example project

The [boat controller demo](demos/boat-controller/README.md) includes architecture, pin planning, component selection, HTML/SVG schematics, JSON/TEL/BOM outputs, a PCB placement illustration, simulations, and a native JLCEDA `.epro` snapshot. Use it to learn the workflow or continue an existing design stage.

Keep its two revisions separate:

| Item | Rev F pages, generators, and simulations | Later native project snapshot |
| --- | --- | --- |
| Power component U902 | TPS62132RGT | TPS563201DDCR |
| PCB state | Placement illustration without routing | Actual placement, tracks, vias, and copper areas |
| Verification coverage | Static checks and behavioral/DC simulations for Rev F | Historical DRC report contains 233 entries; production acceptance is incomplete |

The older simulations do not cover the later native power circuit replacement. The example is not ready for fabrication. See the [native project notes](demos/boat-controller/native/README.md) and [handoff gaps](demos/boat-controller/docs/handoff.md).

To rebuild the demo, install **Node.js 24+** and **Python 3.10+**, then run from the repository root:

```sh
cd demos/boat-controller
npm ci --ignore-scripts
npm run build
npm test
python -X utf8 scripts/check_native_archive.py
```

The build uses the lockfile's `jsdom` development dependency. Simulations additionally require ngspice 47; plotting dependencies and execution steps are described in the [simulation guide](demos/boat-controller/docs/simulation.md). Example board parameters are not defaults for other projects.

## Repository guide

| Path | Contents |
| --- | --- |
| [SKILL.md](SKILL.md) | Skill entry point, stage routing, and delivery requirements |
| [agents/openai.yaml](agents/openai.yaml) | Codex display name and default prompt |
| [references/architecture.md](references/architecture.md) | Architecture, MCU selection, pin and power budgets |
| [references/schematic.md](references/schematic.md) | Component evidence, footprints, and schematics |
| [references/html-delivery.md](references/html-delivery.md) | HTML/SVG templates, data contract, and acceptance checks |
| [references/lceda-operations.md](references/lceda-operations.md) | Native EDA connection, editing, saving, and readback |
| [references/pcb.md](references/pcb.md) | Placement, stackup, rules, routing, and silkscreen |
| [references/pcb-power-layout.md](references/pcb-power-layout.md) | Switching loops, feedback, thermal paths and Kelvin sensing |
| [references/pcb-high-speed.md](references/pcb-high-speed.md) | High-speed channels, local matching, vias and pad discontinuities |
| [references/layout-routing-library.md](references/layout-routing-library.md) | Local reading coverage, fingerprints and applicability |
| [references/verification.md](references/verification.md) | Static checks, simulations, hardware tests, and handoff |
| [references/prototype-validation.md](references/prototype-validation.md) | Manufacturing revisions, checks on both assembly sides, first-board tests, and issue closure; includes a [record template](assets/prototype-test-record.md) and [maintenance/review prompts](assets/prototype-review-prompts.md) |
| [references/soldering-assistant.md](references/soldering-assistant.md) | Two-sided soldering UI, assembly/test state, progress backups, measurement guidance and purchasing evidence |
| [references/netlist-audit.md](references/netlist-audit.md) | JSON netlist comparison tool |
| [references/agent-evidence.md](references/agent-evidence.md) | Input preparation and evidence checks for real model runs |
| [assets/](assets/) | HTML reader, project records, pin tables, BOM, and handoff templates |
| [scripts/](scripts/), [tests/](tests/) | Python tools, synthetic circuits, and regression checks |
| [competition/](competition/README.md) | Competition objectives, offline cases, real agent cases, and video outline |
| [demos/boat-controller/](demos/boat-controller/README.md) | Complete boat controller example |

## AI competition and execution evidence

The project plans to enter the **AI Agent track (Agent Skill / Workflow)** of the JLCEDA AI ecosystem warm-up competition. The demonstration follows requirements and architecture → a single interactive schematic → a native JLCEDA project → save/readback and net verification. Tools and offline cases are available; real model/native EDA end-to-end evidence and the demonstration video remain outstanding. No completed competition acceptance or full model-provider validation is claimed.

Use the following helpers for real runs. `probe` requires an installed CLI. Before `prepare`, create a dedicated input directory following the [preparation guide](references/agent-evidence.md) and [agent cases](competition/agent-cases.md). Output directories must not already exist:

```sh
python -X utf8 scripts/agent_evidence.py probe --out ../eda-probe
python -X utf8 scripts/agent_evidence.py prepare --case A --inputs ../board-case-a --out ../openai-case-a
```

After the model actually executes the task, saves the native project, and the run details are recorded in `run.json`, check the materials:

```sh
python -X utf8 scripts/agent_evidence.py check ../openai-case-a/run.json
```

`prepare` only freezes inputs and creates a `not_run` record. `check` verifies fields, references, and hashes; it does not certify electrical correctness. Ordinary board development does not require competition records.

See the [acceptance checklist](competition/acceptance.md) for objectives and gaps, and [competition adaptation](references/competition.md) for rule sources and development history. Historical examples, work added during the competition, and actual model runs are recorded separately, with the real commit history preserved.

## Development checks

Run the Python regression checks from the repository root:

```sh
python -X utf8 -m unittest discover -s scripts -p "test_*.py" -v
python -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

Automated reader browser checks additionally require Playwright for Python and a local Chrome/Edge installation. Replace the browser path with the actual executable and use a separate output directory:

```sh
python -X utf8 tests/check_reader_browser.py --browser "/path/to/chrome-or-edge" --out ../reader-browser-check
```

The browser checks use synthetic circuits and stub clipboard APIs; they do not verify the operating system clipboard. Viewing and generating normal HTML deliverables does not require these browser test dependencies.

Before submitting changes, check local documentation links and Skill reference paths, and review changes for private project files, account details, tokens, or purchasing information. If `skill-creator` is available in your environment, its `scripts/quick_validate.py` can also validate the skill format.

## Verification boundaries

HTML/SVG expresses a design, JSON/TEL describes logical connections, and SPICE evaluates behavior under the chosen models. These artifacts alone do not prove that a native project was saved, footprints were bound, or hardware works. Production handoff still requires native save/readback, pin-to-pad mapping, ERC/DRC, manufacturing outputs, and the necessary hardware tests for the same revision.

Each delivery records actual check coverage, input revisions, and unfinished work, distinguishing static checks, simulations, and hardware measurements.

## License

Original code and documentation are provided under the [MIT License](LICENSE). Bundled official CLI detectors retain their [Apache-2.0 license and provenance](third_party/easyeda-cli/UPSTREAM.md). See the demo's [third-party notices](demos/boat-controller/THIRD_PARTY_NOTICES.md) and [provenance record](demos/boat-controller/docs/provenance.json) for third-party materials and sources.

Copyright (c) 2026 春之雪 (C29999)

</details>
