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


def crear_rol(
    connection: MySQLConnection,
    nombre_rol: str,
    descripcion: str | None = None,
) -> int:
    _, lastrowid = execute_write(
        connection,
        "INSERT INTO roles (nombre_rol, descripcion) VALUES (%s, %s)",
        (nombre_rol, descripcion),
    )
    return required_insert_id(lastrowid, "roles")


def obtener_rol(connection: MySQLConnection, id_rol: int) -> Row | None:
    return fetch_one(connection, "SELECT * FROM roles WHERE id_rol = %s", (id_rol,))


def listar_roles(connection: MySQLConnection) -> list[Row]:
    return fetch_all(connection, "SELECT * FROM roles ORDER BY id_rol")


def actualizar_rol(
    connection: MySQLConnection,
    id_rol: int,
    nombre_rol: str,
    descripcion: str | None,
) -> Row:
    execute_write(
        connection,
        """
        UPDATE roles
        SET nombre_rol = %s, descripcion = %s
        WHERE id_rol = %s
        """,
        (nombre_rol, descripcion, id_rol),
    )
    return require_updated_row(obtener_rol(connection, id_rol), "roles", id_rol)


def eliminar_rol(connection: MySQLConnection, id_rol: int) -> None:
    rowcount, _ = execute_write(
        connection,
        "DELETE FROM roles WHERE id_rol = %s",
        (id_rol,),
    )
    require_deleted_row(rowcount, "roles", id_rol)
