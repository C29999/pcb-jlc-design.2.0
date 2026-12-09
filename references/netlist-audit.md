# 只读网表审计

技能自带 `scripts/compare_netlists.py`，使用 Python 3.10+ 标准库比较两个JSON连接表，不修改输入文件。只支持下述结构；其他EDA格式需要先通过明确的字段映射转换，不能直接当作兼容输入。

```powershell
python scripts/compare_netlists.py before.json after.json --out audit.json
```

## 输入合同

顶层为 `{"components": {...}}`、`{"components": [...]}` 或器件数组。默认 `--match-by reference` 通过 `ref/designator/Designator/DesignRef` 匹配，其次使用 `uniqueId/UniqueId/Unique ID`，最后允许用器件字典键。数组条目必须有显式身份，禁止用数组顺序或器件型号代替身份。此模式下位号改名可能显示为删除加新增。

原理图/PCB或版本审查应先确认稳定ID来自同一工程身份体系，再使用：

```powershell
python -X utf8 scripts/compare_netlists.py schematic.json pcb.json --match-by stable-id --out audit.json
```

`stable-id` 要求两份输入每个器件都提供显式 `uniqueId/UniqueId/Unique ID`，按此ID匹配，位号变化进入 `renamed`，不再制造虚假的器件增删和网络变化。同位号对应不同ID仍算不同实例；重复位号、重复ID、冲突ID或缺失ID报错，不默默降级为位号匹配。若ID只在字典键中，先依据导出格式在副本中明确映射到身份字段，不能因为键看起来像UUID就推断为稳定身份。不同项目的重建/导入ID未必可比，无法建立对应关系时保留关联未核实。

器件属性可位于条目顶层和 `props`，同名属性以 `props` 为准。每个器件必须有且只有一个 `pinInfoMap/pins/pin_map/pinMap` 字典或数组；数组中的每脚必须提供 `number/pin/pinNumber/Pin Number`。字典键代表脚号，若另有 `number` 则必须一致。每脚须有 `net/network/Net/Network` 字符串或 `null`；字典也允许 `"1": "GND"` 这样的简写。未连接须显式填 `null` 或空字符串，字段缺失会报错。

最小示例：

```json
{
  "components": {
    "U1": {
      "props": {"Designator": "U1", "Footprint": "verified-package", "DNP": false},
      "pinInfoMap": {
        "1": {"number": "1", "name": "VDD", "net": "VDD"},
        "2": {"number": "2", "name": "GND", "net": "GND"},
        "3": {"number": "3", "name": "RESERVED", "net": null}
      }
    }
  }
}
```

## 比较范围

- 器件键集合与关键身份属性（默认识别 `ref`、`designator`、`Designator`、`props.Designator`）。
- 每器件引脚增删、每脚 `name/net`，区分空网、`null` 和脚不存在。
- 网络到端点反向集合，用于发现端点交换和同数量的错误连接。
- 脚本 `IDENTITY_KEYS` 列出的 Device/Symbol/Footprint、值、物料号、DNP/Assembly、装配及虚拟标记变化，作为属性提示；未列出的自定义字段不比较。

空字符串、`null`、字面量 `NC` 和 `N.C.` 不组成公共网络，仍参与逐脚比较。工具不推断DNP器件导通、开关状态或网络电气作用域。显式空引脚容器会返回覆盖范围警告，应确认属于机械/虚拟元件，而非导出缺失。

输出包含 `match_by/added/removed/renamed/reference_map/identity_changes/pin_changes/net_changes/empty_pin_components/warnings/changed`。`pin_changes` 的 `before/after` 为完整引脚记录，脚不存在时为 `null`；`kind` 为 added/removed/changed。`ref` 和网络端点的前缀使用所选匹配键，`stable-id` 模式下通过 `reference_map.before/after` 还原准确位号；`renamed` 同时保留前后位号。`identity_changes` 保留支持属性的原值，因此字段命名或导出结构不同仍可能需要人工分类。

额外的机械/散热焊盘、同号多物理焊盘和空网须单独核对。工具会如实报告新增空网引脚，但不据此判短路或自动删除；逻辑引脚比较也不证明全部物理焊盘已覆盖。制造审查另按实际焊盘ID核对 pin-to-pad、物理数量、阻焊/钢网开口及器件资料。

退出码：`0` 表示支持字段内未发现差异，`1` 表示存在差异，`2` 表示输入/输出失败。失败时旧报告可能仍存在，必须同时检查退出码。`--out` 不能指向任一输入文件。相同结果也不证明基线正确或所有字段已覆盖。

它不验证封装、几何、EDA库、DRC或物理线；检查结果要结合原生工具和可视核对。运行回归测试：

```powershell
python -X utf8 -m unittest discover -s scripts -p "test_*.py" -v
```
