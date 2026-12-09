"""SQLite persistence and analytical SQL execution."""

from __future__ import annotations

import json
import math
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd

from src import config

#: Columns written to the ``sales`` table, in schema order.
SALES_COLUMNS: tuple[str, ...] = (
    "row_id",
    "order_id",
    "order_date",
    "ship_date",
    "ship_mode",
    "customer_id",
    "customer_name",
    "segment",
    "country",
    "city",
    "state",
    "postal_code",
    "region",
    "product_id",
    "category",
    "sub_category",
    "product_name",
    "sales",
    "quantity",
    "discount",
    "profit",
    "order_year",
    "order_month",
    "year_month",
    "order_quarter",
    "shipping_days",
    "profit_margin",
    "loss_flag",
    "discount_band",
)

QUERY_NAME_PREFIX = "-- name:"
QUERY_DESCRIPTION_PREFIX = "-- description:"


@dataclass
class SqlQuery:
    """A single named analytical statement."""

    name: str
    description: str
    sql: str


@dataclass
class QueryResult:
    """Execution result for one analytical query."""

    name: str
    description: str
    rows: list[dict[str, Any]]
    columns: list[str]
    error: str | None = None

    @property
    def row_count(self) -> int:
        return len(self.rows)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "columns": self.columns,
            "row_count": self.row_count,
            "rows": self.rows,
            "error": self.error,
        }


def connect(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys on and rows as mappings."""
    target = Path(db_path) if db_path is not None else config.get_database_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(target)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_schema(connection: sqlite3.Connection, schema_path: Path | None = None) -> None:
    """Create (or rebuild) the ``sales`` table and its indexes."""
    path = schema_path or config.SCHEMA_FILE
    if not path.exists():
        raise FileNotFoundError(f"SQL schema file not found: {path}")
    connection.executescript(path.read_text(encoding="utf-8"))
    connection.commit()


def _db_value(value: Any) -> Any:
    """Convert numpy/pandas scalars into values SQLite can bind."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        result = float(value)
        return None if math.isnan(result) else result
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.date().isoformat() if hasattr(value, "date") else str(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (np.bool_,)):
        return int(value)
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float, str)):
        return value
    return str(value)


def _prepare_rows(frame: pd.DataFrame, columns: Sequence[str]) -> list[tuple[Any, ...]]:
    available = [column for column in columns if column in frame.columns]
    subset = frame[available]
    rows: list[tuple[Any, ...]] = []
    for record in subset.itertuples(index=False, name=None):
        rows.append(tuple(_db_value(value) for value in record))
    return rows


def load_sales(frame: pd.DataFrame, connection: sqlite3.Connection) -> int:
    """Insert cleaned order lines into the ``sales`` table inside one transaction."""
    columns = [column for column in SALES_COLUMNS if column in frame.columns]
    if "order_id" not in columns or "sales" not in columns:
        raise ValueError("Cleaned frame is missing order_id/sales; cannot load into SQLite.")

    placeholders = ", ".join("?" for _ in columns)
    column_sql = ", ".join(columns)
    insert_sql = f"INSERT INTO sales ({column_sql}) VALUES ({placeholders})"
    rows = _prepare_rows(frame, columns)

    with connection:
        connection.executemany(insert_sql, rows)
    return len(rows)


def build_database(
    frame: pd.DataFrame,
    db_path: Path | None = None,
    *,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    """Rebuild the database from a cleaned frame and verify the loaded row count.

    The schema file drops and recreates the table, so repeated pipeline runs
    never duplicate records.
    """
    target = Path(db_path) if db_path is not None else config.get_database_path()
    target.parent.mkdir(parents=True, exist_ok=True)

    connection = connect(target)
    try:
        create_schema(connection, schema_path)
        inserted = load_sales(frame, connection)
        table_rows = int(connection.execute("SELECT COUNT(*) FROM sales").fetchone()[0])
        integrity = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
        indexes = [
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'sales' ORDER BY name"
            )
        ]
    finally:
        connection.close()

    if table_rows != inserted:
        raise RuntimeError(f"Database load mismatch: inserted {inserted} rows but table holds {table_rows}.")

    return {
        "database_path": str(target),
        "database_size_bytes": target.stat().st_size,
        "inserted_rows": inserted,
        "table_rows": table_rows,
        "distinct_orders": int(frame["order_id"].nunique()),
        "columns_loaded": [c for c in SALES_COLUMNS if c in frame.columns],
        "integrity_check": integrity,
        "indexes": indexes,
    }


