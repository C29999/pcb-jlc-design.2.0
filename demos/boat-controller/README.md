# 无人船控制板 · PCB Skill 工程示例

春之雪（C29999）从已有无人船控制板工程裁剪整理。这个 demo 示范如何使用 [pcb-jlc-design](../../SKILL.md) 从需求、方案、引脚和选型推进到原理图、嘉立创绘板及分层验证。示例保留实际未决问题，可用于学习和继续设计，尚不可直接投板。

**先用浏览器打开 [index.html](index.html)**。方案和原理图都以本地 HTML 交付，保留原工程的交互式阅读方式；直接查看不需要安装 Node 或 Python。GitHub 文件页显示 HTML 源码，克隆或下载仓库后在本地打开即可。

## 对应 SKILL 的各阶段

| 阶段 | 本例文件 | 可以复用的方法 |
| --- | --- | --- |
| 需求与方案 | [HTML方案页](design/无人船统一主板方案.html)、[可编辑系统图](design/无人船统一控制板可编辑版.html)、[独立SVG](design/无人船统一控制板示意图.svg) | 先列外设和控制职责，再画电源/信号关系，记录候选与未决项 |
| MCU及资源 | [资源预算](docs/双主控资源预算与候选引脚.md)、两套引脚 HTML/SVG/JSON | 区分GPIO、裸芯片脚号、模块焊盘、连接器针脚；保留并发和内部占用约束 |
| 选型与封装 | [选型HTML](design/RevF_封装与嘉立创选型.html)、[逐位号BOM](design/RevF_封装与嘉立创选型_BOM.csv) | 分开记录物料身份、额定条件、封装绑定和DNP |
| 详细原理图 | [HTML原理图](design/原理图设计.html)、[SVG](design/无人船_整板_原理图.svg)、[连接表](design/无人船_整板_原理图连接表.json)、[TEL](design/无人船_整板_RevF.tel) | 分区阅读、位号/网络检索、引脚查看及下载；同步图形与逐引脚连接 |
| PCB规划 | [HTML布局页](design/PCB设计.html)、[布局SVG](design/RevF_PCB布局.svg) | 先安排接口、功能区、封装状态和机械边界；明确这份图尚无布线 |
| 嘉立创绘板 | [原生工程快照](native/boat-controller-20261204.epro)、[原生阶段说明](native/README.md) | 实际库对象、布局布线、走线/过孔/铜皮和分组DRC；从快照副本继续工作 |
| 仿真与核对 | [仿真说明](docs/simulation.md)、[验证记录](evidence/README.md)、`scripts/run_revf_*.py` | 先检查输入网表和模型对应，再运行电源/采样/复位模型，并保留失败条件 |
| 制造与实板 | [交付缺项](docs/handoff.md) | 未完成制造闭环或实板测试时，明确缺项与关闭条件 |

## 两个版本必须分开

| 项目 | `design/` + 生成器 + 仿真 | `native/` 原生快照 |
| --- | --- | --- |
| 来源 | Rev F生成式工程，保留后续接口/IMU/LED调整 | 2026-12-04从“无人船ROV”工程导出 |
| U902 | TPS62132RGT | TPS563201DDCR |
| PCB | 236个物理位号的无布线布局示意；TEL使用 `PENDING_*` | 包含实际布局、走线、过孔、铜皮，DRC仍有问题 |
| 仿真 | 11项电源/采样行为与DC任务；3项复位/RS485无源任务 | 本demo未对新电源电路重新仿真 |
| 一致性 | HTML/SVG/JSON/TEL/BOM由同一生成链同步 | 与Rev F不是逐器件相同的版本，不能用旧网页覆盖 |

方案页的42个P4候选GPIO分配是功能资源规划；CSI/DVP接口仍处于预留/待选型，不能据此认定已装配相机或完成电气连接。Rev F共243个逻辑对象，其中236个物理器件/测试点、7个虚拟端口，197个网络，26个默认DNP。

原生PCB本次DRC为 **28条间距、1条差分、203条未连接、1条网表问题，共233条明细**。它是后续绘板阶段的真实示例，未完成生产验收。详见原生目录中的原始结果与说明。

## 重建和检查

在本demo目录运行，使用 Node.js 24+、Python 3.10+：

```sh
npm ci --ignore-scripts
npm run build
npm test
python -X utf8 scripts/check_native_archive.py
```

构建使用锁定的 jsdom 开发依赖；查看已生成HTML无需这些依赖。`npm test`包括本地链接、网页交互、引脚同步、TEL、ADC静态裕量、历史选型字段、布局、封装标注、极性及SVG电气连接检查。第三方原始商品网页/PDF不在包内，检查不会声称重新核验了原始供应商证据。

日常改动入口：`scripts/build_pin100.cjs`、`scripts/build_p4module.cjs`、原理图模块 `scripts/schematic_*.cjs`、`scripts/data/`、`scripts/templates/`。系统框图的编辑源是 `design/无人船统一控制板可编辑版.html`，它与导航CSS/JS是保留的输入资产。修改后重建主方案页；浏览器内临时改字需要导出后保存回工程。单改生成HTML或JSON会在下次构建时被覆盖。

仿真需要单独安装 ngspice 47，命令与范围见 [仿真说明](docs/simulation.md)。原厂模型、EDA软件、连接桥、固件和工具二进制不随包分发。

## 用这份demo开发其他板

将本例当作流程与页面结构参考，新板另建工程，调用：

```text
使用 $pcb-jlc-design 为新的开发板建立需求和方案。
参考 demos/boat-controller 的HTML方案页、HTML原理图页、SVG和数据同步方式。
按本板外设重新选择MCU、分配引脚和核算电源，不沿用示例板参数。
```

只做某个阶段时，从对应输入继续；无需复制整块无人船板。对原生快照继续设计时先重新核对器件/网表/规则，并建立新版本仿真输入。

## 裁剪与来源

保留原创生成器、页面/矢量图、连接数据、必要历史电气基线、模型、说明以及一份原生工程。剔除历史工程、备份、重复仿真目录、缓存、node_modules、第三方手册/商城网页/固件及原厂SPICE库。原工程文件和Git改动保持不动。

源文件名和SHA-256见 [来源记录](docs/provenance.json)。裁剪时修复了原工程P4生成器与已交付42 GPIO候选表不同步而导致的构建中断；重建后与原始连接表逐器件/逐引脚比较，电气内容和网络索引均保持一致。参考资料缺省与历史状态见 [资料登记](docs/source-register.html) 和 [第三方说明](THIRD_PARTY_NOTICES.md)。

原创代码与说明采用仓库 [MIT许可证](../../LICENSE)。本示例中的具体硬件设计保留尚未验证的候选和已知问题，使用前需完成对应核验。
