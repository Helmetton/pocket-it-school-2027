"""Read the immutable Pocket workbook as typed rows."""

from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook


PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "data" / "raw" / "Копия IT School 2027 __ Case Task.xlsx"
PUBLISHED_SOURCE = PROJECT / "docs" / "downloads" / "pocket-submission.xlsx"
TRANSACTIONS = {"transaction", "duplicate_transaction"}


def load_case(source=None):
    if source is None:
        source = SOURCE if SOURCE.is_file() else PUBLISHED_SOURCE
    book = load_workbook(source, read_only=True, data_only=True)
    result = []
    try:
        for title in ("Data #1.a", "Data #1.b", "Data #1.c"):
            rows = book[title].values
            headers = next(rows)
            result.append([dict(zip(headers, values)) for values in rows if any(
                value is not None for value in values
            )])
    finally:
        book.close()
    return result


def group_rows(rows, field):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row[field]].append(row)
    return grouped
