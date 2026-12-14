# Content Guardrail · AI 输出三态事实合规护栏

195 行 Python 规则引擎 + 发布前 Hook 门禁，用于拦截大模型生成内容中的绝对化禁用词、高危安全声明与无公开出处的裸数字。

## 核心特性
- **三态基准库**：`verified`（已核实标准口径）/ `pending`（待核实告警）/ `forbidden`（硬拦截）
- **文本归一化**：全半角数字/符号转换、空白清理、小写归一化与关键词最小长度阈值（≥3 字符）
- **裸数字防伪启发式**：命中关键百分比/指标但缺少公开报道来源即强制告警
- **多通道输入**：支持 `.md` / `.docx`（段落 + 表格双通道） / `--stdin` 与 `--json` 机器可读输出

## 快速运行
```bash
cp references/facts.example.json references/facts.json
echo "实现100％零幻觉，耗时缩短75%" | python scripts/check_compliance.py --stdin --json
```

## 已知局限（诚实披露）
- 当前为规则子串匹配，对否定语境（如“并非 100% 零幻觉”）存在误报；语义级判断需引入轻量判别模型或向量相似度。
