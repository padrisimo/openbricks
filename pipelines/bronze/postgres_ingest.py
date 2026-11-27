"""Incremental PostgreSQL -> Bronze Delta ingestion.

Reads rows from a read-only PostgreSQL source using an ``updated_at``
watermark and appends them to a Delta Bronze table with metadata
columns. The watermark is derived from the Bronze table itself; a
deterministic ``_batch_id`` prevents duplicate writes on retries.

Run inside the JupyterLab container:
    python /home/jovyan/work/pipelines/bronze/postgres_ingest.py
"""

from __future__ import annotations

import hashlib
import logging
import os
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import pyarrow as pa
from deltalake import DeltaTable, write_deltalake
from deltalake.exceptions import TableNotFoundError

LOGGER = logging.getLogger("openbricks.postgres_ingest")
# timezone.utc keeps the module importable on the Python 3.9 host tooling (ADR 0003).
UTC = timezone.utc  # noqa: UP017
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

SOURCE_SCHEMA = pa.schema(
    [
        pa.field("id", pa.int64()),
        pa.field("customer_id", pa.int64()),
        pa.field("amount", pa.decimal128(12, 2)),
        pa.field("status", pa.string()),
        pa.field("updated_at", pa.timestamp("us", tz="UTC")),
    ]
)
BRONZE_SCHEMA = pa.schema(
    list(SOURCE_SCHEMA)
    + [
        pa.field("_ingested_at", pa.timestamp("us", tz="UTC")),
        pa.field("_source", pa.string()),
        pa.field("_batch_id", pa.string()),
    ]
)


@dataclass(frozen=True)
class Settings:
    """Runtime configuration derived from environment variables."""

    table_uri: str
    source: str
    storage_options: dict[str, str]
    connection_params: dict[str, Any]
    source_table: str

    @classmethod
    def from_env(cls) -> Settings:
        bucket = os.environ.get("MINIO_BUCKET", "openbricks")
        bronze_base = os.environ.get("BRONZE_BASE_URI", f"s3://{bucket}/bronze")
        source_table = os.environ.get("POSTGRES_SOURCE_TABLE", "orders")
        dbname = os.environ.get("POSTGRES_SOURCE_DB", "openbricks_source")
        endpoint_url = os.environ.get("S3_ENDPOINT_URL", "http://minio:9000")
        return cls(
            table_uri=f"{bronze_base}/postgres/{source_table}",
            source=f"postgres/{dbname}.{source_table}",
            storage_options={
                "AWS_ACCESS_KEY_ID": os.environ["AWS_ACCESS_KEY_ID"],
                "AWS_SECRET_ACCESS_KEY": os.environ["AWS_SECRET_ACCESS_KEY"],
                "AWS_ENDPOINT_URL": endpoint_url,
                "AWS_REGION": os.environ.get("AWS_DEFAULT_REGION", "us-east-1"),
                "AWS_ALLOW_HTTP": "true",
                "AWS_S3_ALLOW_UNSAFE_RENAME": "true",
            },
            connection_params={
                "host": os.environ.get("POSTGRES_SOURCE_HOST", "postgres-source"),
                "port": int(os.environ.get("POSTGRES_SOURCE_PORT", "5432")),
                "dbname": dbname,
                "user": os.environ.get("POSTGRES_SOURCE_USER", "openbricks_ro"),
                "password": os.environ["POSTGRES_SOURCE_PASSWORD"],
                "connect_timeout": 5,
            },
            source_table=source_table,
        )


def read_watermark(
    table_uri: str,
    storage_options: dict[str, str],
) -> datetime | None:
    """Return the maximum ``updated_at`` already present in Bronze."""
    try:
        table = DeltaTable(table_uri, storage_options=storage_options)
    except TableNotFoundError:
        return None
    arrow = table.to_pyarrow_table(columns=["updated_at"])
    if arrow.num_rows == 0 or "updated_at" not in arrow.column_names:
        return None
    values = [value for value in arrow.column("updated_at").to_pylist() if value is not None]
    return max(values) if values else None


