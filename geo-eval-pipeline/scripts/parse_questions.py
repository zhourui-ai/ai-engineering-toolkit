#!/usr/bin/env python3
"""Parse survey questions from a docx/xlsx template into questions.json."""

import argparse
import json
import sys
from pathlib import Path


def find_header(rows, required=("序号", "问题")):
    for idx, row in enumerate(rows):
        cells = [str(c).strip() for c in row if c is not None]
        if all(any(req in cell for cell in cells) for req in required):
            return idx, cells
    return None, None


def rows_from_docx(path):
    from docx import Document

    doc = Document(str(path))
    for table in doc.tables:
        for row in table.rows:
            yield [cell.text for cell in row.cells]


def rows_from_xlsx(path):
    import openpyxl

    wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    try:
        ws = wb.worksheets[0]
        for row in ws.iter_rows(values_only=True):
            yield list(row)
    finally:
        wb.close()


def column_index(header, name):
    for i, cell in enumerate(header):
        if name in cell:
            return i
    return None


def main():
    parser = argparse.ArgumentParser(description="Parse survey questions to JSON.")
    parser.add_argument("--input", required=True, help="Path to .docx or .xlsx survey template")
    parser.add_argument("--output", required=True, help="Path to output questions.json")
    args = parser.parse_args()

    src = Path(args.input)
    if not src.exists():
        sys.exit(f"Input not found: {src}")

    if src.suffix.lower() == ".docx":
        rows = list(rows_from_docx(src))
    elif src.suffix.lower() in (".xlsx", ".xlsm"):
        rows = list(rows_from_xlsx(src))
    else:
        sys.exit("Unsupported input type; use .docx or .xlsx")

    header_idx, header = find_header(rows)
    if header_idx is None:
        sys.exit("Cannot find header row containing 序号 and 问题")

    qi = column_index(header, "问题")
    ni = column_index(header, "序号")
    questions = []
    for row in rows[header_idx + 1 :]:
        cells = [str(c).strip() if c is not None else "" for c in row]
        qno = cells[ni] if ni is not None and ni < len(cells) else ""
        qtext = cells[qi] if qi is not None and qi < len(cells) else ""
        if qno and qtext:
            questions.append({"序号": qno, "问题": qtext})

    if not questions:
        sys.exit("No questions found below the header row")

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(questions, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Parsed {len(questions)} questions -> {out}")


if __name__ == "__main__":
    main()

