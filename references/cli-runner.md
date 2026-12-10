# 直接调用 CLI 开发

`scripts/lceda_cli.py` 使用 Python 3.10+ 标准库直接调用已安装客户端，保存实际执行记录。无需 MCP 服务或模型 API 密钥；模型宿主负责生成操作脚本。本工具不替代器件选型、电气验收或原生文件重开。

## 检测与发现

从 Skill 根目录执行，所有 `--out` 必须是新的日志目录：

```powershell
python -X utf8 scripts/lceda_cli.py detect --out ../eda-log/01-detect
$cli = (Get-Content -Raw ../eda-log/01-detect/result.json | ConvertFrom-Json).executable
python -X utf8 scripts/lceda_cli.py help --cli $cli --out ../eda-log/02-help
python -X utf8 scripts/lceda_cli.py doctor --cli $cli --out ../eda-log/03-doctor
python -X utf8 scripts/lceda_cli.py mode --cli $cli --out ../eda-log/04-mode
python -X utf8 scripts/lceda_cli.py sessions --cli $cli --out ../eda-log/05-sessions
```

自动取顶层 `executable` 适用于只有一个明确发行版；`ambiguous:true` 时从 `installations` 按任务已指定的发行版选择，没有指定且有歧义时再询问，不混用国内/国际会话。检测器来自[官方示例](../third_party/easyeda-cli/UPSTREAM.md)，原样保留 Apache-2.0 许可。Windows 已实测，macOS/Linux 尚未实测。检测不启动编辑器、不改变 PATH。

其他命令按 `--cli` → `LCEDA_PRO_CLI` → PATH 查找，PATH 同时有两个发行版时拒绝猜选。`doctor` 要求 `connected/versionMatch` 为 true；`resultChannel` 缺失/null 不等于断开，显式 false 则记录问题。诊断不证明有工程已打开。

```powershell
python -X utf8 scripts/lceda_cli.py api --cli $cli --search SourcePrimitiveWire --out ../eda-log/06-search
python -X utf8 scripts/lceda_cli.py api --cli $cli --class-name SCH_SourcePrimitiveWire --out ../eda-log/07-class
python -X utf8 scripts/lceda_cli.py api --cli $cli --class-name SCH_SourcePrimitiveWire --method-name add --out ../eda-log/08-method
python -X utf8 scripts/lceda_cli.py api --cli $cli --class-name ISCH_SourcePrimitiveWireAddOptions --out ../eda-log/09-options
```

入口拒绝无筛选的 `api`。格式类型用 `schema --type-name 实际类型`；完整临时源文件用 `validate --file 实际文件`，检查内层 `value.ok`，不自动降级校验。本机帮助优先于官方示例和本文件。

## 明确目标后调用

`open --path 副本路径` 打开原生副本，省略路径打开裸编辑器。默认独立 headless，`--visible` 请求可见窗口。用 `inspect --session 实际ID` 只读查看工程和文档。每次 invoke 都重新列会话，拒绝缺失、重复、明确失活的 ID，兼容不含 `status` 的客户端。用户窗口不用于独立测试。

| 互斥目标模式 | 用途 |
| --- | --- |
| `--expect-project UUID --expect-document UUID` | 画布 API；同次调用核对活动文档的工程和页面，页面参数可选 |
| `--source-target target.json` | Source API；等工程树就绪，核对真实原理图名和页名，不要求活动页 |
| `--allow-project-change` | 新建/导入/打开工程；仅明确选中的 `origin:cli` 会话 |

这些检查不是 JavaScript 沙箱，脚本仍须只改授权范围并核对旧值。`target.json` 从实际工程树填写，不照抄名称或选择第一项：

```json
{"projectId":"实际工程UUID","schematicName":"实际原理图名","pageName":"实际页名"}
```

```powershell
python -X utf8 scripts/lceda_cli.py invoke --cli $cli --session $session `
  --source-target ../my-board/target.json --code-file ../my-board/operation.js `
  --args-file ../my-board/args.json --require-ok --out ../eda-log/10-operation
```

JS 是异步函数体，用 `__CLI__.args` 读取 JSON 对象参数、`__CLI__.target` 读取已核对的 Source 身份。JS/参数冻结到日志目录，实际通过 `--code-file` 执行，避免 PowerShell 插值和 Windows 命令行长度限制。`--require-ok` 要求返回 `{ok:true,...}`，这仍只是脚本自声明条件成立。

