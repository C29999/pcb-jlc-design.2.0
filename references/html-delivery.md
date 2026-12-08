# 统一HTML方案与原理图交付

用户已要求后续不同板卡沿用原工程的HTML布局与交互。生成/修改HTML前必读本文件，并查看 [方案demo](../demos/boat-controller/design/无人船统一主板方案.html) 与 [整板原理图demo](../demos/boat-controller/design/原理图设计.html)。这是默认交付形式；用户明确另行指定时按其要求调整。

## 复用入口

| 文件 | 用途 |
| --- | --- |
| [scheme.html](../assets/html-reader/scheme.html) | 方案页骨架：左侧品牌、三阶段导航、本页目录，右侧系统图和预算 |
| [design-nav.css](../assets/html-reader/design-nav.css)、[design-nav.js](../assets/html-reader/design-nav.js) | 从原工程保留的方案页样式、章节高亮和移动端导航 |
| [schematic.html](../assets/html-reader/schematic.html)、[reader.css](../assets/html-reader/reader.css)、[reader-extra.css](../assets/html-reader/reader-extra.css)、[reader.js](../assets/html-reader/reader.js) | 原工程整板阅读器的通用模板；样式继承原文件，去除固定MCU/引脚/烧录假设 |
| [build_html_schematic.py](../scripts/build_html_schematic.py) | 把已绘制的整张SVG及连接数据嵌入离线阅读器；不会自动设计电路或布线 |
| [check_schematic_delivery.py](../scripts/check_schematic_delivery.py) | 检查单图、模块、MCU本体、引脚及真实正交导线的几何连接 |

先复用模板，再填本板内容；不从零另做顶部导航、卡片叠图或多页阅读器。scheme.html中的双花括号字段是创建时的替换位置，交付前全部替换，未开展的PCB阶段保持禁用说明；已有PCB页时再设置有效链接。不要为凑导航创建“已完成”空壳。

## 版式和电路表达

1. **左侧导航一致。** 桌面左栏为项目名称、`01 PCB方案设计 / 02 原理图设计 / 03 PCB设计`、本页目录；右侧为内容。保留白底、蓝色选中态和当前项标记。移动端可折叠，不能以顶部导航取代桌面左栏。
2. **一张整板。** HTML只承载一张主电路SVG，独立导出也为同一张。模块定位改变视口/高亮，不隐藏、拆分或替换电路。把12张SVG放进同一HTML，或者仅缩放拼接12页，均不能替代重新组织的整板图。
3. **分区清楚。** 按本板电源、MCU、驱动、采样、接口等功能安排紧凑黑框、标题和阅读顺序；所有模块都能从左侧定位。新增功能不能只出现在说明文字里。
4. **MCU真实落图。** 显示本板MCU位号/型号、本体、物理脚号和逻辑脚名，完整覆盖电源/地/时钟/复位/启动/下载/已用IO；其余脚明确NC或待确认。允许多单元符号，但全部位于同一整板图并标明同一器件，不可仅画“MCU”框或用引脚表代替。无MCU的板不强加MCU。
5. **阻容接入电路。** 串并联、反馈、去耦、栅极、采样滤波等按拓扑真实画线，线头落在引脚上，连接点可见。模块内同网端点应通过真实线段连通；不能把阻容单独排成清单，两端贴网名就算完成。跨模块采用同名端口时，明确全局作用域；不要为“全连”画穿过全板的蜘蛛网，也不要把不同网络短接。
6. **新板独立核算。** 继承的是布局和阅读能力，不能复制无人船或TC264的MCU、脚号、器件、母线或默认电压。缺资料时保留可见未决项，不编造具体脚号完成图形。

## 必须保留的阅读交互

- 单击任何网名、引脚端点、端口或实际导线，全图相同网络的文字、引脚和导线同步高亮，跨模块也一致。精确匹配网络身份，`PWM_U`不能连带选择`PWM_UH`；NC不形成公共网络。
- 双击网络显示完整端点表，包含位号、脚号、脚名和模块，可逐项跳转。选择某模块不能使其他模块的网络高亮失效。
- 位号/网名检索、模块筛选、整张适配、清晰阅读、缩放和平移、清除高亮。搜索和点击使用相同网络索引。
- 器件详情显示型号、引脚、装配、候选/核对状态和依据。
- 点击网名或红色C编号后按 `C` 复制；另提供“复制所选”、复制网名、端点表、器件引脚、已有C编号按钮。输入框/文本框/输入法编辑时不抢占`C`键，不破坏Ctrl/Cmd+C。
- C编号只能来自当前器件记录，保留选型状态；没有真实编号则显示待选型并禁用编号复制，不能捏造采购编号。
- 离线`file://`使用 Clipboard API；不支持或拒绝时尝试兼容复制，仍失败则显示可选中文本供手动复制。只有API成功或兼容命令返回成功时显示“已复制”。弹窗内反馈也必须可见。
- 导出整张SVG、BOM、连接JSON。当前选中/高亮样式不能污染导出SVG。生产网表仅在确实生成且核对后提供。

