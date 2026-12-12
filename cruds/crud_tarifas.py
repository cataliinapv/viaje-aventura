from decimal import Decimal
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


def crear_tarifa(
    connection: MySQLConnection,
    temporada: str,
    precio_por_dia: Decimal,
    activa: bool = True,
) -> int:
    _, lastrowid = execute_write(
        connection,
        """
        INSERT INTO tarifas (
            codigo, temporada, precio_por_dia, activa
        )
        VALUES (%s, %s, %s, %s)
        """,
        (
            str(uuid4()),
            temporada,
            precio_por_dia,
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
    temporada: str,
    precio_por_dia: Decimal,
    activa: bool,
) -> Row:
    execute_write(
        connection,
        """
        UPDATE tarifas
        SET temporada = %s, precio_por_dia = %s, activa = %s
        WHERE id_tarifa = %s
        """,
        (
            temporada,
            precio_por_dia,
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
        "UPDATE tarifas SET activa = FALSE WHERE id_tarifa = %s",
        (id_tarifa,),
    )
    if rowcount == 0 and obtener_tarifa(connection, id_tarifa) is None:
        raise LookupError(f"No existe el registro {id_tarifa} en tarifas.")