def make_batch_id(source: str, table_uri: str, rows: list[dict[str, Any]]) -> str:
    """Build a deterministic batch id from source, table and row keys."""
    latest = max(row["updated_at"] for row in rows)
    ids = ",".join(str(row["id"]) for row in sorted(rows, key=lambda row: row["id"]))
    payload = f"{source}|{table_uri}|{latest.isoformat()}|{len(rows)}|{ids}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def batch_exists(
    table_uri: str,
    batch_id: str,
    storage_options: dict[str, str],
) -> bool:
    """Return True if the batch id is already present in Bronze."""
    try:
        table = DeltaTable(table_uri, storage_options=storage_options)
    except TableNotFoundError:
        return False
    arrow = table.to_pyarrow_table(
        columns=["_batch_id"],
        filters=[("_batch_id", "=", batch_id)],
    )
    return arrow.num_rows > 0


def rows_to_arrow(
    rows: list[dict[str, Any]],
    source: str,
    batch_id: str,
    ingested_at: datetime,
) -> pa.Table:
    """Add Bronze metadata columns to the source rows."""
    enriched = [
        {
            **row,
            "_ingested_at": ingested_at,
            "_source": source,
            "_batch_id": batch_id,
        }
        for row in rows
    ]
    return pa.Table.from_pylist(enriched, schema=BRONZE_SCHEMA)


def write_bronze(
    rows: list[dict[str, Any]],
    table_uri: str,
    source: str,
    storage_options: dict[str, str],
    ingested_at: datetime | None = None,
) -> dict[str, Any]:
    """Append rows to Bronze, skipping a batch that was already written."""
    if not rows:
        return {"appended": 0, "batch_id": None, "skipped": False}
    ingested_at = ingested_at or datetime.now(UTC)
    batch_id = make_batch_id(source, table_uri, rows)
    if batch_exists(table_uri, batch_id, storage_options):
        LOGGER.info("batch already present, skipping: %s", batch_id)
        return {"appended": 0, "batch_id": batch_id, "skipped": True}
    table = rows_to_arrow(rows, source, batch_id, ingested_at)
    write_deltalake(table_uri, table, mode="append", storage_options=storage_options)
    return {"appended": len(rows), "batch_id": batch_id, "skipped": False}


def run_ingest(
    rows: Iterable[dict[str, Any]],
    table_uri: str,
    source: str,
    storage_options: dict[str, str],
) -> dict[str, Any]:
    """Filter rows by the Bronze watermark and write the new batch."""
    watermark = read_watermark(table_uri, storage_options)
    ordered = sorted(rows, key=lambda row: (row["updated_at"], row["id"]))
    new_rows = [row for row in ordered if watermark is None or row["updated_at"] > watermark]
    return write_bronze(new_rows, table_uri, source, storage_options)


def fetch_rows(
    connection_params: dict[str, Any],
    source_table: str,
    watermark: datetime | None,
) -> list[dict[str, Any]]:
    """Read rows newer than the watermark from PostgreSQL (SELECT only)."""
    import psycopg
    from psycopg import sql
    from psycopg.rows import dict_row

    query = sql.SQL(
        "SELECT id, customer_id, amount, status, updated_at "
        "FROM {} WHERE updated_at > %(watermark)s "
        "ORDER BY updated_at, id"
    ).format(sql.Identifier(source_table))
    watermark_value = watermark or EPOCH
    with psycopg.connect(**connection_params, row_factory=dict_row) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, {"watermark": watermark_value})
            return list(cursor.fetchall())


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    settings = Settings.from_env()
    watermark = read_watermark(settings.table_uri, settings.storage_options)
    rows = fetch_rows(settings.connection_params, settings.source_table, watermark)
    result = write_bronze(
        rows,
        settings.table_uri,
        settings.source,
        settings.storage_options,
    )
    LOGGER.info("ingest result: %s", result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
