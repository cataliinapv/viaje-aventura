from datetime import date
from decimal import Decimal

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


def crear_tarifa(
    connection: MySQLConnection,
    id_servicio: int,
    temporada: str,
    precio_por_dia: Decimal,
    fecha_inicio_vigencia: date,
    fecha_fin_vigencia: date,
    activa: bool = True,
) -> int:
    _, lastrowid = execute_write(
        connection,
        """
        INSERT INTO tarifas (
            id_servicio, temporada, precio_por_dia,
            fecha_inicio_vigencia, fecha_fin_vigencia, activa
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            id_servicio,
            temporada,
            precio_por_dia,
            fecha_inicio_vigencia,
            fecha_fin_vigencia,
            activa,
        ),
    )
    return required_insert_id(lastrowid, "tarifas")


def obtener_tarifa(connection: MySQLConnection, id_tarifa: int) -> Row | None:
    return fetch_one(
        connection,
        "SELECT * FROM tarifas WHERE id_tarifa = %s",
        (id_tarifa,),
    )


def listar_tarifas(connection: MySQLConnection) -> list[Row]:
    return fetch_all(connection, "SELECT * FROM tarifas ORDER BY id_tarifa")


def actualizar_tarifa(
    connection: MySQLConnection,
    id_tarifa: int,
    id_servicio: int,
    temporada: str,
    precio_por_dia: Decimal,
    fecha_inicio_vigencia: date,
    fecha_fin_vigencia: date,
    activa: bool,
) -> Row:
    execute_write(
        connection,
        """
        UPDATE tarifas
        SET id_servicio = %s, temporada = %s, precio_por_dia = %s,
            fecha_inicio_vigencia = %s, fecha_fin_vigencia = %s, activa = %s
        WHERE id_tarifa = %s
        """,
        (
            id_servicio,
            temporada,
            precio_por_dia,
            fecha_inicio_vigencia,
            fecha_fin_vigencia,
            activa,
            id_tarifa,
        ),
    )
    return require_updated_row(
        obtener_tarifa(connection, id_tarifa), "tarifas", id_tarifa
    )


def eliminar_tarifa(connection: MySQLConnection, id_tarifa: int) -> None:
    rowcount, _ = execute_write(
        connection,
        "DELETE FROM tarifas WHERE id_tarifa = %s",
        (id_tarifa,),
    )
    require_deleted_row(rowcount, "tarifas", id_tarifa)