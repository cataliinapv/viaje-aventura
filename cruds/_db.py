from typing import Any

from mysql.connector import Error, MySQLConnection
from rut import validar_rut


Row = dict[str, Any]
Params = tuple[object, ...]


def cuentas_por_rut(connection: MySQLConnection, tabla: str, rut: str) -> list[Row]:
    """Incluye documentos anteriores que se guardaron sin los separadores."""
    clave = {"clientes": "id_cliente", "empleados": "id_empleado"}[tabla]
    cuerpo, dv = validar_rut(rut).split("-")
    inicio, medio, fin = cuerpo.split(".")
    variantes = tuple(
        f"{inicio}{punto1}{medio}{punto2}{fin}{guion}{dv}"
        for punto1 in (".", "") for punto2 in (".", "") for guion in ("-", "")
    )
    en_transaccion = connection.in_transaction
    try:
        return fetch_all(connection, f"""
            SELECT {clave} AS id_cuenta, documento FROM {tabla}
            WHERE documento IN (%s, %s, %s, %s, %s, %s, %s, %s)
            LIMIT 2
        """, variantes)
    finally:
        if not en_transaccion and connection.in_transaction:
            connection.rollback()


def rut_para_guardar(connection: MySQLConnection, tabla: str, documento: str,
                     id_actual: int | None = None) -> str:
    rut = validar_rut(documento)
    if any(row["id_cuenta"] != id_actual for row in cuentas_por_rut(connection, tabla, rut)):
        raise ValueError("Ya existe otra cuenta con ese RUT.")
    return rut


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
