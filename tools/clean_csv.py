#!/usr/bin/env python3
"""
CSV Data Cleaning Script for JobRadar Test Issue #1

Reads CSV from data/input.csv, cleans it, and writes to data/output.csv
"""
import argparse
import csv
import sys
from pathlib import Path


def standardize_column_name(name: str) -> str:
    """Convert column name to lowercase snake_case."""
    import re
    name = re.sub(r'[^\w]+', '_', name.strip())
    name = name.strip('_')
    return name.lower()


def clean_csv(input_path: Path, output_path: Path) -> dict:
    stats = {
        "rows_read": 0,
        "rows_after_dedup": 0,
        "rows_after_dropna": 0,
        "columns_renamed": 0,
    }
    
    with open(input_path, 'r', newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        original_fields = reader.fieldnames or []
        rows = list(reader)
    
    stats["rows_read"] = len(rows)
    
    new_fields = [standardize_column_name(f) for f in original_fields]
    stats["columns_renamed"] = sum(1 for o, n in zip(original_fields, new_fields) if o != n)
    
    renamed_rows = []
    for row in rows:
        new_row = {new_fields[i]: row[original_fields[i]] for i in range(len(original_fields))}
        renamed_rows.append(new_row)
    
    seen = set()
    deduped_rows = []
    for row in renamed_rows:
        row_tuple = tuple(sorted(row.items()))
        if row_tuple not in seen:
            seen.add(row_tuple)
            deduped_rows.append(row)
    
    stats["rows_after_dedup"] = len(deduped_rows)
    
    cleaned_rows = [
        row for row in deduped_rows
        if all(v is not None and v != '' for v in row.values())
    ]
    
    stats["rows_after_dropna"] = len(cleaned_rows)
    
    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        if cleaned_rows:
            writer = csv.DictWriter(f, fieldnames=new_fields)
            writer.writeheader()
            writer.writerows(cleaned_rows)
        else:
            writer = csv.DictWriter(f, fieldnames=new_fields)
            writer.writeheader()
    
    return stats


def main():
    parser = argparse.ArgumentParser(description="Clean CSV data")
    parser.add_argument("--input", "-i", default="data/input.csv", help="Input CSV file path")
    parser.add_argument("--output", "-o", default="data/output.csv", help="Output CSV file path")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done")
    args = parser.parse_args()
    
    input_path = Path(args.input)
    output_path = Path(args.output)
    
    if not input_path.exists():
        print(f"Error: Input file not found: {input_path}", file=sys.stderr)
        sys.exit(1)
    
    if args.dry_run:
        print(f"Would read: {input_path}")
        print(f"Would write: {output_path}")
        return
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    stats = clean_csv(input_path, output_path)
    
    print("CSV Cleaning Complete")
    print(f"  Rows read:          {stats['rows_read']}")
    print(f"  After deduplication: {stats['rows_after_dedup']}")
    print(f"  After dropping NaN:  {stats['rows_after_dropna']}")
    print(f"  Columns renamed:     {stats['columns_renamed']}")
    print(f"  Output written to:   {output_path}")


if __name__ == "__main__":
    main()