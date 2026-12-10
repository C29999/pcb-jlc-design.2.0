# 不同宿主上的子智能体协作

先读 [技能入口的角色与交付物](../SKILL.md#自动调用子智能体)，再根据**当前会话实际暴露的工具**选择调用方式。给每个子任务传入角色、目标、同版输入或可访问的快照、读写范围、交付物与验收条件。子会话无法访问父级路径时，传入必要的字段或宿主内可读取的文件引用。

## DeepSeek Harness（DSH）

将完整技能包放在用户级 `<dshHome>/skills/pcb-jlc-design/` 或项目的 `.dsh/skills/pcb-jlc-design/`，保留入口、参考、模板和脚本的相对路径。会话提供 `skill` 工具时，用 `skill({name: "pcb-jlc-design"})` 加载。项目里存在同名包时，先确认命中版本。[DSH 技能发现规则](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/docs/subsystems/skills.md)

调用会话中注册的委派工具，常见名称为 `subagent`。按当前工具的参数定义传入独立任务。对于使用 `description` 和 `prompt` 的版本，前者写“复核装配空间”，后者给出同版快照、负责孔位、五金尺寸来源和返回条件。同步调用直接取结果，后台调用按回执中的任务标识收取作业输出或等待完成通知。只收到启动回执时，任务仍在进行。[DSH 委派工具实现](https://github.com/deepseek-ai/deepseek-harness/blob/47f943859bef60e4160492346772ded9b24f765a/packages/subagent/tool-subagent/src/index.ts)

布局负责人继续派装配检查员，需要子会话也暴露委派工具，且当前配置允许两次父子委派。不同版本、预设与提供方的深度和结果返回方式有差异。若子级不能再派，让主智能体直接派装配检查员，再将其结果交布局负责人复核。[DSH 子智能体工具与深度规则](https://github.com/deepseek-ai/deepseek-harness/blob/da0d9842537f4ce472691d53ad9467eaa5a0b0a8/packages/subagent/tool-subagent/README.md)

## 豆包模型与 Eino ADK

宿主通过火山方舟适配器配置支持工具调用的豆包模型，为本轮需要的角色创建独立的 ADK Agent。主智能体加载本技能，子角色的指令取自同版技能入口与对应专业参考。由宿主提供模型、凭据及实际授权的数据工具，读取快照的角色仅接收只读输入。[Ark 模型配置](https://github.com/cloudwego/eino-ext/blob/03db0f5c5bdf69f798db7ca6418fa499cf86a228/components/model/ark/README_zh.md)

例如，现有 Eino 宿主已配置装配检查员 `assembly`，以及布局与主智能体的 `adk.ChatModelAgentConfig`。在创建父级 Agent **之前**注册子级工具，追加到各自已有工具列表。以下代码在宿主的组装函数内执行，返回的主智能体可交给现有 ADK Runner。

```go
layoutTools := &layoutConfig.ToolsConfig.ToolsNodeConfig.Tools
*layoutTools = append(*layoutTools, adk.NewAgentTool(ctx, assembly))
layout, err := adk.NewChatModelAgent(ctx, layoutConfig)
if err != nil {
    return nil, err
}
primaryTools := &primaryConfig.ToolsConfig.ToolsNodeConfig.Tools
*primaryTools = append(*primaryTools, adk.NewAgentTool(ctx, layout))
return adk.NewChatModelAgent(ctx, primaryConfig)
```

父级通过已注册的子角色工具取得结果，再核对位号、版本与证据。按本轮任务注册其他角色。若采用扣子等工作流宿主，将同样的任务输入绑定到实际执行子智能体的节点，并把子运行输出映射回父节点。以该部署的节点、运行记录和返回字段确认支持的层级。[Eino AgentTool 实现](https://github.com/cloudwego/eino/blob/4a4b7186693d9805539c7f0c36db7d03a3485c6a/adk/agent_tool.go) · [嵌套调用测试](https://github.com/cloudwego/eino/blob/4a4b7186693d9805539c7f0c36db7d03a3485c6a/adk/agent_tool_test.go)

## 其他宿主及验收

在 Codex 等提供原生子智能体的宿主中，使用当次可用的创建、等待和收取结果工具。仅允许一级时由主智能体分派并转交依赖结果。没有委派工具或可执行的子工作流时，由当前智能体按适用角色完成检查，交付记录标为单智能体执行。

验证多级协作可使用一份只读板卡快照。检查“主智能体 → 布局 → 装配”两次调用各有真实返回，布局负责人用同一版本核对装配结果，主智能体最终列出具体端点、机械限制和未验证项。分别记录宿主及版本、实际调用层级与结果来源。模型回复中的角色名称、后台启动回执或静态工具注册只能证明各自对应的步骤。
