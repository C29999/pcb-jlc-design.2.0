# 目标验收表

状态日期：2026-12-10。本次仅增补FOC反馈改进与离线回归，其他项保留原有证据状态。`已实现`描述代码或流程能力，`已实测`必须关联本次运行证据；当前不声明赛事完赛。

| ID | 目标与判据 | 现有实现/方法 | 当前状态及待补证据 |
| --- | --- | --- | --- |
| G01 | 新板需求、SVG方案、MCU与电源预算相互对应，未知项可追踪 | [方案流程](../references/architecture.md)、[HTML模板](../assets/html-reader/scheme.html) | 流程与模板已有；新板模型生成案例待实测 |
| G02 | 单张整板图、模块、MCU引脚和真实连线；左侧导航、高亮和复制 | [生成器](../scripts/build_html_schematic.py)、[浏览器检查](../tests/check_reader_browser.py) | 通用实现已有；离线案例01可复现，真实板和本次浏览器结果另记 |
| G03 | 原生工程可打开，器件/封装映射可读；修改后保存、读回并重开 | [CLI入口](../references/cli-runner.md)、[原生流程](../references/lceda-operations.md) | 单电阻实测已完成放置、Source连线、网表读回和区域渲染；导出权限错误、独立重开失败、完整实例映射未验收，详见[证据](evidence/cli-smoke-20261209/README.md)；三个真实案例持久化仍待完成 |
| G04 | 指定改动被准确识别，无关器件和网络不变 | [网表比较](../scripts/compare_netlists.py) | 离线案例02可复现；[单电阻原生网表](evidence/cli-smoke-20261209/netlist-diff.json)准确检出两脚网络变化、受支持属性不变；完整小板B及几何核对待完成 |
| G05 | 错网/断线能检测，错误图纸不被交付为通过 | [图形检查](../scripts/check_schematic_delivery.py) | 离线案例03可复现；真实原生故障与修复复验待补 |
| G06 | 至少三个案例有输入、命令、预期结果及真实记录 | [案例说明](README.md)、[运行器](../scripts/run_contest_cases.py) | 三个离线功能案例可执行；三个Agent/EDA任务待冻结输入和运行 |
| G07 | 至少一家厂商的实际模型名称/版本及运行证据齐全 | [记录模板](../assets/competition-run.json)、[Agent任务](agent-cases.md)、[材料准备与检查工具](../scripts/agent_evidence.py) | 计划OpenAI；可自动冻结输入和查证据缺项，真实模型全套通过仍待实测 |
| G08 | 不同板卡复用流程，旧板参数不带入新板 | [无人船demo](../demos/boat-controller/README.md)、[FOC反馈复盘](../references/cases/2026-12-10-foc-layout-selection.md) | 已从历史FOC反馈补齐各维选型/脚组映射、单条飞线与整齐度流程，并增加布局计划源码基线保护；26项PCB模板离线检查通过。未重新验收FOC或A/B/C任务，工况、机械及原生效果仍待核验；未内置该板参数为默认值 |
| G09 | 关键模型与真实连接一致，仿真/实板边界清楚 | [分层验证](../references/verification.md) | 历史仿真只覆盖对应Rev F；新板仿真和实测分别待执行 |
| G10 | 中文README、源码、真实历史、可复现材料和演示视频可公开访问 | [参赛说明](README.md)、MIT、Git历史 | 2026-12-08已核对新仓库公开及赛期内创建，完整历史已推送，安装地址已更新；视频、真实模型/EDA运行材料及新立项资格核对待完成 |

每次验收在独立运行目录保存`summary.json`或填好的模型运行记录，并把本表对应项链接到公开且可复核的证据。局部检查通过不能把整行所有目标一并标为完成；负例通过表示正确发现问题，不表示输入电路合格。