Source 导线不自动吸附；引脚必须位于线段端点，T 接先拆分原段。用 `sch_SourcePin.getGeometry` 读取旋转/镜像后的实际端点。写后按需要等待：文件用 `waitForPersistReady`，云工程的 `notApplicable:true` 不算本地落盘；网表/DRC/区域图先打开原理图并等待 `waitForDocumentReady` 与 `waitForAllDocsConsistent`；工程树用 `waitForReady`。

## 模板与收尾

| 模板 | 参数和限制 |
| --- | --- |
| [create-schematic.js](../assets/cli/create-schematic.js) | `projectName`，新建会话配合 `--allow-project-change`；复用新工程唯一的默认原理图，不承诺本地工程模式 |
| [read-schematic.js](../assets/cli/read-schematic.js) | 画布目标模式；返回 `netlist` 与完整 DRC，空器件列表拒绝当成功 |
| [save-schematic.js](../assets/cli/save-schematic.js) | 画布目标模式；`exportPath` 是新绝对路径，父目录已存在，可选 `format:epro/epro2`；逐阶段记录保存、持久化、导出和写文件 |
| [resolve-preferred-parts.js](../assets/cli/resolve-preferred-parts.js) | `parts`为[优选索引](preferred-parts.md)中选出的条目；只读批量核对C编号、料号、库绑定及列明属性，同料号去重，不放置器件 |
| [sync-pcb.js](../assets/cli/sync-pcb.js) | 配对的新空PCB首次导入；显式 `schematicUuid` 和 `expectedComponents`，核对Board及实例身份，不用于已有PCB局部ECO |
| [place-pcb.js](../assets/cli/place-pcb.js) | `coordinateSystem:data-mil`、`apply`、`baseline:{document,source}`、`moves`；绑定同次PCB读回，源码/身份或旧值变化即停止，保留部分失败记录，不自动解锁或布线 |
| [apply-width-rules.js](../assets/cli/apply-width-rules.js) | 用户手动布线时使用。设置工程的 Track 规则和网络绑定，读回适用层的首选线宽 |
| [autoroute-widths.js](../assets/cli/autoroute-widths.js) | 用逐网线宽和适用层启动原生自动布线，按作业回执跟踪结果。参数见下方“逐网线宽” |
| [route-widths.js](../assets/cli/route-widths.js) | 已知折线路径时，按计划取宽绘制线段。传 `coordinateSystem:"data-mil"`、`apply`、同次读回的 `baseline:{document,source}`、`allowedNets`、`widthPlan` 和 `routes:[{net,layerId,points:[[x,y],...]}]`。先用 `apply:false` 预检 |
| [read-pcb.js](../assets/cli/read-pcb.js) | PCB画布目标；读取源码、器件/真实焊盘、网表、规则、全部分页飞线、完整DRC；缺项/不完整结果保留失败状态 |
| [save-board-project.js](../assets/cli/save-board-project.js) | 单板工程的 `schematicUuid`、`pcbUuid`；保存所有原理图页和PCB，再可选导出到新绝对 `exportPath`，`format` 默认 `epro2`；文件与重开仍须另验 |

上述PCB模板配合 `--expect-project` **和** `--expect-document` 使用；新板从已配对空PCB导入后继续完成板框、规则与布局，不能停在导入状态。参数示例和整包验收见 [待布线交付](ready-for-routing.md)。`getProjectFileByProjectUuid` 第二参数只是文件名，原 `save-schematic.js` 也导出整工程，但它只主动保存当前原理图，不能代替整板保存流程。

### 逐网线宽

由设计智能体根据本板原理图、器件工况和叠层生成条件文件，只向用户确认缺少的关键输入。下例用于演示输入和单位。单根 VCC 铜线的预算为 50 mV，回流路径另算。

```json
{
  "minWidthMil": 4,
  "constraints": {
    "SDA": {"kind": "signal"},
    "VCC": {"kind": "power", "layerId": 1, "layerType": "external", "copperUm": 35, "currentA": 1, "ambientC": 25, "temperatureRiseC": 10, "lengthMm": 50, "maxDropV": 0.05}
  }
}
```

