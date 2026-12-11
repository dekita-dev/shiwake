#!/usr/bin/env python3
"""
Data Audit Script for JobRadar Demo Issue #3

Scans a directory for data files (CSV/JSON/Parquet) and generates an audit report.
"""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False

try:
    import polars as pl
    HAS_POLARS = True
except ImportError:
    HAS_POLARS = False


def scan_data_files(input_dir: Path) -> List[Path]:
    """Scan directory for supported data files."""
    extensions = {'.csv', '.json', '.parquet', '.pq'}
    files = []
    for ext in extensions:
        files.extend(input_dir.rglob(f'*{ext}'))
    return sorted(files)


def audit_csv(file_path: Path, chunk_size: int = 10000) -> Dict[str, Any]:
    """Audit a CSV file."""
    result = {"file": str(file_path), "format": "csv", "issues": []}
    
    if HAS_PANDAS:
        try:
            # Read in chunks for large files
            chunks = pd.read_csv(file_path, chunksize=chunk_size)
            total_rows = 0
            all_columns = None
            dtypes = None
            missing_counts = {}
            duplicate_count = 0
            
            for chunk in chunks:
                if all_columns is None:
                    all_columns = list(chunk.columns)
                    dtypes = chunk.dtypes.to_dict()
                total_rows += len(chunk)
                for col in chunk.columns:
                    missing = chunk[col].isna().sum()
                    missing_counts[col] = missing_counts.get(col, 0) + missing
                duplicate_count += chunk.duplicated().sum()
            
            result.update({
                "rows": total_rows,
                "columns": all_columns,
                "dtypes": {k: str(v) for k, v in dtypes.items()},
                "missing_values": missing_counts,
                "duplicate_rows": int(duplicate_count),
            })
        except Exception as e:
            result["issues"].append(f"Pandas read error: {e}")
    else:
        # Fallback: basic CSV inspection
        import csv
        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if header:
                result["columns"] = header
                row_count = sum(1 for _ in reader)
                result["rows"] = row_count
            result["issues"].append("pandas not available - limited audit")
    
    return result


def audit_json(file_path: Path) -> Dict[str, Any]:
    """Audit a JSON file."""
    result = {"file": str(file_path), "format": "json", "issues": []}
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if isinstance(data, list):
            result["rows"] = len(data)
            if data and isinstance(data[0], dict):
                result["columns"] = list(data[0].keys())
                # Check missing values
                missing = {}
                for col in result["columns"]:
                    missing[col] = sum(1 for row in data if col not in row or row[col] is None)
                result["missing_values"] = missing
        elif isinstance(data, dict):
            result["keys"] = list(data.keys())
            result["rows"] = 1
        else:
            result["issues"].append("JSON root is not list or dict")
    except Exception as e:
        result["issues"].append(f"JSON parse error: {e}")
    
    return result


def audit_parquet(file_path: Path) -> Dict[str, Any]:
    """Audit a Parquet file."""
    result = {"file": str(file_path), "format": "parquet", "issues": []}
    
    if HAS_PANDAS:
        try:
            df = pd.read_parquet(file_path)
            result.update({
                "rows": len(df),
                "columns": list(df.columns),
                "dtypes": df.dtypes.to_dict(),
                "missing_values": df.isna().sum().to_dict(),
                "duplicate_rows": int(df.duplicated().sum()),
            })
        except Exception as e:
            result["issues"].append(f"Parquet read error: {e}")
    elif HAS_POLARS:
        try:
            df = pl.read_parquet(file_path)
            result.update({
                "rows": len(df),
                "columns": df.columns,
                "dtypes": {k: str(v) for k, v in zip(df.columns, df.dtypes)},
                "missing_values": df.null_count().to_dict(),
                "duplicate_rows": int(df.is_duplicated().sum()),
            })
        except Exception as e:
            result["issues"].append(f"Polars read error: {e}")
    else:
        result["issues"].append("pandas/polars not available - cannot read parquet")
    
    return result


