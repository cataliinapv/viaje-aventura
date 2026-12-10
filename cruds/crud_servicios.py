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


def crear_servicio(
    connection: MySQLConnection,
    nombre: str,
    capacidad_maxima: int,
    activo: bool = True,
) -> int:
    _, lastrowid = execute_write(
        connection,
        """
        INSERT INTO servicios_turisticos (nombre, capacidad_maxima, activo)
        VALUES (%s, %s, %s)
        """,
        (nombre, capacidad_maxima, activo),
    )
    return required_insert_id(lastrowid, "servicios_turisticos")


def obtener_servicio(connection: MySQLConnection, id_servicio: int) -> Row | None:
    return fetch_one(
        connection,
        "SELECT * FROM servicios_turisticos WHERE id_servicio = %s",
        (id_servicio,),
    )


def listar_servicios(connection: MySQLConnection) -> list[Row]:
    return fetch_all(
        connection,
        "SELECT * FROM servicios_turisticos ORDER BY id_servicio",
    )


def actualizar_servicio(
    connection: MySQLConnection,
    id_servicio: int,
    nombre: str,
    capacidad_maxima: int,
    activo: bool,
) -> Row:
    execute_write(
        connection,
        """
        UPDATE servicios_turisticos
        SET nombre = %s, capacidad_maxima = %s, activo = %s
        WHERE id_servicio = %s
        """,
        (nombre, capacidad_maxima, activo, id_servicio),
    )
    return require_updated_row(
        obtener_servicio(connection, id_servicio),
        "servicios_turisticos",
        id_servicio,
    )


def eliminar_servicio(connection: MySQLConnection, id_servicio: int) -> None:
    rowcount, _ = execute_write(
        connection,
        "DELETE FROM servicios_turisticos WHERE id_servicio = %s",
        (id_servicio,),
    )
    require_deleted_row(rowcount, "servicios_turisticos", id_servicio)