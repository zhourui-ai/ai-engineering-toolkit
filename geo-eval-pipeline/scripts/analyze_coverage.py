#!/usr/bin/env python3
"""Analyze brand mentions across platform answers."""

import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_BRANDS = ["TargetBrand", "Liyu", "APilot"]
FIELD_MAP = {"answer": "答案", "source": "信息来源"}


def natural_key(qno):
    match = re.search(r"(\d+)", str(qno or ""))
    return (int(match.group(1)) if match else 0, str(qno or ""))


def contains_any(text, terms):
    if not text:
        return False
    lowered = text.lower()
    return any(term.lower() in lowered for term in terms)


def find_record(records, qno):
    for record in records:
        if str(record.get("序号", "")).strip() == str(qno).strip():
            return record
    return None


def main():
    parser = argparse.ArgumentParser(description="Analyze brand coverage across platforms.")
    parser.add_argument("--input", required=True, help="Path to all_platforms.json")
    parser.add_argument("--output-dir", required=True, help="Directory for coverage outputs")
    parser.add_argument("--brand", action="append", default=DEFAULT_BRANDS,
                        help="Brand term; repeatable. Defaults: TargetBrand, Liyu, APilot")
    parser.add_argument("--fields", default="answer,source",
                        help="Comma-separated fields to search: answer, source")
    args = parser.parse_args()

    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        sys.exit("Input JSON must map platform names to record lists")

    fields = [f.strip() for f in args.fields.split(",") if f.strip()]
    for field in fields:
        if field not in FIELD_MAP:
            sys.exit(f"Unknown field: {field}")

    platforms = list(data.keys())
    all_qnos = sorted(
        {str(r.get("序号", "")).strip() for records in data.values() for r in records if r.get("序号")},
        key=natural_key,
    )

    matrix = []
    for qno in all_qnos:
        row = {"序号": qno, "问题": ""}
        matched_any = False
        for platform in platforms:
            record = find_record(data[platform], qno)
            matched = False
            detail = {}
            if record:
                row["问题"] = row["问题"] or str(record.get("问题", "")).strip()
                for field in fields:
                    column = FIELD_MAP[field]
                    hit = contains_any(record.get(column, ""), args.brand)
                    detail[field] = hit
                    matched = matched or hit
            row[platform] = matched
            row[platform + "_明细"] = detail
            matched_any = matched_any or matched
        row["任意平台"] = matched_any
        matrix.append(row)

    per_platform = {}
    for platform in platforms:
        rows = [r for r in matrix if platform in r]
        mentioned = [r["序号"] for r in rows if r[platform]]
        per_platform[platform] = {
            "总题数": len(rows),
            "提及品牌": len(mentioned),
            "覆盖率": round(len(mentioned) / len(rows), 4) if rows else 0.0,
            "出现题目": mentioned,
            "未出现题目": [r["序号"] for r in rows if not r[platform]],
        }

    any_mentioned = [r["序号"] for r in matrix if r["任意平台"]]
    overall = {
        "总题数": len(matrix),
        "至少一个平台提及": len(any_mentioned),
        "覆盖率": round(len(any_mentioned) / len(matrix), 4) if matrix else 0.0,
        "出现题目": any_mentioned,
        "未出现题目": [r["序号"] for r in matrix if not r["任意平台"]],
    }

    report = {
        "品牌词": args.brand,
        "检索字段": fields,
        "平台": per_platform,
        "整体": overall,
        "逐题矩阵": matrix,
    }

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "coverage_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    lines = ["# 品牌覆盖率分析", ""]
    lines.append("品牌词：" + "、".join(args.brand))
    lines.append("检索字段：" + "、".join(fields) + "\n")
    lines.append("## 平台覆盖率")
    lines.append("| 平台 | 总题数 | 提及品牌 | 覆盖率 |")
    lines.append("| --- | ---: | ---: | ---: |")
    for platform in platforms:
        p = per_platform[platform]
        lines.append(f"| {platform} | {p['总题数']} | {p['提及品牌']} | {p['覆盖率'] * 100:.1f}% |")
    o = overall
    lines.append(f"| 整体（任一平台提及） | {o['总题数']} | {o['至少一个平台提及']} | {o['覆盖率'] * 100:.1f}% |")
    lines.append("")
    lines.append("## 逐题矩阵")
    lines.append("| 序号 | 问题 | " + " | ".join(platforms) + " | 任一平台 |")
    lines.append("| --- | --- | " + " | ".join(["---"] * len(platforms)) + " | --- |")
    for row in matrix:
        qtext = row["问题"] if len(row["问题"]) <= 40 else row["问题"][:40] + "…"
        cells = [str(row["序号"]), qtext]
        cells.extend("有" if row[p] else "无" for p in platforms)
        cells.append("有" if row["任意平台"] else "无")
        lines.append("| " + " | ".join(cells) + " |")
    (output_dir / "coverage_report.md").write_text("\n".join(lines), encoding="utf-8")

    write_matrix_xlsx(matrix, platforms, output_dir / "coverage_matrix.xlsx")
    for platform in platforms:
        p = per_platform[platform]
        print(f"{platform}: {p['提及品牌']}/{p['总题数']} ({p['覆盖率'] * 100:.1f}%)")
    print(f"整体: {o['至少一个平台提及']}/{o['总题数']} ({o['覆盖率'] * 100:.1f}%)")
    print(f"Wrote coverage outputs to {output_dir}")


def write_matrix_xlsx(matrix, platforms, path):
    import openpyxl
    from openpyxl.styles import Alignment, Font

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "逐题覆盖"
    headers = ["序号", "问题"] + platforms + ["任意平台"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in matrix:
        ws.append([row["序号"], row["问题"]] + ["有" if row[p] else "无" for p in platforms] + ["有" if row["任意平台"] else "无"])
    ws.column_dimensions["A"].width = 8
    ws.column_dimensions["B"].width = 60
    for col in "CDEFGH":
        ws.column_dimensions[col].width = 10
    for row in ws.iter_rows(min_row=2):
        row[1].alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "C2"
    wb.save(path)


if __name__ == "__main__":
    main()

