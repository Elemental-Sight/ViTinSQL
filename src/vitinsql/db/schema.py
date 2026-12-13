"""Read a SQLite database's structure and turn it into prompt text.

SQL notes for newcomers:

* A *table* holds rows; each *column* has a name and a declared type.
* A *primary key* (PK) uniquely identifies a row. It can span several columns.
* A *foreign key* (FK) says "this column points at a column of another table", which is how
  tables are joined (for example `employee.dept_id -> department.id`).

`serialize_schema` must be **stable**: the same database always gives the same string. The prompt
starts with the schema, and LLM providers cache a repeated prompt prefix, so a stable prefix is
cheaper (see the DeepSeek cache rules in AGENTS.md).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from vitinsql.db.execute import connect_readonly

_MAX_CELL_CHARS = 60  # long text values are cut so sample rows stay short


@dataclass(frozen=True)
class Column:
    """One column of a table. `pk_position` is 0 if not part of the primary key, else 1, 2..."""

    name: str
    type: str
    not_null: bool = False
    pk_position: int = 0


@dataclass(frozen=True)
class ForeignKey:
    """`column` of this table references `ref_table.ref_column`."""

    column: str
    ref_table: str
    ref_column: str | None


@dataclass(frozen=True)
class Table:
    name: str
    columns: list[Column] = field(default_factory=list)
    foreign_keys: list[ForeignKey] = field(default_factory=list)

    @property
    def primary_key(self) -> list[str]:
        """Primary key column names in key order."""
        pk = [c for c in self.columns if c.pk_position > 0]
        return [c.name for c in sorted(pk, key=lambda c: c.pk_position)]


@dataclass(frozen=True)
class Schema:
    db_path: Path
    tables: list[Table] = field(default_factory=list)


def quote_ident(name: str) -> str:
    """Quote a table/column name for SQL (doubles any embedded double quote)."""
    return '"' + name.replace('"', '""') + '"'


def load_schema(db_path: str | Path) -> Schema:
    """Read tables, columns, types, primary keys and foreign keys of a SQLite file."""
    path = Path(db_path)
    conn = connect_readonly(path)
    try:
        names = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' "
                "AND name NOT LIKE 'sqlite_%' ORDER BY rowid"
            )
        ]
        tables = [_load_table(conn, n) for n in names]
    finally:
        conn.close()
    return Schema(db_path=path, tables=tables)


def _load_table(conn: sqlite3.Connection, name: str) -> Table:
    q = quote_ident(name)
    # table_info rows: (cid, name, type, notnull, dflt_value, pk)
    columns = [
        Column(name=r[1], type=r[2] or "", not_null=bool(r[3]), pk_position=r[5])
        for r in conn.execute(f"PRAGMA table_info({q})")
    ]
    # foreign_key_list rows: (id, seq, table, from, to, on_update, on_delete, match)
    fks = [
        ForeignKey(column=r[3], ref_table=r[2], ref_column=r[4])
        for r in conn.execute(f"PRAGMA foreign_key_list({q})")
    ]
    return Table(name=name, columns=columns, foreign_keys=fks)


def _format_cell(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bytes):
        return f"<blob {len(value)} bytes>"
    text = str(value).replace("\n", " ").replace("\r", " ")
    if len(text) > _MAX_CELL_CHARS:
        text = text[: _MAX_CELL_CHARS - 3] + "..."
    return text


def _create_table_sql(table: Table) -> str:
    lines = []
    for c in table.columns:
        parts = [quote_ident(c.name)]
        if c.type:
            parts.append(c.type)
        if c.not_null:
            parts.append("NOT NULL")
        lines.append("  " + " ".join(parts))
    if table.primary_key:
        lines.append("  PRIMARY KEY (" + ", ".join(quote_ident(k) for k in table.primary_key) + ")")
    for fk in table.foreign_keys:
        target = quote_ident(fk.ref_table)
        if fk.ref_column:
            target += f" ({quote_ident(fk.ref_column)})"
        lines.append(f"  FOREIGN KEY ({quote_ident(fk.column)}) REFERENCES {target}")
    return f"CREATE TABLE {quote_ident(table.name)} (\n" + ",\n".join(lines) + "\n);"


def _sample_block(conn: sqlite3.Connection, table: Table, n: int) -> str:
    cursor = conn.execute(f"SELECT * FROM {quote_ident(table.name)} LIMIT {int(n)}")
    rows = cursor.fetchall()
    header = " | ".join(c.name for c in table.columns)
    body = "\n".join(" | ".join(_format_cell(v) for v in row) for row in rows)
    title = f"{len(rows)} rows from {table.name}:"
    return "/*\n" + "\n".join(x for x in (title, header, body) if x) + "\n*/"


def serialize_schema(schema: Schema, sample_rows: int = 3) -> str:
    """Render the schema as `CREATE TABLE` statements plus a few sample rows per table.

    Output is deterministic for a given database file (tables in file order, columns in
    declaration order). Pass `sample_rows=0` to omit sample rows.
    """
    blocks: list[str] = []
    conn = connect_readonly(schema.db_path) if sample_rows > 0 else None
    try:
        for table in schema.tables:
            block = _create_table_sql(table)
            if conn is not None:
                block += "\n" + _sample_block(conn, table, sample_rows)
            blocks.append(block)
    finally:
        if conn is not None:
            conn.close()
    return "\n\n".join(blocks)
