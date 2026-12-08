# PCB-JLC-Design · 参赛开发与复现

#嘉立创EDA AI生态热身赛

作者：春之雪（C29999）。计划赛道：AI Agent / Agent Skill。当前状态：工具与离线案例可运行，真实模型及原生工程端到端证据待补齐；此目录不是完赛证明。

## 项目目标

1. **场景与问题**：服务不同开发板从需求到原理图和PCB的开发，减少外设遗漏、引脚冲突、选型证据断档，以及网页、BOM与EDA工程不一致。
2. **关键能力**：整理需求、电源与引脚预算；输出SVG方案和单张交互原理图，保留左侧导航、功能分区、真实连线、同网高亮、端点定位和复制。增量修改后给出可检查的连接差异。
3. **接入方式**：由模型宿主调用Skill和嘉立创CLI/MCP，按当前API操作本地原生工程；通过保存、读回和网表比较建立可追踪记录。`.eprj3`路径与源码校验见 [操作说明](../references/lceda-operations.md)。
4. **交付与验证**：交付Skill、Python辅助脚本、HTML/SVG模板、示例及运行证据；先验证小型冻结输入，再使用已有无人船和新的TC264 FOC工程验证适配。目标与实测进度见 [验收表](acceptance.md)。

Skill组织模型任务；生成脚本只包装已绘制并通过检查的SVG，不会独立选择MCU或自动生成可投板电路。硬件参数按每块板重新确认。

## 安装与运行条件

克隆公开仓库：

```sh
git clone https://github.com/C29999/pcb-jlc-design.2.0.git pcb-jlc-design
cd pcb-jlc-design
```

离线案例仅需Python 3.10+标准库，Windows可使用下列PowerShell命令；其他系统把`python`替换为本机Python 3命令。无需安装EDA、Node或模型API密钥。

要让Agent使用本技能，将完整仓库目录安装为宿主的`pcb-jlc-design`技能目录，入口为`SKILL.md`；已安装时保留原位置并核对版本。当前Codex入口示例：

```text
使用 $pcb-jlc-design，按 competition/agent-cases.md 准备当前板卡的真实工程复现。
先核对输入和当前工具能力，把实际模型与原生工程证据记入运行记录。
```

