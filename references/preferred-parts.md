# 0603默认封装与优选器件

电阻、电容默认优先0603（英制，1608公制）。已有工程/明确指定优先；功率、工作电压、耐压、直流偏压下有效容量、温升或器件类型要求其他封装时，说明具体原因。默认的是尺寸偏好，阻值、容值、精度及额定值由本板电路决定。

## 内置哪些数据

首先维护 [preferred-parts.json](../assets/preferred-parts.json)：每个实际料号的类别、值、C编号、厂家、MPN、Device/Symbol/Footprint及所属库UUID、额定参数、证据日期和核对状态。候选索引供快速定位，不是可直接导入EDA的完整原生库。

| 内容 | 用法 |
| --- | --- |
| 电阻、电容符号和R0603/C0603封装绑定 | 优先收录，按不同料号记录实际绑定；不能用同一个10k器件只改显示值冒充其他阻值 |
| 常用LED、连接器、按键、晶振、电源IC、MCU | 按实际使用的完整型号逐步补齐；针数、极性、尺寸和变体分别核对 |
| 引脚到焊盘映射、尺寸与来源 | 验证过才记录为通过；未知状态仍可用于候选定位，不能用于生产放行 |
| 原生符号/封装/器件库文件 | 离线复现或自定义库需要时，用客户端正式导出，保留库关联及可分发来源；索引JSON不能改后缀当原生库 |
| 3D模型及机械尺寸 | 装配/高度检查按实际需要保存；仅有模型名称或预览不证明机械匹配 |

嘉立创专业版器件包含符号、封装和供应商等绑定；官方说明支持将库导出为`.elib`，也支持`.esym`/`.efoo`。查当前客户端格式后再导出或导入，完整离线库须实际重开核对。官方说明：[器件概念](https://prodocs.lceda.cn/cn/quick-start/device-concept/)、[导出库](https://prodocs.lceda.cn/cn/library/export-library/)、[封装管理器](https://prodocs.lceda.cn/cn/schematic/tools-footprint-manager/)。

## 快速选取流程

1. 先核对本板阻值/容值和额定要求，在索引中按类别、值、0603及约束筛选。没有合适项就按完整型号或参数搜索真实库；不能取相近值或只改原有器件文字。
2. 将本次用到的条目放入`{"parts":[...]}`参数文件。新客户端/新任务首次使用时，按 [CLI入口](cli-runner.md) 查询`LIB_Device.getByLcscIds`的当前签名，再用 [resolve-preferred-parts.js](../assets/cli/resolve-preferred-parts.js) 按C编号查回。
3. 模板会去重，并以最多4个并发请求核对C编号、MPN、厂家、各库UUID、绑定及索引中的参数；不会放置器件。空结果、绑定变化、属性变化、重复输入冲突或429分别报告，不自动换料、不重试。先处理不匹配项，再进行原生放置。
4. 同一任务中，同料号复用一次查询结果、同一绑定复用已读取的库对象；更换库、客户端上下文或发现不匹配时刷新。完整映射、原生尺寸、实例网络及电气条件仍须按本板检查。

沿用已明确的目标会话，不为了查库新建测试板。下面`$cli`、`$session`、`$project`须来自当前诊断和选定工程；`selected-parts.json`包含从索引选出的条目，输出目录须尚不存在：

```powershell
python -X utf8 scripts/lceda_cli.py invoke --cli $cli --session $session `
  --expect-project $project --code-file assets/cli/resolve-preferred-parts.js `
  --args-file ../my-board/selected-parts.json --require-ok --out ../eda-log/parts-01
```

模板的`ok:true`仅说明返回对象与索引列明的身份/属性一致，不能写为电气适用、封装尺寸、引脚映射、原生保存或实板通过。库存和贴装状态在采购阶段实时查询，不用索引中的历史信息承诺供货。

## 当前种子与覆盖范围

当前收录10kΩ、4.7kΩ电阻和100nF电容，均来自2026-12-08真实库查询的三条响应；[响应摘录](../assets/library-evidence/passives-20261208.json)保留原响应文件SHA-256和选中条目，索引记录摘录文件哈希。它们是历史候选，完整引脚到焊盘核验仍未完成。

本次维护未重新调用原生EDA；新增模板的验证仅为离线SDK响应模拟。待用户使用当前客户端复测。其他阻容值、51单片机、LED和连接器尚未预置具体料号；按实际需要补录，不虚构完整库。
