# WeChat Local Summary · 本地隐私门控 AI 客户纪要服务

面向高敏客户沟通复盘场景的本地 Web 审核与 AI 摘要工具，坚持 **Local-First + 显式授权（HITL）** 原则。

## 核心安全设计 (`app.py`)
- **严格回环隔离**：`ThreadingHTTPServer` 仅监听 `127.0.0.1:8765`，全响应附带 `Cache-Control: no-store`
- **零日志落盘**：覆写 `BaseHTTPRequestHandler.log_message()`，彻底杜绝聊天原文与 API Key 写入控制台/日志文件
- **显式布尔授权门控**：接口强校验 `consent === true`，未勾选授权直接拒绝向外部模型发送任何记录
- **边界防护**：8MB Payload 上限 + `[1, 2000]` 消息条数钳制，一键生成 7 维结构化客户纪要并强制缺失项标明「未知」不脑补

## 合规边界
- 仅用于本人授权的本地只读复盘与结构化整理，绝不涉及自动发送、加好友或协议模拟。
