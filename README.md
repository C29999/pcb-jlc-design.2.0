# PCB 设计与嘉立创全流程 Skill

作者：春之雪（C29999）

#嘉立创EDA AI生态热身赛

PCB-JLC-Design · AI-assisted board design, interactive schematics and native EDA verification.

当前开发仓库：[C29999/pcb-jlc-design.2.0](https://github.com/C29999/pcb-jlc-design.2.0)。2026-12-08建立公开仓库并承接[原仓库](https://github.com/C29999/pcb-jlc-design)的完整提交历史；技能调用名称仍为 `pcb-jlc-design`。

这是一个面向不同开发板项目的 Codex Skill。它把从需求分析、硬件方案、引脚和电源预算、器件与嘉立创料号选型、原理图、嘉立创EDA专业版 PCB、验证到制造交付的工作整理成可复用流程。方案和原理图以可本地打开的交互式HTML交付，同时保留可编辑SVG及连接数据。

它不绑定任何单一项目的 MCU、接口数量、线宽、层叠、器件型号或机械尺寸。每个新项目都必须根据自己的芯片手册、模块资料、负载、机械约束和板厂能力重新确认。

## AI生态热身赛适配

计划参加 **AI Agent赛道（Agent Skill / Workflow）**，以“需求与方案 → 单张HTML/SVG原理图 → 嘉立创原生工程 → 保存读回与网络核验”为演示主线。赛期新增内容、已有基础和原生验证状态分别记录；当前为开发中，尚未宣称完成赛事验收或模型兼容性验证。

- [参赛目标、安装与三个可运行案例](competition/README.md)
- [目标验收表与当前缺项](competition/acceptance.md)
- [真实工程Agent案例及输入准备](competition/agent-cases.md)
- [运行准备与证据检查](references/agent-evidence.md)：只读诊断CLI、冻结案例输入、检查真实模型运行材料。
- [运行记录模板](assets/competition-run.json)：模型版本、提示词、命令、输入/输出哈希和原生证据。

在仓库根目录使用Python 3.10+运行（标准库，无需模型、EDA或第三方包；输出目录须未存在）：

```powershell
python -X utf8 scripts/run_contest_cases.py --case all --out ../pcb-contest-cases
```

预期三个案例均为 `passed`：生成一张带左侧导航的完整HTML原理图；识别一个指定引脚的网名变化；发现导线未接到引脚的异常。生成的 `summary.json`、逐案例报告及HTML可供检查。它们是合成输入上的离线工具测试；不证明真实芯片正确、模型已通过、嘉立创工程已写入或可投板。逐案例命令及真实工程复现步骤见上述说明。

开发应保留真实连续提交。新立项与仓库建立时间须按事实核对，不能把历史无人船工程作为赛期新设计或重写历史冒充；规则来源和复核日期见 [比赛适配](references/competition.md)。最终提交还需真实模型/EDA运行记录与演示视频。

真实运行新增三个辅助命令，仍只需Python标准库；`probe`另需本机已有CLI。`prepare`的输入目录须按[说明](references/agent-evidence.md)准备，不能直接拿离线合成电路作为真实模型已验证记录：

```powershell
python -X utf8 scripts/agent_evidence.py probe --out ../eda-probe
python -X utf8 scripts/agent_evidence.py prepare --case A --inputs ../board-case-a --out ../openai-case-a
# 由模型实际执行任务、保存原生工程并填写run.json之后：
python -X utf8 scripts/agent_evidence.py check ../openai-case-a/run.json
```

准备只创建`not_run`记录，证据检查只说明材料是否齐全；它们不会自动调用模型、修改工程或宣布电气设计通过。普通板卡开发继续按需求执行，不强制生成比赛记录。

## 目录

- `SKILL.md`：自动调用入口和流程路由。
- `references/architecture.md`：SVG方案框图、外设清单、MCU选型、引脚资源和电源预算。
- `references/schematic.md`：器件证据、封装、原理图和网络一致性。
- `references/html-delivery.md`：统一左侧导航、单张整板图、MCU/真实接线、高亮与复制的交付要求。
- `references/lceda-operations.md`：嘉立创EDA专业版连接、API查询、保存和读回。
- `references/pcb.md`：布局、叠层、规则、差分、布线、铺铜和丝印。
- `references/verification.md`：静态检查、仿真、实板验证和交付清单。
- `references/netlist-audit.md`：只读网表审计工具说明。
- `references/competition.md`、`competition/`：比赛适配流程、目标验收、复现案例与视频提纲。
- `scripts/run_contest_cases.py`：三个离线案例的可重复执行、判据检查与证据输出。
- `scripts/agent_evidence.py`：真实运行的只读连接诊断、冻结输入、证据齐全性/哈希检查。
- `scripts/compare_netlists.py`：比较两个 JSON 逻辑网表，不修改输入文件。
- `scripts/test_compare_netlists.py`：网表工具的回归测试。
- `scripts/build_html_schematic.py`、`scripts/check_schematic_delivery.py`：通用HTML阅读器生成及图形连接检查。
- `assets/html-reader/`：从原工程提取的方案/原理图HTML、CSS和交互模板，不绑定任何MCU。
- `tests/`：阅读器和图形检查器的合成电路回归测试。
- `assets/`：项目记录、引脚映射、BOM 和交接模板。
- `agents/openai.yaml`：Codex 界面名称和默认提示词。
- `demos/boat-controller/`：从真实无人船板工程裁剪的完整流程示例，含HTML方案/原理图、生成源码、网表/BOM、布局示意、仿真和后续嘉立创原生快照。
- `LICENSE`：MIT 许可证正文，版权署名为春之雪（C29999）。

## 使用

克隆当前仓库时指定目录名，保持与技能名称一致：

```sh
git clone https://github.com/C29999/pcb-jlc-design.2.0.git pcb-jlc-design
cd pcb-jlc-design
```

将本仓库内容放入 Codex 技能目录下名为 `pcb-jlc-design` 的文件夹，确保入口为 `skills/pcb-jlc-design/SKILL.md`。未安装时也可以在任务中直接指定本目录的 `SKILL.md` 路径。安装后调用：

```text
使用 $pcb-jlc-design，从当前开发板工程所在阶段继续工作。
```

建议每个开发板项目保留一份 `assets/project-record.md`，记录本轮范围、输入版本、关键约束、决策、证据和未决项。模板中的空字段必须根据当前项目填写，不能直接沿用其他板子的参数。

可以从不同阶段使用，例如“为新的传感器板整理方案和电源预算”“检查当前控制板原理图与封装映射”“在嘉立创中完成这块接口板的布局布线”。每次以当前板卡需求为准；默认沿用示例的左侧导航与单张整板分区原理图，用户明确要求其他形式时再调整。

文档整理和网表比较可离线进行。直接编辑原生EDA工程需要嘉立创EDA专业版及当前环境可用的 MCP/CLI 连接能力，本仓库不包含EDA软件或连接桥。工具不可用时，技能会保留原生操作为未完成项。

## 第一阶段的交付

完整新板先整理功能与外设需求，输出可编辑SVG系统框图，再核对MCU资源和电源预算并更新方案。具体要求见 [方案与预算](references/architecture.md)。交付包括：

- 可编辑SVG系统框图，标出MCU、外设、连接器、电源及接口关系。
- HTML方案页，组织SVG、需求、选型、预算和未决项；提供导航及缩放。
- 外设需求清单和MCU选型依据。
- 初步引脚/并发资源预算、电源树和负载预算。

候选型号、未知脚号及未定连接显式标注；无MCU的板卡按实际控制器/上游主机表达。方案明确后再细化原理图，SVG与相关清单随设计同步更新。

原理图阶段交付一张完整SVG的HTML阅读页，黑框区分模块，MCU及引脚落图，阻容接入真实电路。左侧导航定位同一张图，点击网络全图同步高亮，双击查看端点，支持复制网名、器件信息和已有C编号。网页与原生EDA分别标注版本，保持数据同步；HTML不代替原生封装绑定、ERC/DRC或制造输出。

具体模板、输入格式与命令见 [统一HTML交付](references/html-delivery.md)。生成器负责包装已有整板电路图，不会自动决定器件或补造电气连接。

## 完整工程 demo

从 [无人船控制板示例](demos/boat-controller/README.md) 开始；克隆后用浏览器打开 [demo首页](demos/boat-controller/index.html)，即可进入方案、原理图、选型与PCB页面。GitHub文件页只显示HTML源码，本地查看无需服务器或Node。

示例保留整个开发链路，而非单独的电路仿真：可以重建HTML/SVG/JSON/TEL/BOM，执行静态与交互检查，复跑ngspice行为/平均/DC模型，并导入嘉立创原生`.epro`快照继续绘板。具体命令和依赖见demo说明。

Rev F网页/模型使用TPS62132，后续原生工程已换为TPS563201，两个版本明确分开。原生PCB仍有DRC问题；仿真通过不表示实板通过。例板参数不成为其他开发板的默认值。

## 网表比较

```powershell
python -X utf8 scripts/compare_netlists.py before.json after.json --out audit.json
```

需要 Python 3.10+，不依赖第三方包。输入结构见 [网表审计说明](references/netlist-audit.md)。退出码 `0` 为所比较字段无差异，`1` 为有差异，`2` 为输入/输出错误。它比较器件属性、引脚名称/网络和网络端点，不代替原生 EDA 的封装、PCB 几何、ERC、DRC 或制造检查。

## 设计边界

网页、SVG、JSON、TEL、SPICE 和静态检查结果都要注明证据范围。它们不能单独证明嘉立创原生工程已保存、封装已经绑定、整板已经通过生产检查或实物已经下载通信成功。

## 开源前检查

- 删除项目私有的工程文件、账号信息、访问令牌和采购隐私。
- 确认 `SKILL.md` 中的参考路径都存在。
- 若环境提供 skill-creator，使用 `python -X utf8 <skill-creator>/scripts/quick_validate.py <本目录>` 校验技能格式。
- 在本目录运行下列命令验证网表工具：

```powershell
python -X utf8 -m unittest discover -s scripts -p "test_*.py" -v
python -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

阅读器浏览器测试另需Playwright Python和Chromium；查看、生成正常交付HTML不需要这些测试依赖：

```powershell
python -X utf8 tests/check_reader_browser.py --browser "本机Chrome或Edge可执行文件" --out "仓库外的测试目录"
```

## 许可证

本项目采用 [MIT 许可证](LICENSE)。

Copyright (c) 2026 春之雪 (C29999)
