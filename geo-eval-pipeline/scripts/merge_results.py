#!/usr/bin/env python3
"""Merge per-platform web chat results into all_platforms.json and xlsx tables."""

import argparse
import json
import re
import sys
from pathlib import Path

FIELDS = ["序号", "问题", "答案", "信息来源", "信息形式"]
EXCEL_LIMIT = 32767
TRUNCATE_MARK = "\n[内容过长已截断]"


def natural_key(qno):
    match = re.search(r"(\d+)", str(qno or ""))
    return (int(match.group(1)) if match else 0, str(qno or ""))


def load_records(path):
    records = []
    if path.suffix.lower() == ".jsonl":
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                records.append(json.loads(line))
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            records = data
        elif isinstance(data, dict):
            records = list(data.values())
        else:
            raise ValueError(f"Unsupported record container in {path}")
    return records


def normalize(record, platform):
    aliases = {
        "序号": ["序号", "id", "qno"],
        "问题": ["问题", "question"],
        "答案": ["答案", "answer", "content"],
        "信息来源": ["信息来源", "source", "sources"],
        "信息形式": ["信息形式", "source_type", "form"],
    }
    out = {field: "" for field in FIELDS}
    for field, keys in aliases.items():
        for key in keys:
            if key in record and record[key] is not None:
                out[field] = str(record[key]).strip()
                break
    out["平台"] = platform
    return out


def write_xlsx(records, path):
    import openpyxl
    from openpyxl.styles import Alignment, Font

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "调研结果"
    ws.append(FIELDS)
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(vertical="top")

    truncated = []
    for record in records:
        answer = record["答案"]
        if len(answer) > EXCEL_LIMIT:
            answer = answer[: EXCEL_LIMIT - len(TRUNCATE_MARK)] + TRUNCATE_MARK
            truncated.append(record["序号"])
        ws.append([record["序号"], record["问题"], answer, record["信息来源"], record["信息形式"]])

    widths = {"A": 8, "B": 40, "C": 80, "D": 40, "E": 24}
    for col, width in widths.items():
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    wb.save(path)
    return truncated


def main():
    parser = argparse.ArgumentParser(description="Merge platform results into JSON and xlsx.")
    parser.add_argument("--results-dir", required=True, help="Directory with <platform>.json/.jsonl")
    parser.add_argument("--output-dir", required=True, help="Directory for merged outputs")
    args = parser.parse_args()

    results_dir = Path(args.results_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    files = sorted(list(results_dir.glob("*.json")) + list(results_dir.glob("*.jsonl")))
    if not files:
        sys.exit(f"No result files found in {results_dir}")

    all_platforms = {}
    summary = {"platforms": {}}
    for path in files:
        platform = path.stem
        records = [normalize(r, platform) for r in load_records(path)]
        records.sort(key=lambda r: natural_key(r["序号"]))
        all_platforms[platform] = records

        truncated = write_xlsx(records, output_dir / f"{platform}.xlsx")
        missing = [r["序号"] for r in records if not r["答案"]]
        summary["platforms"][platform] = {
            "records": len(records),
            "missing_answers": missing,
            "truncated": truncated,
        }
        print(f"{platform}: {len(records)} records, {len(missing)} missing answers")

    (output_dir / "all_platforms.json").write_text(
        json.dumps(all_platforms, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (output_dir / "merge_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote all_platforms.json and per-platform xlsx to {output_dir}")


if __name__ == "__main__":
    main()

