from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import uuid4

from mysql.connector import Error, MySQLConnection

from cruds._db import (
    Row,
    execute_write,
    fetch_all,
    fetch_one,
    require_deleted_row,
    require_updated_row,
    required_insert_id,
)


EstadoReserva = Literal[
    "CONFIRMADA",
    "POR CONFIRMAR",
    "MODIFICADA",
    "CANCELADA",
    "FINALIZADA",
]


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

    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT cupos_disponibles
            FROM servicios_turisticos
            WHERE id_servicio = %s
            FOR UPDATE
            """,
            (id_servicio,),
        )
        service = cursor.fetchone()
        if service is None:
            raise LookupError(f"No existe el servicio {id_servicio}.")
        available = int(service["cupos_disponibles"])
        if cantidad_cupos > available:
            raise ValueError(f"Solo quedan {available} cupos disponibles.")

        cursor.execute(
            """
            INSERT INTO reservas (
                codigo_trazabilidad, id_cliente, id_servicio, id_tarifa,
                id_empleado, fecha_inicio, fecha_fin, cantidad_cupos,
                tarifa_congelada, total_calculado, estado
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
        lastrowid = required_insert_id(cursor.lastrowid, "reservas")
        cursor.execute(
            """
            UPDATE servicios_turisticos
            SET cupos_disponibles = cupos_disponibles - %s
            WHERE id_servicio = %s
            """,
            (cantidad_cupos, id_servicio),
        )
        if cursor.rowcount != 1:
            raise RuntimeError(
                f"No se pudieron actualizar los cupos del servicio {id_servicio}."
            )
        connection.commit()
        return lastrowid
    except (Error, LookupError, ValueError, RuntimeError):
        connection.rollback()
        raise
    finally:
        cursor.close()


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
    return fetch_all(
        connection,
        """
        SELECT r.*,
               CONCAT(c.nombre, ' ', c.apellido) AS cliente_nombre,
               s.nombre AS servicio_nombre,
               CONCAT(t.temporada, ' - ', t.precio_por_dia, '/día') AS tarifa_nombre,
               CONCAT(e.nombre, ' ', e.apellido) AS empleado_nombre
        FROM reservas AS r
        JOIN clientes AS c ON c.id_cliente = r.id_cliente
        JOIN servicios_turisticos AS s ON s.id_servicio = r.id_servicio
        JOIN tarifas AS t ON t.id_tarifa = r.id_tarifa
        JOIN empleados AS e ON e.id_empleado = r.id_empleado
        ORDER BY r.id_reserva
        """,
    )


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


def obtener_cupos_disponibles(
    connection: MySQLConnection,
    id_servicio: int,
    fecha_inicio: date,
    fecha_fin: date,
    id_reserva: int | None = None,
) -> int:
    if fecha_fin < fecha_inicio:
        raise ValueError("La fecha final no puede ser anterior a la fecha inicial.")

    row = fetch_one(
        connection,
        """
        SELECT cupos_disponibles
        FROM servicios_turisticos
        WHERE id_servicio = %s
        """,
        (id_servicio,),
    )
    if row is None:
        raise LookupError(f"No existe el servicio {id_servicio}.")
    return max(0, int(row["cupos_disponibles"]))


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
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT id_servicio, cantidad_cupos, estado
            FROM reservas
            WHERE id_reserva = %s
            FOR UPDATE
            """,
            (id_reserva,),
        )
        current = cursor.fetchone()
        if current is None:
            raise LookupError(f"No existe el registro {id_reserva} en reservas.")

        cursor.execute(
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
        if cursor.rowcount != 1:
            raise LookupError(f"No existe el registro {id_reserva} en reservas.")

        old_service = int(current["id_servicio"])
        old_cupos = int(current["cantidad_cupos"])
        old_active = str(current["estado"]) in {"CONFIRMADA", "MODIFICADA"}
        new_active = estado in {"CONFIRMADA", "MODIFICADA"}

        if old_active and new_active and old_service == id_servicio:
            delta = cantidad_cupos - old_cupos
            if delta > 0:
                cursor.execute(
                    """
                    UPDATE servicios_turisticos
                    SET cupos_disponibles = cupos_disponibles - %s
                    WHERE id_servicio = %s
                      AND cupos_disponibles >= %s
                    """,
                    (delta, id_servicio, delta),
                )
                if cursor.rowcount != 1:
                    raise ValueError("No hay cupos suficientes para el cambio.")
            elif delta < 0:
                cursor.execute(
                    """
                    UPDATE servicios_turisticos
                    SET cupos_disponibles = cupos_disponibles + %s
                    WHERE id_servicio = %s
                    """,
                    (-delta, id_servicio),
                )
        elif old_active and new_active:
            cursor.execute(
                """
                UPDATE servicios_turisticos
                SET cupos_disponibles = cupos_disponibles + %s
                WHERE id_servicio = %s
                """,
                (old_cupos, old_service),
            )
            cursor.execute(
                """
                UPDATE servicios_turisticos
                SET cupos_disponibles = cupos_disponibles - %s
                WHERE id_servicio = %s
                  AND cupos_disponibles >= %s
                """,
                (cantidad_cupos, id_servicio, cantidad_cupos),
            )
            if cursor.rowcount != 1:
                raise ValueError("No hay cupos suficientes para el cambio.")
        elif old_active:
            cursor.execute(
                """
                UPDATE servicios_turisticos
                SET cupos_disponibles = cupos_disponibles + %s
                WHERE id_servicio = %s
                """,
                (old_cupos, old_service),
            )
        elif new_active:
            cursor.execute(
                """
                UPDATE servicios_turisticos
                SET cupos_disponibles = cupos_disponibles - %s
                WHERE id_servicio = %s
                  AND cupos_disponibles >= %s
                """,
                (cantidad_cupos, id_servicio, cantidad_cupos),
            )
            if cursor.rowcount != 1:
                raise ValueError("No hay cupos suficientes para el cambio.")

        connection.commit()
        return require_updated_row(
            obtener_reserva(connection, id_reserva), "reservas", id_reserva
        )
    except (Error, LookupError, ValueError, RuntimeError):
        connection.rollback()
        raise
    finally:
        cursor.close()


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