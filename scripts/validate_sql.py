"""Execute SQL validation files with DuckDB.

Each file in ``sql/validation`` is executed against a fresh in-memory
DuckDB database. The script exits non-zero on the first SQL error.

Usage:
    python scripts/validate_sql.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATION_DIR = REPO_ROOT / "sql" / "validation"


def validate_file(path: Path) -> None:
    """Execute one SQL file and print a short result summary."""
    sql = path.read_text(encoding="utf-8").strip()
    if not sql:
        print(f"SKIP {path.name}: empty file")
        return

    conn = duckdb.connect()
    try:
        cursor = conn.execute(sql)
        if cursor.description is not None:
            rows = cursor.fetchall()
            print(f"OK {path.name}: {rows}")
        else:
            print(f"OK {path.name}")
    finally:
        conn.close()


def main() -> int:
    """Run all validation files, returning a process exit code."""
    files = sorted(VALIDATION_DIR.glob("*.sql"))
    if not files:
        print(f"No SQL validation files found in {VALIDATION_DIR}")
        return 0

    for path in files:
        validate_file(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
