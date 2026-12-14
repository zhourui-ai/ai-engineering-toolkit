# AI Engineering Toolkit

> 面向 **AI Native 全栈开发 / AI Agent 工程 / 技术型 FDE 交付** 的一线工程工具集（所有脚本均已完成隐私与凭据脱敏）。
>
> 🌐 **交互式 3D 个人作品集**：https://zhourui-ai.github.io

## 模块一览

| 模块目录 | 解决的核心工程问题 | 核心技术 |
|---|---|---|
| [`content-guardrail/`](./content-guardrail) | AI 内容输出三态事实合规护栏与发布前 Hook 拦截 | Python · 全半角归一化 · 裸数字防伪 |
| [`geo-eval-pipeline/`](./geo-eval-pipeline) | 4 大 AI 搜索平台 × 25 题 GEO 收录短板自动化诊断与 JSONL 断点续跑 | Python · JSONL Checkpoint · Coverage Matrix |
| [`video-verify-kit/`](./video-verify-kit) | 程序化视频剪辑 5 命令 CLI、FFmpeg 黑帧/响度门禁、JSON-RPC 2.0 MCP 冒烟与 HTTP 206 预览 | Python · Node.js · FFmpeg · JSON-RPC 2.0 · HTTP 206 |
| [`b2b-lead-scorer/`](./b2b-lead-scorer) | B2B 客户四维 100 分意向打分模型、外包剔除与 `auto_send: false` 人工审批 | Python (573 行) · 30/25/30/15 打分模型 · HITL |
| [`wechat-local-summary/`](./wechat-local-summary) | `127.0.0.1` 回环隔离、零日志落盘与显式 `consent === true` 门控的本地 AI 纪要服务 | Python `ThreadingHTTPServer` · Local-First Privacy |
| [`multi-agent-sop-patterns/`](./multi-agent-sop-patterns) | 三阶段多 Agent 结构化 Hand-off JSON 与 MCP 限流降级边界披露协议 | Multi-Agent · Hand-off JSON · Graceful Degradation |

## 相关仓库
- **个人作品集源码**：[`zhourui-ai.github.io`](https://github.com/zhourui-ai/zhourui-ai.github.io)
- **Java 全栈系统**：[`smart-farm-platform`](https://github.com/zhourui-ai/smart-farm-platform)（Spring Boot 3.5 + Vue3 + DeepSeek）
- **Claude 视觉 MCP Server**：[`claude-zhipu-vision`](https://github.com/zhourui-ai/claude-zhipu-vision)
