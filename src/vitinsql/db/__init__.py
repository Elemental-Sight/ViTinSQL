"""Database layer: read-only SQLite access, schema loading and schema serialization."""

from vitinsql.db.execute import ExecResult, connect_readonly, execute_sql
from vitinsql.db.schema import (
    Column,
    ForeignKey,
    Schema,
    Table,
    load_schema,
    serialize_schema,
)

__all__ = [
    "Column",
    "ExecResult",
    "ForeignKey",
    "Schema",
    "Table",
    "connect_readonly",
    "execute_sql",
    "load_schema",
    "serialize_schema",
]
