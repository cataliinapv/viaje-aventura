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
) -> int:
    _, lastrowid = execute_write(
        connection,
        """
        INSERT INTO clientes (documento, nombre, apellido, correo, telefono)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (documento, nombre, apellido, correo, telefono),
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
) -> Row:
    execute_write(
        connection,
        """
        UPDATE clientes
        SET documento = %s, nombre = %s, apellido = %s, correo = %s, telefono = %s
        WHERE id_cliente = %s
        """,
        (documento, nombre, apellido, correo, telefono, id_cliente),
    )
    return require_updated_row(
        obtener_cliente(connection, id_cliente), "clientes", id_cliente
    )


def eliminar_cliente(connection: MySQLConnection, id_cliente: int) -> None:
    rowcount, _ = execute_write(
        connection,
        "DELETE FROM clientes WHERE id_cliente = %s",
        (id_cliente,),
    )
    require_deleted_row(rowcount, "clientes", id_cliente)