"""Tests for the PostgreSQL -> Bronze ingestion pipeline."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from deltalake import DeltaTable

from pipelines.bronze.postgres_ingest import run_ingest, write_bronze

SOURCE = "postgres/openbricks_source.orders"
STORAGE_OPTIONS: dict[str, str] = {}
# timezone.utc keeps tests runnable on the Python 3.9 host tooling (see ADR 0003).
UTC = timezone.utc  # noqa: UP017


def _rows() -> list[dict[str, object]]:
    return [
        {
            "id": 1,
            "customer_id": 100,
            "amount": Decimal("10.50"),
            "status": "new",
            "updated_at": datetime(2026, 1, 1, 10, 0, tzinfo=UTC),
        },
        {
            "id": 2,
            "customer_id": 101,
            "amount": Decimal("20.00"),
            "status": "paid",
            "updated_at": datetime(2026, 1, 1, 11, 0, tzinfo=UTC),
        },
        {
            "id": 3,
            "customer_id": 102,
            "amount": Decimal("30.25"),
            "status": "shipped",
            "updated_at": datetime(2026, 1, 2, 9, 0, tzinfo=UTC),
        },
    ]


def _table_rows(table_uri: str) -> list[dict[str, object]]:
    return DeltaTable(table_uri).to_pyarrow_table().to_pylist()


def test_first_ingest_writes_rows_with_metadata(tmp_path: Path) -> None:
    table_uri = str(tmp_path / "bronze" / "orders")

    result = run_ingest(_rows(), table_uri, SOURCE, STORAGE_OPTIONS)

    assert result["appended"] == 3
    assert result["skipped"] is False
    rows = _table_rows(table_uri)
    assert sorted(row["id"] for row in rows) == [1, 2, 3]
    assert {row["_source"] for row in rows} == {SOURCE}
    assert {row["_batch_id"] for row in rows} == {result["batch_id"]}
    assert all(row["_ingested_at"] is not None for row in rows)


def test_second_run_without_new_rows_does_not_append(tmp_path: Path) -> None:
    table_uri = str(tmp_path / "bronze" / "orders")
    run_ingest(_rows(), table_uri, SOURCE, STORAGE_OPTIONS)

    result = run_ingest(_rows(), table_uri, SOURCE, STORAGE_OPTIONS)

    assert result["appended"] == 0
    assert result["skipped"] is False
    assert len(_table_rows(table_uri)) == 3


def test_same_batch_is_idempotent(tmp_path: Path) -> None:
    table_uri = str(tmp_path / "bronze" / "orders")
    first = write_bronze(_rows(), table_uri, SOURCE, STORAGE_OPTIONS)
    second = write_bronze(_rows(), table_uri, SOURCE, STORAGE_OPTIONS)

    assert first["appended"] == 3
    assert second["appended"] == 0
    assert second["skipped"] is True
    assert second["batch_id"] == first["batch_id"]
    assert len(_table_rows(table_uri)) == 3


def test_new_row_with_later_watermark_is_ingested(tmp_path: Path) -> None:
    table_uri = str(tmp_path / "bronze" / "orders")
    run_ingest(_rows(), table_uri, SOURCE, STORAGE_OPTIONS)
    rows = _rows()
    rows.append(
        {
            "id": 4,
            "customer_id": 103,
            "amount": Decimal("40.00"),
            "status": "new",
            "updated_at": datetime(2026, 1, 3, 12, 0, tzinfo=UTC),
        }
    )

    result = run_ingest(rows, table_uri, SOURCE, STORAGE_OPTIONS)

    assert result["appended"] == 1
    assert sorted(row["id"] for row in _table_rows(table_uri)) == [1, 2, 3, 4]
