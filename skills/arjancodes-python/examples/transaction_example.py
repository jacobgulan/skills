"""Original SQLite transaction exercise, Python 3.11+ standard library only.

Demonstrates one database's atomic commit/rollback, not distributed delivery.
"""
from contextlib import closing
import sqlite3


def create_database() -> sqlite3.Connection:
    """Caller owns and must close the returned in-memory connection."""
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(
        """
        CREATE TABLE batches (id TEXT PRIMARY KEY NOT NULL);
        CREATE TABLE labels (
            code TEXT PRIMARY KEY NOT NULL,
            batch_id TEXT NOT NULL REFERENCES batches(id)
        );
        """
    )
    return connection


def register_batch(connection: sqlite3.Connection, batch_id: str, label: str) -> None:
    """Own one transaction; do not commit or roll back a caller's active work."""
    if not batch_id.strip() or not label.strip():
        raise ValueError("Batch and label identifiers must be nonempty")
    if connection.in_transaction:
        raise RuntimeError("register_batch requires a connection without an active transaction")
    connection.execute("BEGIN")
    try:
        connection.execute("INSERT INTO batches(id) VALUES (?)", (batch_id,))
        connection.execute(
            "INSERT INTO labels(code, batch_id) VALUES (?, ?)", (label, batch_id)
        )
        connection.commit()
    except BaseException:
        connection.rollback()
        raise


def main() -> None:
    with closing(create_database()) as connection:
        register_batch(connection, "batch-a", "label-a")
        try:
            register_batch(connection, "batch-b", "label-a")
        except sqlite3.IntegrityError:
            print("Duplicate label rejected; the second batch was rolled back")
        print(connection.execute("SELECT id FROM batches ORDER BY id").fetchall())


if __name__ == "__main__":
    main()