def fetch_dataframe(
    connection: sqlite3.Connection,
    sql: str,
    params: Sequence[Any] | Iterable[Any] = (),
) -> pd.DataFrame:
    """Run a parameterized query and return a DataFrame."""
    return pd.read_sql_query(sql, connection, params=tuple(params))


def fetch_scalar(connection: sqlite3.Connection, sql: str, params: Sequence[Any] = ()) -> Any:
    """Return the first column of the first row of a query."""
    row = connection.execute(sql, tuple(params)).fetchone()
    return None if row is None else row[0]


def parse_business_queries(sql_text: str) -> list[SqlQuery]:
    """Parse ``-- name:`` / ``-- description:`` blocks into executable queries."""
    queries: list[SqlQuery] = []
    name: str | None = None
    description = ""
    buffer: list[str] = []

    def flush() -> None:
        nonlocal name, description, buffer
        statement = "\n".join(buffer).strip()
        if name and statement:
            queries.append(SqlQuery(name=name, description=description.strip(), sql=statement))
        name, description, buffer = None, "", []

    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith(QUERY_NAME_PREFIX):
            flush()
            name = stripped[len(QUERY_NAME_PREFIX):].strip()
            continue
        if stripped.startswith(QUERY_DESCRIPTION_PREFIX):
            description = stripped[len(QUERY_DESCRIPTION_PREFIX):].strip()
            continue
        if stripped.startswith("--") or not stripped:
            continue
        buffer.append(line)
        if stripped.endswith(";"):
            buffer[-1] = buffer[-1].rstrip().rstrip(";")
            flush()

    flush()
    return queries


def load_business_queries(path: Path | None = None) -> list[SqlQuery]:
    """Read and parse ``sql/business_queries.sql``."""
    source = path or config.BUSINESS_QUERIES_FILE
    if not source.exists():
        raise FileNotFoundError(f"Business query file not found: {source}")
    queries = parse_business_queries(source.read_text(encoding="utf-8"))
    if not queries:
        raise ValueError(f"No named queries found in {source}.")
    return queries


def execute_business_queries(
    db_path: Path | None = None,
    queries_path: Path | None = None,
) -> dict[str, QueryResult]:
    """Execute every named analytical query and return results keyed by name."""
    target = Path(db_path) if db_path is not None else config.get_database_path()
    if not target.exists():
        raise FileNotFoundError(f"Database not found: {target}. Run 'python run_pipeline.py' first.")

    queries = load_business_queries(queries_path)
    results: dict[str, QueryResult] = {}
    connection = connect(target)
    try:
        for query in queries:
            try:
                frame = pd.read_sql_query(query.sql, connection)
                rows = [
                    {str(column): _json_value(value) for column, value in row.items()}
                    for row in frame.to_dict(orient="records")
                ]
                results[query.name] = QueryResult(
                    name=query.name,
                    description=query.description,
                    rows=rows,
                    columns=[str(c) for c in frame.columns],
                )
            except Exception as exc:  # recorded, then surfaced by the pipeline
                results[query.name] = QueryResult(
                    name=query.name,
                    description=query.description,
                    rows=[],
                    columns=[],
                    error=str(exc),
                )
    finally:
        connection.close()
    return results


def _json_value(value: Any) -> Any:
    """Convert numpy/pandas scalars into strict-JSON-safe values (NaN becomes null)."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        result = float(value)
        return None if math.isnan(result) or math.isinf(result) else result
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    return value


def write_query_results(
    results: dict[str, QueryResult],
    path: Path | None = None,
    *,
    metadata: dict[str, Any] | None = None,
) -> Path:
    """Write executed query results to JSON for auditability."""
    target = path or config.SQL_RESULTS_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "generated_at_utc": datetime.now().isoformat(timespec="seconds"),
        "query_count": len(results),
        "failed_queries": [name for name, result in results.items() if result.error],
        "queries": {name: result.to_dict() for name, result in results.items()},
    }
    if metadata:
        payload["metadata"] = metadata
    target.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return target


def scalar_result(results: dict[str, QueryResult], query_name: str, column: str) -> float | None:
    """Convenience accessor for single-value query results."""
    result = results.get(query_name)
    if result is None or result.error or not result.rows:
        return None
    value = result.rows[0].get(column)
    return None if value is None else float(value)
