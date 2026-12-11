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
    descripcion: str,
    capacidad_maxima: int,
    cupos_disponibles: int,
    activo: bool = True,
    id_tarifa: int | None = None,
) -> int:
    if cupos_disponibles > capacidad_maxima:
        raise ValueError(
            "Los cupos disponibles no pueden superar la capacidad máxima."
        )
    if id_tarifa is None:
        raise ValueError("Selecciona una tarifa existente.")

    _, lastrowid = execute_write(
        connection,
        """
        INSERT INTO servicios_turisticos (
            nombre, descripcion, capacidad_maxima, cupos_disponibles,
            activo, id_tarifa
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            nombre,
            descripcion,
            capacidad_maxima,
            cupos_disponibles,
            activo,
            id_tarifa,
        ),
    )
    return required_insert_id(lastrowid, "servicios_turisticos")


def obtener_servicio(connection: MySQLConnection, id_servicio: int) -> Row | None:
    return fetch_one(
        connection,
        """
        SELECT s.*,
               CONCAT(t.temporada, ' - ', t.precio_por_dia, '/día') AS tarifa
        FROM servicios_turisticos AS s
        LEFT JOIN tarifas AS t ON t.id_tarifa = s.id_tarifa
        WHERE s.id_servicio = %s
        """,
        (id_servicio,),
    )


def listar_servicios(connection: MySQLConnection) -> list[Row]:
    return fetch_all(
        connection,
        """
        SELECT s.*,
               CONCAT(t.temporada, ' - ', t.precio_por_dia, '/día') AS tarifa
        FROM servicios_turisticos AS s
        LEFT JOIN tarifas AS t ON t.id_tarifa = s.id_tarifa
        ORDER BY s.id_servicio
        """,
    )


def actualizar_servicio(
    connection: MySQLConnection,
    id_servicio: int,
    nombre: str,
    descripcion: str,
    capacidad_maxima: int,
    cupos_disponibles: int,
    activo: bool,
    id_tarifa: int | None = None,
) -> Row:
    if cupos_disponibles > capacidad_maxima:
        raise ValueError(
            "Los cupos disponibles no pueden superar la capacidad máxima."
        )
    if id_tarifa is None:
        raise ValueError("Selecciona una tarifa existente.")

    execute_write(
        connection,
        """
        UPDATE servicios_turisticos
        SET nombre = %s, descripcion = %s, capacidad_maxima = %s,
            cupos_disponibles = %s, activo = %s, id_tarifa = %s
        WHERE id_servicio = %s
        """,
        (
            nombre,
            descripcion,
            capacidad_maxima,
            cupos_disponibles,
            activo,
            id_tarifa,
            id_servicio,
        ),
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