## 输入数据与SVG约定

生成器以本板器件/连接数据为维护源，同时输出同一版本SVG和JSON。字段与demo相近，但通用阅读器不依赖demo的固定脚号和页名。

```json
{
  "title": "当前板名",
  "revision": "本板版本",
  "status": "设计评审稿，列明未决项",
  "notes": "来源、原生EDA版本和验证边界",
  "controllers": ["U1"],
  "sheets": [{"id": "board", "width": 1900, "height": 1140}],
  "panels": [{"id": "mcu", "title": "MCU最小系统", "x": 40, "y": 100, "w": 900, "h": 800}],
  "components": [{
    "ref": "U1", "value": "核实后的完整型号", "role": "mcu",
    "pins": {"实际脚号": {"name": "实际脚名", "net": "本板网络"}}
  }]
}
```

这是字段示意，不是完整设计。`components`列出全部器件；阻容的`role`为`passive`。每个引脚的`net`为字符串或`null`，不接填`state:"nc"`，未知填`state:"pending"`，两者不可混用。无MCU板明确`controllers:[]`。`packageSelection`可含`lcscCode`及`selectionStatus`；没有则省略。`sheets`只含整板一项；`panels`使用整板绝对坐标。

SVG标注：

- 根为 `<svg id="svg-board" class="circuit" viewBox="0 0 宽 高">`，不可嵌套另一个电路SVG。
- 每模块 `<g data-panel="mcu">`，内含 `<rect class="module-frame">` 和可见标题，矩形位置与panels相同。
- 器件为 `<g class="component" data-ref="U1">`，内含带`chip`或`symbol`类的实体符号及可见位号、值。多单元器件用多个同位号组，但每个物理引脚仅出现一次。
- 引脚外部连接点是 `<circle class="pin" data-ref="U1" data-pin="实际脚号" data-net="网络" cx="..." cy="..." r="3"/>`。NC/待确认点不设`data-net`，设对应`data-state`并绘制NC叉/待确认标记。
- 真实导线采用 `<line class="wire" data-wire="网络" .../>` 或正交`polyline`；芯片内部引线/阻容符号线不冒充器件之间的导线。
- 多线中部相交且确实连接时，绘制 `<circle class="junction" data-net="网络" cx="..." cy="..." r="3"/>`；无点的跨越不据此判为连接，连接点也不得碰到其他网络。
- 可点击网名为 `<text data-net="网络">网络</text>`。跨模块端口额外加 `data-port="global"`，`x,y`在实际线端，文本必须为该网络名。普通悬空文字不证明连接。
- 红色编号为 `<text data-ref="R1" data-package-code="当前记录的C编号">编号</text>`，从结构化选型记录生成。
- 模块/端点可以使用`translate`，检查前将其他涉及电气几何的变换展平；符号自身可旋转。为便于独立核对，导线导出为正交line/polyline；其他画法需提供等效检查器，不能绕过几何验证。

命令以技能根目录为工作目录；路径换成当前工程：

```sh
python scripts/check_schematic_delivery.py --svg /project/design/board.svg --data /project/design/connections.json --report /project/design/drawing-check.json
python scripts/build_html_schematic.py --svg /project/design/board.svg --data /project/design/connections.json --out /project/outputs/schematic.html --scheme index.html
```

`--scheme`和`--pcb`只传输出目录内确实存在的相对HTML路径。生成器不会设计电路，只包装通过表达检查的图纸；重建已确认的派生文件时使用`--overwrite`。旧工程不能仅改SVG属性来伪造通过，要修复实际绘图源、连线和布局。

## 交付前验收

静态检查至少确认：一个主SVG、模块/边框和定位范围吻合、MCU与所有器件本体存在、图上逐引脚集合/网名匹配、NC语义、真实线段到端点、模块内同网连续、阻容不是孤立清单、不同网络没有线端短接。检查失败时修生成器；不能只写“JSON一致”。当前脚本不判断原厂脚号、电气功能、隐形CSS或原生ERC；这些检查分别进行。

真实浏览器用`file://`打开：

1. 截图检查桌面左栏、整张图和一个MCU/驱动模块细节，检查移动端折叠和文字重叠。
2. 点击一个跨两个以上模块的网络，核对所有同网导线/端点高亮，其他网不亮；切换模块后仍可追踪；清除后全部恢复。
3. 双击显示的端点集合须与连接表完全一致，并实际跳转；检查NC不会组成网络。
4. 复制网名、端点表和C编号，检查传给剪贴板的值；模拟拒绝时检查手动复制文本及失败反馈；输入框按C应正常输入。记录是否只做API桩测试，不能声称系统剪贴板实测。
5. 检查本地链接、导出内容、缩放/平移和浏览器错误。只显示按钮不算功能完成。

模板自身回归测试位于 `tests/test_schematic_delivery.py` 和 `tests/check_reader_browser.py`。后者使用Playwright和本机Chromium，仅测试合成电路，不替代对当前真实板卡逐引脚核对与可视检查。最终记录当前板卡的证据及未测项。
