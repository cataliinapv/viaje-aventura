from datetime import date
from decimal import Decimal
from typing import Literal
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


EstadoReserva = Literal["CONFIRMADA", "MODIFICADA", "CANCELADA", "FINALIZADA"]


def crear_reserva(
    connection: MySQLConnection,
    id_cliente: int,
    id_servicio: int,
    id_tarifa: int,
    id_empleado: int,
    fecha_inicio: date,
    fecha_fin: date,
    cantidad_cupos: int,
    tarifa_congelada: Decimal,
    total_calculado: Decimal,
    estado: EstadoReserva = "CONFIRMADA",
    codigo_trazabilidad: str | None = None,
) -> int:
    if codigo_trazabilidad is None:
        codigo_trazabilidad = str(uuid4())

    _, lastrowid = execute_write(
        connection,
        """
        INSERT INTO reservas (
            codigo_trazabilidad, id_cliente, id_servicio, id_tarifa, id_empleado,
            fecha_inicio, fecha_fin, cantidad_cupos, tarifa_congelada,
            total_calculado, estado
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            codigo_trazabilidad,
            id_cliente,
            id_servicio,
            id_tarifa,
            id_empleado,
            fecha_inicio,
            fecha_fin,
            cantidad_cupos,
            tarifa_congelada,
            total_calculado,
            estado,
        ),
    )
    return required_insert_id(lastrowid, "reservas")


def obtener_reserva(connection: MySQLConnection, id_reserva: int) -> Row | None:
    return fetch_one(
        connection,
        "SELECT * FROM reservas WHERE id_reserva = %s",
        (id_reserva,),
    )


def obtener_reserva_por_codigo(
    connection: MySQLConnection, codigo_trazabilidad: str
) -> Row | None:
    return fetch_one(
        connection,
        "SELECT * FROM reservas WHERE codigo_trazabilidad = %s",
        (codigo_trazabilidad,),
    )


def listar_reservas(connection: MySQLConnection) -> list[Row]:
    return fetch_all(connection, "SELECT * FROM reservas ORDER BY id_reserva")


def listar_reservas_por_fecha(
    connection: MySQLConnection,
    fecha_inicio: date,
    fecha_fin: date,
) -> list[Row]:
    if fecha_fin < fecha_inicio:
        raise ValueError("La fecha final no puede ser anterior a la fecha inicial.")
    return fetch_all(
        connection,
        """
        SELECT *
        FROM reservas
        WHERE fecha_inicio <= %s AND fecha_fin >= %s
        ORDER BY fecha_inicio, id_reserva
        """,
        (fecha_fin, fecha_inicio),
    )


def listar_reservas_por_cliente(
    connection: MySQLConnection, id_cliente: int
) -> list[Row]:
    return fetch_all(
        connection,
        """
        SELECT *
        FROM reservas
        WHERE id_cliente = %s
        ORDER BY fecha_inicio, id_reserva
        """,
        (id_cliente,),
    )


def listar_reservas_del_dia(
    connection: MySQLConnection, fecha: date
) -> list[Row]:
    return fetch_all(
        connection,
        """
        SELECT *
        FROM reservas
        WHERE fecha_inicio <= %s AND fecha_fin >= %s
        ORDER BY fecha_inicio, id_reserva
        """,
        (fecha, fecha),
    )


def actualizar_reserva(
    connection: MySQLConnection,
    id_reserva: int,
    id_cliente: int,
    id_servicio: int,
    id_tarifa: int,
    id_empleado: int,
    fecha_inicio: date,
    fecha_fin: date,
    cantidad_cupos: int,
    tarifa_congelada: Decimal,
    total_calculado: Decimal,
    estado: EstadoReserva,
) -> Row:
    execute_write(
        connection,
        """
        UPDATE reservas
        SET id_cliente = %s, id_servicio = %s, id_tarifa = %s,
            id_empleado = %s, fecha_inicio = %s, fecha_fin = %s,
            cantidad_cupos = %s, tarifa_congelada = %s,
            total_calculado = %s, estado = %s
        WHERE id_reserva = %s
        """,
        (
            id_cliente,
            id_servicio,
            id_tarifa,
            id_empleado,
            fecha_inicio,
            fecha_fin,
            cantidad_cupos,
            tarifa_congelada,
            total_calculado,
            estado,
            id_reserva,
        ),
    )
    return require_updated_row(
        obtener_reserva(connection, id_reserva), "reservas", id_reserva
    )


def anular_reserva(connection: MySQLConnection, id_reserva: int) -> Row:
    execute_write(
        connection,
        """
        UPDATE reservas
        SET estado = 'CANCELADA'
        WHERE id_reserva = %s
        """,
        (id_reserva,),
    )
    return require_updated_row(
        obtener_reserva(connection, id_reserva), "reservas", id_reserva
    )


def eliminar_reserva(connection: MySQLConnection, id_reserva: int) -> None:
    rowcount, _ = execute_write(
        connection,
        "DELETE FROM reservas WHERE id_reserva = %s",
        (id_reserva,),
    )
    require_deleted_row(rowcount, "reservas", id_reserva)