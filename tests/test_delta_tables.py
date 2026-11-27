"""Delta table tests using a local filesystem table."""

from __future__ import annotations

from pathlib import Path

import pyarrow as pa
import pytest
from deltalake import DeltaTable, write_deltalake
from deltalake.exceptions import SchemaMismatchError


def _initial_table() -> pa.Table:
    return pa.table({"id": [1, 2], "name": ["a", "b"]})


def _append_table() -> pa.Table:
    return pa.table({"id": [3], "name": ["c"]})


def _merge_table() -> pa.Table:
    return pa.table({"id": [2, 4], "name": ["b2", "d"]})


def test_delta_append_merge_time_travel(tmp_path: Path) -> None:
    table_path = str(tmp_path / "delta_table")
    write_deltalake(table_path, _initial_table(), mode="overwrite")
    write_deltalake(table_path, _append_table(), mode="append")

    table = DeltaTable(table_path)
    assert table.to_pyarrow_table().num_rows == 3

    table = DeltaTable(table_path)
    (
        table.merge(
            source=_merge_table(),
            predicate="target.id = source.id",
            source_alias="source",
            target_alias="target",
        )
        .when_matched_update_all()
        .when_not_matched_insert_all()
        .execute()
    )

    latest = DeltaTable(table_path).to_pyarrow_table().to_pylist()
    assert sorted(latest, key=lambda row: row["id"]) == [
        {"id": 1, "name": "a"},
        {"id": 2, "name": "b2"},
        {"id": 3, "name": "c"},
        {"id": 4, "name": "d"},
    ]

    version_zero = DeltaTable(table_path, version=0).to_pyarrow_table().to_pylist()
    assert sorted(version_zero, key=lambda row: row["id"]) == [
        {"id": 1, "name": "a"},
        {"id": 2, "name": "b"},
    ]

    versions = sorted(entry["version"] for entry in DeltaTable(table_path).history())
    assert versions == [0, 1, 2]


def test_delta_schema_mismatch_fails(tmp_path: Path) -> None:
    table_path = str(tmp_path / "delta_table")
    write_deltalake(table_path, _initial_table(), mode="overwrite")

    with pytest.raises(SchemaMismatchError):
        write_deltalake(
            table_path,
            pa.table({"id": [5]}),
            mode="append",
        )