def audit_file(file_path: Path, chunk_size: int = 10000) -> Dict[str, Any]:
    """Dispatch to appropriate auditor based on extension."""
    suffix = file_path.suffix.lower()
    if suffix == '.csv':
        return audit_csv(file_path, chunk_size)
    elif suffix == '.json':
        return audit_json(file_path)
    elif suffix in ('.parquet', '.pq'):
        return audit_parquet(file_path)
    else:
        return {"file": str(file_path), "format": "unknown", "issues": [f"Unsupported format: {suffix}"]}


def generate_report(audits: List[Dict[str, Any]], output_path: Path) -> None:
    """Generate Markdown audit report."""
    lines = ["# Data Audit Report", "", f"Generated: {__import__('datetime').datetime.now().isoformat()}", ""]
    
    # Summary table
    lines.append("## File Inventory")
    lines.append("")
    lines.append("| File | Format | Rows | Columns | Missing Values | Duplicates | Issues |")
    lines.append("|------|--------|------|---------|----------------|------------|--------|")
    
    total_rows = 0
    total_files = len(audits)
    files_with_issues = 0
    
    for audit in audits:
        file_name = Path(audit['file']).name
        fmt = audit['format']
        rows = audit.get('rows', 'N/A')
        cols = len(audit.get('columns', [])) if audit.get('columns') else 'N/A'
        missing = sum(audit.get('missing_values', {}).values()) if audit.get('missing_values') else 'N/A'
        dupes = audit.get('duplicate_rows', 'N/A')
        issues = len(audit.get('issues', []))
        
        if issues > 0:
            files_with_issues += 1
        
        total_rows += rows if isinstance(rows, int) else 0
        
        issue_str = "; ".join(audit.get('issues', [])) if audit.get('issues') else "—"
        lines.append(f"| {file_name} | {fmt} | {rows} | {cols} | {missing} | {dupes} | {issue_str} |")
    
    lines.append("")
    lines.append("## Summary Statistics")
    lines.append("")
    lines.append(f"- **Total files audited**: {total_files}")
    lines.append(f"- **Total rows**: {total_rows:,}")
    lines.append(f"- **Files with issues**: {files_with_issues}")
    lines.append("")
    
    # Per-file details
    lines.append("## Detailed Findings")
    lines.append("")
    for audit in audits:
        file_name = Path(audit['file']).name
        lines.append(f"### {file_name}")
        lines.append("")
        
        if audit.get('issues'):
            lines.append("**Issues:**")
            for issue in audit['issues']:
                lines.append(f"- {issue}")
            lines.append("")
        
        if audit.get('missing_values'):
            lines.append("**Missing values per column:**")
            for col, count in audit['missing_values'].items():
                if count > 0:
                    lines.append(f"- {col}: {count}")
            lines.append("")
        
        if audit.get('duplicate_rows', 0) > 0:
            lines.append(f"**Duplicate rows**: {audit['duplicate_rows']}")
            lines.append("")
    
    output_path.write_text("\n".join(lines), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description="Audit data files in a directory")
    parser.add_argument("--input-dir", "-i", required=True, help="Input directory to scan")
    parser.add_argument("--output-report", "-o", required=True, help="Output Markdown report path")
    parser.add_argument("--format", choices=['markdown'], default='markdown', help="Output format")
    parser.add_argument("--chunk-size", type=int, default=10000, help="Chunk size for large CSV files")
    args = parser.parse_args()
    
    input_dir = Path(args.input_dir)
    output_path = Path(args.output_report)
    
    if not input_dir.exists() or not input_dir.is_dir():
        print(f"Error: Input directory not found: {input_dir}", file=sys.stderr)
        sys.exit(1)
    
    files = scan_data_files(input_dir)
    if not files:
        print(f"No supported data files found in {input_dir}")
        sys.exit(0)
    
    print(f"Found {len(files)} data file(s) to audit...")
    
    audits = []
    for f in files:
        print(f"  Auditing: {f.name}")
        audit = audit_file(f, args.chunk_size)
        audits.append(audit)
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    generate_report(audits, output_path)
    
    print(f"Audit complete. Report written to: {output_path}")


if __name__ == "__main__":
    main()