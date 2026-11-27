"""Delta Lake smoke test against MinIO.

Creates a small Delta table in MinIO, appends rows, applies a MERGE,
reads a previous version (time travel), and queries the table with
DuckDB's delta extension.

Run inside the JupyterLab container:
    python /home/jovyan/work/pipelines/delta_smoke.py
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from urllib.parse import urlparse

import duckdb
import pyarrow as pa
from deltalake import DeltaTable, write_deltalake

LOGGER = logging.getLogger("openbricks.delta_smoke")


@dataclass(frozen=True)
class Settings:
    """Runtime configuration derived from environment variables."""

    table_uri: str
    s3_endpoint_url: str
    s3_endpoint_host: str
    s3_use_ssl: bool
    access_key: str
    secret_key: str
    region: str

    @classmethod
    def from_env(cls) -> Settings:
        bucket = os.environ.get("MINIO_BUCKET", "openbricks")
        table_uri = os.environ.get(
            "DELTA_TABLE_URI",
            f"s3://{bucket}/bronze/_smoke/delta_smoke",
        )
        endpoint_url = os.environ.get("S3_ENDPOINT_URL", "http://minio:9000")
        parsed = urlparse(endpoint_url)
        endpoint_host = parsed.netloc or parsed.path
        return cls(
            table_uri=table_uri,
            s3_endpoint_url=endpoint_url,
            s3_endpoint_host=endpoint_host,
            s3_use_ssl=parsed.scheme == "https",
            access_key=os.environ["AWS_ACCESS_KEY_ID"],
            secret_key=os.environ["AWS_SECRET_ACCESS_KEY"],
            region=os.environ.get("AWS_DEFAULT_REGION", "us-east-1"),
        )

    @property
    def storage_options(self) -> dict[str, str]:
        """Options for delta-rs S3 access."""
        return {
            "AWS_ACCESS_KEY_ID": self.access_key,
            "AWS_SECRET_ACCESS_KEY": self.secret_key,
            "AWS_ENDPOINT_URL": self.s3_endpoint_url,
            "AWS_REGION": self.region,
            "AWS_ALLOW_HTTP": "true",
            "AWS_S3_ALLOW_UNSAFE_RENAME": "true",
        }


def _sql_quote(value: str) -> str:
    return value.replace("'", "''")


def _initial_rows() -> pa.Table:
    return pa.Table.from_pylist(
        [
            {"id": 1, "name": "alpha"},
            {"id": 2, "name": "beta"},
            {"id": 3, "name": "gamma"},
        ]
    )


def _append_rows() -> pa.Table:
    return pa.Table.from_pylist(
        [
            {"id": 4, "name": "delta"},
            {"id": 5, "name": "epsilon"},
        ]
    )


def _merge_rows() -> pa.Table:
    return pa.Table.from_pylist(
        [
            {"id": 2, "name": "beta-updated"},
            {"id": 6, "name": "zeta"},
        ]
    )


def write_initial(settings: Settings) -> None:
    write_deltalake(
        settings.table_uri,
        _initial_rows(),
        mode="overwrite",
        storage_options=settings.storage_options,
    )
    LOGGER.info("initial table written: %s", settings.table_uri)


def append_rows(settings: Settings) -> None:
    write_deltalake(
        settings.table_uri,
        _append_rows(),
        mode="append",
        storage_options=settings.storage_options,
    )
    LOGGER.info("rows appended")


def merge_rows(settings: Settings) -> None:
    table = DeltaTable(settings.table_uri, storage_options=settings.storage_options)
    (
        table.merge(
            source=_merge_rows(),
            predicate="target.id = source.id",
            source_alias="source",
            target_alias="target",
        )
        .when_matched_update_all()
        .when_not_matched_insert_all()
        .execute()
    )
    LOGGER.info("merge applied")


def read_rows(settings: Settings, version: int | None = None) -> list[dict[str, object]]:
    table = DeltaTable(
        settings.table_uri,
        version=version,
        storage_options=settings.storage_options,
    )
    rows = table.to_pyarrow_table().to_pylist()
    return sorted(rows, key=lambda row: int(row["id"]))


def read_with_duckdb(settings: Settings) -> list[tuple[object, ...]]:
    connection = duckdb.connect()
    try:
        connection.execute("INSTALL delta; LOAD delta;")
        connection.execute(
            "CREATE SECRET ("
            "TYPE s3, "
            f"KEY_ID '{_sql_quote(settings.access_key)}', "
            f"SECRET '{_sql_quote(settings.secret_key)}', "
            f"REGION '{_sql_quote(settings.region)}', "
            f"ENDPOINT '{_sql_quote(settings.s3_endpoint_host)}', "
            f"USE_SSL {'true' if settings.s3_use_ssl else 'false'}, "
            "URL_STYLE 'path'"
            ")"
        )
        return connection.execute(
            f"SELECT id, name FROM delta_scan('{_sql_quote(settings.table_uri)}') ORDER BY id"
        ).fetchall()
    finally:
        connection.close()


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    settings = Settings.from_env()

    write_initial(settings)
    append_rows(settings)
    merge_rows(settings)

    latest = read_rows(settings)
    version_zero = read_rows(settings, version=0)
    history = DeltaTable(
        settings.table_uri,
        storage_options=settings.storage_options,
    ).history()
    duckdb_rows = read_with_duckdb(settings)

    LOGGER.info("latest rows: %s", latest)
    LOGGER.info("version 0 rows: %s", version_zero)
    LOGGER.info("history versions: %s", [entry["version"] for entry in history])
    LOGGER.info("duckdb delta_scan rows: %s", duckdb_rows)

    expected_ids = [1, 2, 3, 4, 5, 6]
    actual_ids = [int(row["id"]) for row in latest]
    if actual_ids != expected_ids:
        LOGGER.error("unexpected final ids: %s", actual_ids)
        return 1
    if [int(row["id"]) for row in version_zero] != [1, 2, 3]:
        LOGGER.error("time travel mismatch: %s", version_zero)
        return 1
    if [int(row[0]) for row in duckdb_rows] != expected_ids:
        LOGGER.error("duckdb delta_scan mismatch: %s", duckdb_rows)
        return 1

    LOGGER.info("delta smoke OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
