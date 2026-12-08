# Rev F 仿真：输入、执行与结论

本demo包含原工程的模型和可执行脚本；它是完整工程中的验证阶段。所有脚本先读取 `design/无人船_整板_RevF.tel`，检查模型所用器件、参数、装配状态及引脚网络，发现不匹配即停止。结果不能用于 `native/` 中已经更换U902的版本。

## 运行

需要 Python 3.10+ 与 ngspice 47。使用 `--ngspice` 指定可执行文件，或设置 `NGSPICE_EXE`，或把 `ngspice` / `ngspice_con` 放入PATH。Windows分发包含 `.cm` 码模型时，安装路径需要不含空格。不会下载或内置求解器。

在demo根目录运行：

```sh
python -X utf8 scripts/run_revf_simulation.py --out reports/power
python -X utf8 scripts/run_revf_communications.py --out reports/communications
```

显式路径示例（替换为自己的实际路径）：

```powershell
python -X utf8 scripts/run_revf_simulation.py --ngspice 'C:/tools/ngspice/bin/ngspice_con.exe' --out reports/power
python -X utf8 scripts/run_revf_communications.py --ngspice 'C:/tools/ngspice/bin/ngspice_con.exe' --out reports/communications
```

重新运行前保留需要的旧结果；相同输出目录中的同名运行文件会被更新。只写输出目录，不修改电路源文件。保留整个ngspice安装目录，不能只复制一个exe。脚本为ngspice 47建立了历史回归基准，不保证其他版本数值/日志格式兼容。

## 覆盖范围

| 模型/检查 | 输入及任务 | 结果解释 |
| --- | --- | --- |
| SCT2650双5V电源 | 平均模型；假设负载、ESR/DCR、源阻抗和舵机阶跃；另测12.6/16.8/25.2V输入 | 可观察模型下的趋势，不验证真实开关损耗、补偿、保护或温升 |
| TPS62132/复位 | 3.3V一阶行为模型、NRST/P4_EN时序 | 不包含完整芯片环路或实际模块内部电路 |
| 电池采样 | 历史49.9k分压与当前68.1k分压对比；DC扫描；128组电阻/Ron/漏电组合 | 42V仅为独立ADC前端激励，不是整板输入额定值；未含ADC钳位/采样电容和真实快掉电 |
| 通信/下载路径 | TEL端点、DNP、RUN/SERVICE稳态路径；C5复位DC/RC及RS485空闲差分无源模型 | 只校核连接和假设条件；不运行MCU、Boot ROM、固件或协议 |

电源/ADC共11项求解任务。通信脚本有3项求解任务，包含23组复位DC、3种复位瞬态和6组RS485场景。脚本成功退出表示求解及对应解析式/静态断言完成；**复位场景中仍可能有不满足门限的条件**，应阅读 `reset_condition_summary` 和 `electrical_readiness`。

原工程尝试过TI TPS62132原厂模型，历史执行超时。本公开包不分发该模型，报告明确记为 `not_included`，不计入成功任务数。平均/行为模型与原厂模型不能混称。

## 输出和图形

`reports/power/results.json`、`reports/communications/summary.json` 保留输入哈希、假设、测量、判据和运行状态；同目录保留deck、日志和原始波形。完整波形及本机`.spiceinit`不提交到Git。

可选绘图需要 numpy 和 matplotlib：

```sh
python -m pip install -r requirements-plot.txt
python -X utf8 scripts/plot_revf_simulation.py --runs reports/power
python -X utf8 scripts/plot_revf_communications.py --runs reports/communications
```

发布时的简要结果见 [验证记录](../evidence/README.md)。实板上电、下载握手、Flash写入校验、协议收发、线缆与热测试均未由这些脚本完成。
