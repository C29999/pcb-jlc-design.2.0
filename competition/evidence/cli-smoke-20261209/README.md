# CLI 开发链路实测（2026-12-09）

这是一只真实库电阻的 CLI 集成测试，不是小板 A/B/C，也不是完整电路或模型兼容性验收。原始用户工程未修改；仅操作专用 headless 测试工程。客户端 `4.1.123.e61f456f`，Windows，ONLINE 模式。

| 检查 | 实际结果 | 证据 |
| --- | --- | --- |
| 官方检测器 | 找到 D 盘客户端及版本 | [检测输出](25-detect/result.json) |
| 放置真实 R1 | C25804 / 0603WAF1002T5E；读取符号、封装和引脚几何 | [放置与库结果](14-place/result.json) |
| Source 定位 | 核对工程/原理图/页并读出 pin1=(480,500)、pin2=(520,500) | [Source读回](34-source-pins/result.json) |
| Source 连线 | R1.1 从空网变成 CLI_A，R1.2 从空网变成 CLI_B；器件及受支持属性不变 | [实际操作](35-wire-readback/input.js)、[网表差异](netlist-diff.json) |
| 保存 | API 返回 true；云工程 persist 返回 notApplicable，非本地落盘证据 | [写后结果](35-wire-readback/result.json) |
| 工程导出 | 失败：“没有权限”；未生成 .epro | [原始错误](27-save-before/02-invoke.stdout.txt) |
| 独立会话重开 | openProject 返回 false；未读到重开网表 | [失败结果](39-reopen-cloud/result.json) |
| 原生可视检查 | EDA renderRegion 输出 PNG，已检查电阻与两侧导线；这不是桌面截图 | [渲染回执](40-render/result.json)、下图 |
| DRC | 两条 SHOWDANDLING 告警，对应测试导线的悬空端 | [完整结果](35-wire-readback/result.json) |

![原生EDA区域渲染](resistor-native.png)

本机导出帮助要求“工程管理 → 下载工程”权限。首次保存/导出脚本未捕获阶段，只留下整体权限错误；后续独立保存返回 true，不能据此抹去首次失败或断言文件已经保存。新版模板已保留各阶段结果，并用测试覆盖导出抛错后的回执。权限解决前没有重复导出，也没有更换扩展身份绕过。重开 false 的具体原因尚未确认，不能把它直接归因于同一权限。

原库 Symbol/Footprint UUID 与网表中工程内库 ID 不同；当前只证实真实库引脚/焊盘几何可读，还未验收工程实例的完整绑定与脚到焊盘映射。仿真和实板均未执行。

包含 R1 的测试会话保留现场，避免丢失尚未验证持久化的内容。用于重开的第二个空会话已检查无工程、无文档后关闭；用户窗口未关闭。

## 复核材料

每个操作子目录保留当次 JS、参数、实际命令、原始 stdout/stderr 及 SHA-256。`summary.json` 列出复制时的文件哈希。这些记录来自开发中的未提交实现，底座是 `16b204f`；不能当作不同模型使用同一干净版本的正式运行。

宿主指令可见 OpenAI / GPT-6，精确模型部署版本与独立路由证据未知，见 [summary.json](summary.json)。本目录不计入厂商通过数。

在仓库根目录复核两份原生网表：

```sh
python -X utf8 scripts/compare_netlists.py competition/evidence/cli-smoke-20261209/before-netlist.json competition/evidence/cli-smoke-20261209/after-netlist.json --out ../cli-smoke-diff.json
```

预期退出 **1**：恰好两处引脚网络变化，新增/删除器件和身份属性变化均为空。`before/after-netlist.json` 是各次 `result.json.netlist` 的直接提取，没有重写网络或库 ID。零属性差异仅覆盖比较工具支持字段，不证明全部几何及电气正确。