```powershell
python -X utf8 scripts/plan_trace_widths.py conditions.json --pcb pcb-readback.json --out widths.json
```

这里的 `--pcb` 取 [read-pcb.js](../assets/cli/read-pcb.js) 成功读回的同版原生数据。离线方案已有完整网名清单时，可在输入中给出 `"nets":["SDA","VCC"]` 并省略 `--pcb`。计算器为每个网输出一行。上述工况下，SDA 为 6 mil，VCC 的 IPC-2221 经验温升估算约为 11.83 mil，按热态铜电阻估算的直流压降下限约为 20.54 mil，向上取整后为 21 mil。实际载流能力仍取决于叠层、邻铜和散热环境。

显式铜线回流使用 `kind:"return"` 和同样的工况字段。受控阻抗线使用 `kind:"impedance"`，填写真实 `layerId`、经确认的 `widthMil` 及 `source`。普通信号已有专用规则时也可填写 `widthMil` 和 `source`。退出码 0 表示全部定宽，1 表示计划内有未定项（`widthMil:null` 并附原因），2 表示输入无效。计划中出现待定网时，可先设置本轮范围内已定宽网络的设计规则。

**用户手动布线。** 调用 `apply-width-rules.js`，传入同次 PCB 快照中的 `baseline:{document,source}`、完整线宽计划 `plan` 和目标网数组 `scopeNets`。先用 `apply:false` 查看拟绑定的规则，再用 `apply:true` 写入当前工程并读回。规则配置可使用 mm，模板按规则单位换算（6 mil = 0.1524 mm）。如目标值超出现有上下限、同一网络类内的要求冲突或输入不完整，先核对报告中的网络与原因。差分布线的专用宽度、间距和参考层另按该对的 Differential Pair 规则核验。

用户明确委托自动布线时才进入下面的流程。原生自动布线用 `baseline:{document,source}` 绑定当前 PCB，`plan` 传入完整线宽计划，`scopeNets` 列出本轮要布的网，`layerIds` 列出实际允许的信号层。选中差分对时同时包含两端成员，用 `pairGapsMil` 按原生差分对名称传入核实过的边缘间距（mil）。先传 `action:"preview"` 查验网络类，再用 `action:"start"` 启动。每次用 `{action:"status", receipt:启动返回的receipt}` 跟踪同一作业，直到 `done:true`。作业终态、失败网和实际铜线读回均需核对，保存后按 [逐网定宽与布线](pcb.md#逐网定宽与布线) 复验。

使用前查本机方法/options，不自动切换全局模式。`save:true` 仍须查磁盘并重开；工程导出需要“工程管理 → 下载工程”权限，遇到拒绝保留错误，不改扩展身份绕过。2026-12-09 本机导出权限错误、独立云会话重开失败，见[实测记录](../competition/evidence/cli-smoke-20261209/README.md)。

将读回的 `netlist` 对象原样另存 JSON，再用 `compare_netlists.py` 比较 `components.props` 和 `pinInfoMap`；不能把整个操作回执当网表。库映射、几何和规则另行核验。

确认保存/持久化且无新编辑后，按本机 `session close --help` 关闭本任务创建的会话，传 `--destroy`。保存/重开未核实时保留现场并记录原因；不关闭用户窗口，不把服务 stop 或强制 abort 当常规清理。

## 结果与错误

每次保存 `receipt.json`、argv、stdout/stderr、时间、退出码、JS/参数与 SHA-256；有返回值时保存 `result.json`。日志可能含路径、工程名和库资料，公开前审阅。

| 退出码/状态 | 含义 |
| --- | --- |
| 0 / `returned` | 命令返回，不证明电路/文件通过 |
| 0 / `executed_unverified` | JS执行，未要求业务成功字段 |
| 0 / `asserted_ok` | JS返回 `ok:true`，仍须读回验收 |
| 1 | 被阻止、协议错误、命令或业务失败 |
| 2 | 参数/输入错误或日志目录不可创建 |
| 3 / `execution_unknown` | 等待超时，代码可能仍运行；保留部分输出，先读回，不重放 |

`429 Too Many Requests` 先辨明模型、GitHub、库服务或 CLI 的实际来源，保存错误和 Retry-After（若存在），不紧密重试。未知写入先查对象/作业状态；入口不自动重试写操作。
