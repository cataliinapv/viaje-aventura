from uuid import uuid4

from mysql.connector import MySQLConnection

from cruds._db import (
    Row,
    execute_write,
    fetch_all,
    fetch_one,
    require_deleted_row,
    require_updated_row,
    required_insert_id,
)


def crear_cliente(
    connection: MySQLConnection,
    documento: str,
    nombre: str,
    apellido: str,
    correo: str,
    telefono: str | None = None,
    activo: bool = True,
) -> int:
    _, lastrowid = execute_write(
        connection,
        """
        INSERT INTO clientes (codigo, documento, nombre, apellido, correo, telefono, activo)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (str(uuid4()), documento, nombre, apellido, correo, telefono, activo),
    )
    return required_insert_id(lastrowid, "clientes")


def obtener_cliente(connection: MySQLConnection, id_cliente: int) -> Row | None:
    return fetch_one(
        connection,
        "SELECT * FROM clientes WHERE id_cliente = %s",
        (id_cliente,),
    )


def listar_clientes(connection: MySQLConnection) -> list[Row]:
    return fetch_all(connection, "SELECT * FROM clientes ORDER BY id_cliente")


def actualizar_cliente(
    connection: MySQLConnection,
    id_cliente: int,
    documento: str,
    nombre: str,
    apellido: str,
    correo: str,
    telefono: str | None,
    activo: bool = True,
) -> Row:
    execute_write(
        connection,
        """
        UPDATE clientes
        SET documento = %s, nombre = %s, apellido = %s, correo = %s, telefono = %s,
            activo = %s,
            fecha_baja = CASE
                WHEN %s = FALSE THEN COALESCE(fecha_baja, CURRENT_TIMESTAMP)
                ELSE NULL
            END
        WHERE id_cliente = %s
        """,
        (documento, nombre, apellido, correo, telefono, activo, activo, id_cliente),
    )
    return require_updated_row(
        obtener_cliente(connection, id_cliente), "clientes", id_cliente
    )


def eliminar_cliente(connection: MySQLConnection, id_cliente: int) -> None:
    rowcount, _ = execute_write(
        connection,
        """UPDATE clientes
           SET activo = FALSE,
               fecha_baja = COALESCE(fecha_baja, CURRENT_TIMESTAMP)
           WHERE id_cliente = %s""",
        (id_cliente,),
    )
    if rowcount == 0 and obtener_cliente(connection, id_cliente) is None:
        raise LookupError(f"No existe el registro {id_cliente} en clientes.")
