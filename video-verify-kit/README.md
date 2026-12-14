# AI Video Pipeline & Verification Kit · 程序化视频剪辑与质检工具箱

将高频 AI 视频剪辑与 MG 动效工作流沉淀为标准化 CLI、自动化质检门禁、MCP 冒烟测试与本地流媒体预览服务。

## 包含组件
- **`scripts/video_tools.py`（5 命令 CLI）**：
  - `doctor`：自动探针检查 FFmpeg/ffprobe、Python 媒体依赖与 Remotion/HyperFrames 版本
  - `scaffold`：防覆盖脚手架 + Windows Junction 依赖复用
  - `transcribe`：调用本地 `faster-whisper`（CPU int8 + VAD）生成词级时间码 JSON / SRT
  - `asset`：带防 HTML 假响应拦截与 SHA256 校验的素材台账下载器
  - `verify`：自动化成片质量门禁——串行 `ffmpeg -xerror` 全解码 + `blackdetect` 黑帧检测 + `loudnorm` EBU R128 响度测算 + 12 帧接触表生成，异常直接非零退出拦截交付
- **`scripts/mcp_smoke.py`**：手写双线程 JSON-RPC 2.0 stdio 客户端，自动化完成 `initialize → tools/list → tools/call` 冒烟校验
- **`scripts/serve-preview.mjs`**：21 行原生 Node.js `127.0.0.1` HTTP 206 Partial Content 视频流预览服务（含 `fs.realpathSync` 路径穿越防护）
