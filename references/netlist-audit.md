# 只读网表审计

技能自带 `scripts/compare_netlists.py`，使用 Python 3.10+ 标准库比较两个JSON连接表，不修改输入文件。只支持下述结构；其他EDA格式需要先通过明确的字段映射转换，不能直接当作兼容输入。

```powershell
python scripts/compare_netlists.py before.json after.json --out audit.json
```

## 输入合同

顶层为 `{"components": {...}}`、`{"components": [...]}` 或器件数组。器件通过 `ref/designator/Designator/DesignRef` 匹配，其次使用 `uniqueId/Unique ID`，最后允许用器件字典的稳定键。数组条目必须有显式身份，禁止用数组顺序或器件型号代替身份。位号重命名可能显示为删除和新增，需要另行核对原生关联。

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

输出包含 `added/removed/identity_changes/pin_changes/net_changes/empty_pin_components/warnings/changed`。`pin_changes` 的 `before/after` 为完整引脚记录，脚不存在时为 `null`；`kind` 为 added/removed/changed。

退出码：`0` 表示支持字段内未发现差异，`1` 表示存在差异，`2` 表示输入/输出失败。失败时旧报告可能仍存在，必须同时检查退出码。`--out` 不能指向任一输入文件。相同结果也不证明基线正确或所有字段已覆盖。

它不验证封装、几何、EDA库、DRC或物理线；检查结果要结合原生工具和可视核对。运行回归测试：

```powershell
python -X utf8 -m unittest discover -s scripts -p "test_*.py" -v
```