真实原生测试还需要可用的嘉立创EDA专业版及CLI/MCP、正确库对象和冻结设计输入。本仓库不分发EDA软件或连接桥；工具来源见 [官方CLI文档](https://prodocs.lceda.cn/cn/api/guide/cli.html)及 [官方CLI Skill](https://github.com/easyeda/easyeda-cli-skill)。安装方式按各自当前说明，不复制旧版本接口。对不使用Codex的宿主，按其技能/工具接入机制加载；只有实测后才记录为支持。

## 三个可运行的离线案例

以下是本仓库自行定义的工具功能案例；全部使用 [合成电路](../tests/reader_fixture.py)，其中控制器和商品编号均为测试数据。它们不设计真实板、不访问模型、不写入EDA，也不证明模型兼容性。

在仓库根目录执行，输出目录必须尚不存在，避免覆盖此前证据：

```powershell
python -X utf8 scripts/run_contest_cases.py --case 01 --out ../pcb-case-01
python -X utf8 scripts/run_contest_cases.py --case 02 --out ../pcb-case-02
python -X utf8 scripts/run_contest_cases.py --case 03 --out ../pcb-case-03
```

也可一次执行：

```powershell
python -X utf8 scripts/run_contest_cases.py --case all --out ../pcb-contest-cases
```

| 案例 | 输入与动作 | 预期结果 | 主要产物（相对于输出目录） |
| --- | --- | --- | --- |
| 01 完整原理图交付 | 使用已连接的合成SVG和JSON，运行交付生成器 | 正好一张主图、三个模块、控制器U1、左侧导航；图形检查无错误 | `01/site/schematic.html`、`01/site/schematic-delivery-check.json` |
| 02 引脚网络变更 | 仅将测试输入的`J1.1`由`3V3`改为`INPUT_CHANGED`，运行逐引脚比较 | 恰好一个引脚发生变化；两个受影响网络端点变化；无器件增删及属性变化 | `02/before.json`、`02/after.json`、`02/netlist-diff.json` |
| 03 导线断开检测 | 把PWM导线起点从U1.3端点移开一个图形单位，保持JSON不变 | 报告包含`unwired_pin`，构建器拒绝交付错误HTML；该案例通过表示正确发现异常 | `03/broken.svg`、`03/drawing-check.json`、`03/rejected-build.txt` |

`summary.json`记录每个案例的实际判据结果、源码版本、运行时间及产物哈希。退出码`0`表示所选案例满足预期，`1`表示至少一个判据失败，`2`表示参数/输出目录等运行错误。案例02的底层比较程序返回`1`表示检测到变化，案例03的底层图形检查返回`1`表示检测到错误；运行器核对差异内容后把这些预期结果判为案例成功，不会吞掉意外失败。

运行记录中的命令以各案例目录为工作目录，`{repo}`需替换为本次检出的仓库绝对路径；`summary.json`自身不列入其产物哈希清单。源码尚有未提交修改时会记录`dirty: true`，不能据此声称多模型使用了同一个干净提交。

浏览器打开案例01的HTML可以人工检查交互；离线案例自身只验证生成与静态结果。自动浏览器交互检查另用根README中的`tests/check_reader_browser.py`，需要Playwright和Chromium。

## 真实模型与EDA验证

按 [Agent案例](agent-cases.md) 准备真实输入和三个任务；使用 [准备与证据检查](../references/agent-evidence.md) 中的`probe → prepare → 实际执行 → check`流程生成并填写版本2 [运行记录](../assets/competition-run.json)。准备不会调用模型，检查不会认证电气正确。模型厂商计划先用OpenAI，具体名称、版本和宿主版本必须按实测填写，目前未声明任何厂商全套通过。

不同厂商应使用同一源码提交、相同输入和判据；不能换提示词或降低验收后直接对比通过数。失败、缺少资料及无EDA连接也保留记录。

无人船例板是历史验证输入：Rev F生成式方案与后续原生快照是不同版本，原生快照仍有233条历史DRC明细；旧仿真不覆盖后续电源替换。参见 [demo说明](../demos/boat-controller/README.md)。TC264 FOC为待准备的跨板案例，不随本次Skill更新自动完成或发布。

## 开发来源与验收

- 当前公开仓库为 [pcb-jlc-design.2.0](https://github.com/C29999/pcb-jlc-design.2.0)，GitHub元数据记录创建时间为2026-12-08 15:06:04（北京时间）。该时间落在官方公布的2026-12-03至2027-02-12赛期内；公开状态和创建日期已核对，不能据此推定“赛期新立项”或最终参赛资格。
- 新仓库承接 [pcb-jlc-design](https://github.com/C29999/pcb-jlc-design) 的完整Git历史，首批推送为 `4edad07cd6373760203b91ffe635fb96b2980971`，最早可见提交为2026-12-04。继续按实际改动提交，不重置提交日期或把迁移描述为从零开发。
- 历史无人船输入来源见 [来源清单](../demos/boat-controller/docs/provenance.json)。将其与赛期新增工具、模型运行记录分开。
- 2026-12-08新增比赛模式、原生`.eprj3`校验指引、三个可执行离线案例、目标验收及运行模板。真实工程端到端证据与视频待完成。
- 2026-12-08继续增加只读CLI诊断、案例输入与判据冻结、版本2运行记录和证据检查；工具测试与真实模型案例分别报告。
- 本仓库采用 [MIT许可证](../LICENSE)。第三方资料按原授权处理；提交前检查可公开范围。

比赛的“赛期新立项、赛期新建公开仓库”等条件须依据实际情况核对，主办方决定资格；新建空仓库或重写历史不能代替新开发。官方来源及核对日期见 [比赛适配](../references/competition.md)。

## 演示视频提纲

1. 展示一个实际开发任务及冻结输入，说清原有基础和本次新增能力。
2. 展示模型/宿主版本和运行提示词；实际生成方案、打开整板原理图，演示左侧导航、跨模块高亮、端点和复制。
3. 展示同一任务的嘉立创原生工程、保存读回、网表比较及规则检查结果。
4. 做一次限定范围修改，再展示变化；注入一个异常并演示系统检测、停止错误交付及修复后的复验。
5. 对照目标验收表说明已完成、未完成及复现命令。视频简介完整保留`#嘉立创EDA AI生态热身赛`。

视频必须使用真实运行；当前无视频链接，不把本提纲当作视频已提交。
