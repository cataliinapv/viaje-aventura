from typing import Any

from mysql.connector import Error, MySQLConnection


Row = dict[str, Any]
Params = tuple[object, ...]


def fetch_one(
    connection: MySQLConnection, query: str, params: Params = ()
) -> Row | None:
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(query, params)
        return cursor.fetchone()
    finally:
        cursor.close()


def fetch_all(
    connection: MySQLConnection, query: str, params: Params = ()
) -> list[Row]:
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(query, params)
        return cursor.fetchall()
    finally:
        cursor.close()


def execute_write(
    connection: MySQLConnection, query: str, params: Params = ()
) -> tuple[int, int | None]:
    cursor = connection.cursor()
    try:
        cursor.execute(query, params)
        rowcount = cursor.rowcount
        lastrowid = cursor.lastrowid
        connection.commit()
        return rowcount, lastrowid
    except Error:
        connection.rollback()
        raise
    finally:
        cursor.close()


def required_insert_id(lastrowid: int | None, table: str) -> int:
    if lastrowid is None:
        raise RuntimeError(f"MySQL no devolvió el ID generado para {table}.")
    return lastrowid


def require_updated_row(row: Row | None, table: str, record_id: int) -> Row:
    if row is None:
        raise LookupError(f"No existe el registro {record_id} en {table}.")
    return row


def require_deleted_row(rowcount: int, table: str, record_id: int) -> None:
    if rowcount == 0:
        raise LookupError(f"No existe el registro {record_id} en {table}.")
