# Multi-Agent SOP & MCP Fallback Patterns · 多 Agent 协同与降级协议

沉淀自一线企业咨询多 Agent 套件交付实践的编排范式（已完全脱敏，不含客户数据与凭据）：

- **三阶段解耦编排**：`Phase 1 并行资料提取 → Hand-off JSON 交接包 → Phase 2 串行深度分析 → Phase 3 多格式交付总成`
- **结构化交接包 (`handoff-schema.example.json`)**：用已核验事实 + 证据索引替代原始长文本拼接，显著降低多轮幻觉漂移
- **MCP 限流降级协议**：当外部企业数据 MCP 触发限流或不可用时，自动降级为「仅用客户上传材料」模式，并在交付物首页强制触发显式边界披露（`boundary_disclosure`），拒绝编造数据或中断主任务
