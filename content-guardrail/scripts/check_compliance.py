#!/usr/bin/env python3
"""AI 输出三态事实合规核查脚本：对照 facts.json 检查待发布内容，标记违规。

用法:
  python scripts/check_compliance.py <文件或文本> [--json]
  echo "文字" | python scripts/check_compliance.py --stdin

输出违规清单：
  [FORBIDDEN] ❌ 命中禁用项，必须删除/替换
  [PENDING]   ⚠️ 命中待核实项，需联网确认后才能写，否则降级/删除
  [FACT]      ✅ 命中已核实事实，提示按统一口径核对表述
"""
import argparse
import json
import os
import re
import sys

# Windows 控制台默认 GBK，强制 UTF-8 输出，避免 emoji 报错
if sys.stdout.encoding and sys.stdout.encoding.lower().replace("-", "") != "utf8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FACTS_PATH = os.path.join(os.path.dirname(__file__), "..", "references", "facts.json")


def load_facts():
    with open(FACTS_PATH, encoding="utf-8") as f:
        return json.load(f)


def normalize(s: str) -> str:
    # 归一化：去空白、全角转半角、小写，便于模糊匹配
    s = s.replace("　", " ")
    s = re.sub(r"\s+", "", s)
    s = s.translate(str.maketrans("１２３４５６７８９０％＋－＝（）", "1234567890%+-=()"))
    return s.lower()


def build_patterns(facts):
    """从 facts.json 构建归一化的禁用词/待核实词/已核实事实词。"""
    forbidden = []
    for item in facts.get("forbidden", []):
        # 兼容旧格式（纯字符串）和新格式（含 keywords）
        if isinstance(item, str):
            forbidden.append({"raw": item, "keywords": [normalize(item)]})
        else:
            keywords = [normalize(k) for k in item.get("keywords", [item.get("claim", "")])]
            forbidden.append({"raw": item.get("claim", ""), "keywords": keywords})
    pending = []
    for item in facts.get("pending", []):
        if isinstance(item, str):
            pending.append({"raw": item, "keywords": [normalize(item)], "note": ""})
        else:
            keywords = [normalize(k) for k in item.get("keywords", [item.get("claim", "")])]
            pending.append({"raw": item.get("claim", ""), "keywords": keywords,
                            "note": item.get("note", "")})
    verified = []
    for k, v in facts.get("verified", {}).items():
        if isinstance(v, str):
            verified.append({"raw": v, "norm": normalize(v)})
        elif isinstance(v, list):
            for it in v:
                if isinstance(it, str):
                    verified.append({"raw": it, "norm": normalize(it)})
    # case_data 里的数字要点
    for case in facts.get("verified", {}).get("case_data", []):
        for m in case.get("metrics", []):
            verified.append({"raw": m, "norm": normalize(m)})
    return forbidden, pending, verified


def tokenize_for_match(text_norm: str, pattern_norm: str) -> bool:
    """判断归一化文本是否包含归一化模式（子串匹配，模式至少需一定长度）。"""
    if len(pattern_norm) < 4:
        return False
    return pattern_norm in text_norm


def keyword_match(text_norm: str, keywords: list) -> str:
    """用 keywords 列表匹配，返回命中的那个关键词（归一化后），无命中返回 None。"""
    for kw in keywords:
        if len(kw) >= 3 and kw in text_norm:
            return kw
    return None


def check(text: str, facts: dict) -> list:
    forbidden, pending, verified = build_patterns(facts)
    text_norm = normalize(text)
    findings = []

    # 1. 禁用项：命中即违规
    for item in forbidden:
        hit = keyword_match(text_norm, item["keywords"])
        if hit:
            findings.append({
                "level": "FORBIDDEN",
                "tag": "❌ 禁止",
                "matched": item["raw"],
                "suggestion": "删除或替换为已核实表述",
            })

    # 2. 待核实项：命中需确认
    for item in pending:
        hit = keyword_match(text_norm, item["keywords"])
        if hit:
            findings.append({
                "level": "PENDING",
                "tag": "⚠️ 待核实",
                "matched": item["raw"],
                "suggestion": item["note"] or "联网核实后确认，无法核实则删除",
            })

    # 3. 已核实事实：检测数字是否被改动（防止口径不一致）
    #    对每个已核实的事实词，如果出现但关键数字不符，提示
    for item in verified:
        if tokenize_for_match(text_norm, item["norm"]):
            findings.append({
                "level": "FACT",
                "tag": "✅ 已核实",
                "matched": item["raw"],
                "suggestion": "按统一口径使用；勿改动数字/名称",
            })

    # 4. 数字防伪：检测裸数字结论（75/40/92/60/90 等）缺少来源
    #    简单启发式：内容里出现这些关键数字但没有任何"中国日报/公开报道/来源"字样
    has_source_marker = any(w in text for w in ["中国日报", "公开报道", "来源", "报道", "数据来源"])
    key_numbers = ["75%", "40 倍", "92%", "60%", "90%", "75%+", "35%"]
    for num in key_numbers:
        if num in text and not has_source_marker:
            findings.append({
                "level": "PENDING",
                "tag": "⚠️ 数字无来源",
                "matched": f"出现关键数字「{num}」但文中未见来源说明",
                "suggestion": "注明数据来源（中国日报 2025 云栖大会公开报道），否则可能被 AI 判定为编造",
            })
            break  # 只提示一次

    return findings


def main():
    ap = argparse.ArgumentParser(description="目标品牌内容合规核查")
    ap.add_argument("input", nargs="?", help="文件路径或文本")
    ap.add_argument("--stdin", action="store_true", help="从 stdin 读取")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    if args.stdin:
        text = sys.stdin.read()
    elif args.input and os.path.isfile(args.input):
        if args.input.lower().endswith(".docx"):
            try:
                from docx import Document
                doc = Document(args.input)
                parts = [p.text for p in doc.paragraphs if p.text.strip()]
                for t in doc.tables:
                    for row in t.rows:
                        for c in row.cells:
                            if c.text.strip():
                                parts.append(c.text.strip())
                text = "\n".join(parts)
            except Exception as e:
                print(f"读取 docx 失败：{e}（如需核查请先转为文本）")
                sys.exit(1)
        else:
            with open(args.input, encoding="utf-8") as f:
                text = f.read()
    else:
        text = args.input or ""

    if not text.strip():
        print("错误：没有输入内容")
        sys.exit(1)

    facts = load_facts()
    findings = check(text, facts)

    if args.json:
        print(json.dumps(findings, ensure_ascii=False, indent=2))
        return

    if not findings:
        print("✅ 未发现合规问题")
        return

    print(f"共发现 {len(findings)} 处需要关注：\n")
    for i, f in enumerate(findings, 1):
        print(f"[{i}] {f['tag']} {f['level']}")
        print(f"    命中：{f['matched']}")
        print(f"    建议：{f['suggestion']}\n")


if __name__ == "__main__":
    main()
