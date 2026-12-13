from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Mapping
from uuid import uuid4

from mysql.connector import Error, MySQLConnection
from modelos import ServicioDestino, ServicioTuristicoCupoFecha
from cruds.descuentos import validar_porcentaje

from cruds._db import (
    Row,
    execute_write,
    fetch_all,
    fetch_one,
    require_deleted_row,
    require_updated_row,
    required_insert_id,
)


def listar_cupos_por_fecha(
    connection: MySQLConnection, id_servicio: int
) -> dict[date, int]:
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT fecha, cupos_maximos
            FROM servicios_turisticos_cupos_fecha
            WHERE id_servicio = %s
            """,
            (id_servicio,),
        )
        cupos = [ServicioTuristicoCupoFecha.from_mapping(row) for row in cursor.fetchall()]
        return {cupo.getFecha(): int(cupo.getCuposMaximos()) for cupo in cupos}
    finally:
        cursor.close()


def listar_destinos_servicio(
    connection: MySQLConnection, id_servicio: int
) -> list[Row]:
    filas = fetch_all(
        connection,
        """
        SELECT sd.id_destino, d.nombre, d.descripcion,
               sd.fecha_inicio, sd.fecha_fin, sd.cupos_maximos,
               sd.costo_diario_por_persona
        FROM servicios_destinos AS sd
        JOIN destinos AS d ON d.id_destino = sd.id_destino
        WHERE sd.id_servicio = %s AND sd.activo = TRUE
        ORDER BY d.nombre
        """,
        (id_servicio,),
    )
    return [ServicioDestino.from_mapping(fila) for fila in filas]


def _guardar_destinos_servicio(
    cursor: Any,
    id_servicio: int,
    fecha_inicio_servicio: date,
    fecha_fin_servicio: date,
    capacidad_maxima_servicio: int,
    id_tarifa: int,
    destinos: Mapping[int, Mapping[str, Any]] | None,
) -> None:
    if destinos is None:
        return
    cursor.execute(
        "UPDATE servicios_destinos SET activo = FALSE WHERE id_servicio = %s",
        (id_servicio,),
    )
    cursor.execute(
        "SELECT precio_por_dia FROM tarifas WHERE id_tarifa = %s",
        (id_tarifa,),
    )
    tarifa = cursor.fetchone()
    if tarifa is None:
        raise ValueError("Selecciona una tarifa existente para el paquete.")
    costo_por_persona = Decimal(str(tarifa[0]))
    for id_destino, datos in destinos.items():
        inicio = datos["fecha_inicio"]
        termino = datos["fecha_fin"]
        costo = costo_por_persona
        if inicio < fecha_inicio_servicio or termino > fecha_fin_servicio or termino < inicio:
            raise ValueError(
                "Las fechas de cada destino deben quedar dentro de las fechas del servicio."
            )
        if not costo.is_finite() or costo < 0:
            raise ValueError("El costo diario del destino no puede ser negativo.")
        cupos_maximos = int(datos.get("cupos_maximos", capacidad_maxima_servicio))
        if cupos_maximos < 1 or cupos_maximos > capacidad_maxima_servicio:
            raise ValueError(
                "Los cupos de cada destino deben ser positivos y no superar "
                "la capacidad máxima del servicio."
            )
        cursor.execute(
            "SELECT activo FROM destinos WHERE id_destino = %s FOR UPDATE",
            (id_destino,),
        )
        destino = cursor.fetchone()
        if destino is None or not bool(destino[0]):
            raise ValueError("Todos los destinos del paquete deben estar habilitados.")
        fecha = inicio
        while fecha <= termino:
            cursor.execute(
                """
                SELECT COALESCE(
                           SUM(COALESCE(rc.cantidad_cupos, r.cantidad_cupos)),
                           0
                       ) AS ocupados
                FROM reservas AS r
                LEFT JOIN reservas_cupos_fecha AS rc
                  ON rc.id_reserva = r.id_reserva
                 AND rc.fecha = %s
                 AND rc.activo = TRUE
                WHERE (r.id_servicio = %s OR EXISTS (
                    SELECT 1 FROM reservas_paquetes_servicios AS rps
                    WHERE rps.id_reserva = r.id_reserva
                      AND rps.id_servicio = %s AND rps.activo = TRUE
                ))
                  AND r.estado IN ('CONFIRMADA', 'POR CONFIRMAR')
                  AND r.fecha_inicio <= %s
                  AND r.fecha_fin >= %s
                  AND (NOT EXISTS (SELECT 1 FROM reservas_cupos_fecha AS rcf
                                   WHERE rcf.id_reserva = r.id_reserva AND rcf.activo = TRUE)
                       OR rc.id_reserva IS NOT NULL)
                """,
                (fecha, id_servicio, id_servicio, fecha, fecha),
            )
            ocupados = int(cursor.fetchone()[0])
            if cupos_maximos < ocupados:
                raise ValueError(
                    f"El destino no puede tener {cupos_maximos} cupos el "
                    f"{fecha:%d-%m-%Y}; hay {ocupados} reservados."
                )
            fecha += timedelta(days=1)
        asociacion = ServicioDestino(
            id_servicio=id_servicio, id_destino=id_destino, fecha_inicio=inicio,
            fecha_fin=termino, cupos_maximos=cupos_maximos,
            costo_diario_por_persona=costo,
        )
        cursor.execute(
            """
            INSERT INTO servicios_destinos (
                id_servicio, id_destino, fecha_inicio, fecha_fin,
                cupos_maximos, costo_diario_por_persona, activo
            ) VALUES (%s, %s, %s, %s, %s, %s, TRUE)
            ON DUPLICATE KEY UPDATE
                fecha_inicio = VALUES(fecha_inicio),
                fecha_fin = VALUES(fecha_fin),
                cupos_maximos = VALUES(cupos_maximos),
                costo_diario_por_persona = VALUES(costo_diario_por_persona),
                activo = TRUE
            """,
            (asociacion.getIdServicio(), asociacion.getIdDestino(),
             asociacion.getFechaInicio(), asociacion.getFechaFin(),
             asociacion.getCuposMaximos(), asociacion.getCostoDiarioPorPersona()),
        )


def _guardar_cupos_por_fecha(
    cursor: Any,
    id_servicio: int,
    fecha_inicio: date,
    fecha_fin: date,
    cupos_por_fecha: Mapping[date, int] | None,
) -> None:
    if not cupos_por_fecha:
        return
    cursor.execute(
        "SELECT capacidad_maxima FROM servicios_turisticos WHERE id_servicio = %s",
        (id_servicio,),
    )
    servicio = cursor.fetchone()
    if servicio is None:
        raise LookupError(f"No existe el servicio {id_servicio}.")
    capacidad_maxima = int(servicio[0])
    for fecha, cupos in cupos_por_fecha.items():
        if fecha < fecha_inicio or fecha > fecha_fin:
            continue
        if cupos < 0:
            raise ValueError("Los cupos diarios no pueden ser negativos.")
        if cupos > capacidad_maxima:
            raise ValueError(
                f"Los cupos de {fecha:%d-%m-%Y} no pueden superar "
                f"la capacidad máxima de {capacidad_maxima}."
            )
        cursor.execute(
            """
            SELECT COALESCE(
                       SUM(COALESCE(rc.cantidad_cupos, r.cantidad_cupos)),
                       0
                   ) AS ocupados
            FROM reservas AS r
            LEFT JOIN reservas_cupos_fecha AS rc
              ON rc.id_reserva = r.id_reserva
             AND rc.fecha = %s
             AND rc.activo = TRUE
            WHERE (r.id_servicio = %s OR EXISTS (
                SELECT 1 FROM reservas_paquetes_servicios AS rps
                WHERE rps.id_reserva = r.id_reserva
                  AND rps.id_servicio = %s AND rps.activo = TRUE
            ))
              AND r.estado IN ('CONFIRMADA', 'POR CONFIRMAR')
              AND r.fecha_inicio <= %s
              AND r.fecha_fin >= %s
              AND (NOT EXISTS (SELECT 1 FROM reservas_cupos_fecha AS rcf
                               WHERE rcf.id_reserva = r.id_reserva AND rcf.activo = TRUE)
                   OR rc.id_reserva IS NOT NULL)
            """,
            (fecha, id_servicio, id_servicio, fecha, fecha),
        )
        ocupados = int(cursor.fetchone()[0])
        if cupos < ocupados:
            raise ValueError(
                f"No puedes asignar {cupos} cupos para {fecha:%d-%m-%Y}; "
                f"ya hay {ocupados} confirmados."
            )
        cupo_fecha = ServicioTuristicoCupoFecha(
            id_servicio=id_servicio, fecha=fecha, cupos_maximos=cupos,
        )
        cursor.execute(
            """
            INSERT INTO servicios_turisticos_cupos_fecha (
                id_servicio, fecha, cupos_maximos
            )
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE cupos_maximos = VALUES(cupos_maximos)
            """,
            (cupo_fecha.getIdServicio(), cupo_fecha.getFecha(), cupo_fecha.getCuposMaximos()),
        )


def crear_servicio(
    connection: MySQLConnection,
    nombre: str,
    descripcion: str,
    horario: str,
    fecha_inicio_disponibilidad: date,
    fecha_fin_disponibilidad: date,
    capacidad_maxima: int,
    activo: bool = True,
    id_tarifa: int | None = None,
    descuento_porcentaje: Decimal = Decimal("0"),
    cupos_por_fecha: Mapping[date, int] | None = None,
    destinos: Mapping[int, Mapping[str, Any]] | None = None,
) -> int:
    if fecha_fin_disponibilidad < fecha_inicio_disponibilidad:
        raise ValueError("La fecha final del servicio no puede ser anterior a la inicial.")
    if id_tarifa is None:
        raise ValueError("Selecciona una tarifa existente.")
    if not destinos:
        raise ValueError("Un servicio debe tener al menos un destino asociado.")
    descuento_porcentaje = validar_porcentaje(descuento_porcentaje)
    if descuento_porcentaje > 0 and len(destinos) < 2:
        raise ValueError("El descuento solo se puede usar con dos o más destinos.")

    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO servicios_turisticos (
                codigo, nombre, descripcion, horario,
                fecha_inicio_disponibilidad, fecha_fin_disponibilidad,
                capacidad_maxima, cupos_disponibles, activo, id_tarifa,
                descuento_porcentaje
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                str(uuid4()),
                nombre,
                descripcion,
                horario,
                fecha_inicio_disponibilidad,
                fecha_fin_disponibilidad,
                capacidad_maxima,
                capacidad_maxima,
                activo,
                id_tarifa,
                descuento_porcentaje,
            ),
        )
        id_servicio = required_insert_id(cursor.lastrowid, "servicios_turisticos")
        _guardar_cupos_por_fecha(
            cursor,
            id_servicio,
            fecha_inicio_disponibilidad,
            fecha_fin_disponibilidad,
            cupos_por_fecha,
        )
        _guardar_destinos_servicio(
            cursor,
            id_servicio,
            fecha_inicio_disponibilidad,
            fecha_fin_disponibilidad,
            capacidad_maxima,
            int(id_tarifa),
            destinos,
        )
        connection.commit()
        return id_servicio
    except (Error, LookupError, ValueError, RuntimeError):
        connection.rollback()
        raise
    finally:
        cursor.close()


def obtener_servicio(connection: MySQLConnection, id_servicio: int) -> Row | None:
    return fetch_one(
        connection,
        """
        SELECT s.*,
               CONCAT(t.temporada, ' - ', t.precio_por_dia, '/dia') AS tarifa,
               t.activa AS tarifa_activa,
               (SELECT GROUP_CONCAT(
                           CONCAT(
                               d.nombre, ' (',
                               DATE_FORMAT(sd.fecha_inicio, '%d-%m-%Y'), ' a ',
                               DATE_FORMAT(sd.fecha_fin, '%d-%m-%Y'), ': $',
                               sd.cupos_maximos, ' cupos; $',
                               sd.costo_diario_por_persona, '/persona/dia)'
                           ) ORDER BY d.nombre SEPARATOR '; '
                )
                FROM servicios_destinos AS sd
                JOIN destinos AS d ON d.id_destino = sd.id_destino AND d.activo = TRUE
                WHERE sd.id_servicio = s.id_servicio AND sd.activo = TRUE) AS destinos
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
               CONCAT(t.temporada, ' - ', t.precio_por_dia, '/dia') AS tarifa,
               t.activa AS tarifa_activa,
               (SELECT GROUP_CONCAT(
                           CONCAT(
                               d.nombre, ' (',
                               DATE_FORMAT(sd.fecha_inicio, '%d-%m-%Y'), ' a ',
                               DATE_FORMAT(sd.fecha_fin, '%d-%m-%Y'), ': $',
                               sd.cupos_maximos, ' cupos; $',
                               sd.costo_diario_por_persona, '/persona/dia)'
                           ) ORDER BY d.nombre SEPARATOR '; '
                )
                FROM servicios_destinos AS sd
                JOIN destinos AS d ON d.id_destino = sd.id_destino AND d.activo = TRUE
                WHERE sd.id_servicio = s.id_servicio AND sd.activo = TRUE) AS destinos
        FROM servicios_turisticos AS s
        LEFT JOIN tarifas AS t ON t.id_tarifa = s.id_tarifa
        ORDER BY s.id_servicio
        """,
    )


def desactivar_servicios_incompletos(connection: MySQLConnection) -> None:
    """Desactiva servicios que no pueden ofrecerse en una reserva."""
    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            UPDATE servicios_turisticos AS s
            LEFT JOIN tarifas AS t ON t.id_tarifa = s.id_tarifa
            SET s.activo = FALSE
            WHERE s.activo = TRUE
              AND (
                  s.id_tarifa IS NULL
                  OR t.id_tarifa IS NULL
                  OR t.activa = FALSE
                  OR s.fecha_inicio_disponibilidad IS NULL
                  OR s.fecha_fin_disponibilidad IS NULL
                  OR s.fecha_fin_disponibilidad < s.fecha_inicio_disponibilidad
                  OR NOT EXISTS (
                      SELECT 1
                      FROM servicios_destinos AS sd
                      JOIN destinos AS d ON d.id_destino = sd.id_destino
                      WHERE sd.id_servicio = s.id_servicio
                        AND sd.activo = TRUE
                        AND d.activo = TRUE
                  )
              )
            """
        )
        connection.commit()
    except Error:
        connection.rollback()
        raise
    finally:
        cursor.close()


def actualizar_servicio(
    connection: MySQLConnection,
    id_servicio: int,
    nombre: str,
    descripcion: str,
    horario: str,
    fecha_inicio_disponibilidad: date,
    fecha_fin_disponibilidad: date,
    capacidad_maxima: int,
    activo: bool,
    id_tarifa: int | None = None,
    descuento_porcentaje: Decimal = Decimal("0"),
    cupos_por_fecha: Mapping[date, int] | None = None,
    destinos: Mapping[int, Mapping[str, Any]] | None = None,
) -> Row:
    if fecha_fin_disponibilidad < fecha_inicio_disponibilidad:
        raise ValueError("La fecha final del servicio no puede ser anterior a la inicial.")
    if id_tarifa is None:
        raise ValueError("Selecciona una tarifa existente.")
    descuento_porcentaje = validar_porcentaje(descuento_porcentaje)
    if descuento_porcentaje > 0 and destinos is not None and len(destinos) < 2:
        raise ValueError("El descuento solo se puede usar con dos o más destinos.")

    cursor = connection.cursor()
    try:
        if descuento_porcentaje > 0 and destinos is None:
            cursor.execute(
                "SELECT COUNT(*) FROM servicios_destinos WHERE id_servicio = %s AND activo = TRUE",
                (id_servicio,),
            )
            destination_count = int(cursor.fetchone()[0])
            if destination_count < 2:
                raise ValueError("El descuento solo se puede usar con dos o más destinos.")
        cursor.execute(
            "SELECT capacidad_maxima FROM servicios_turisticos WHERE id_servicio = %s FOR UPDATE",
            (id_servicio,),
        )
        if cursor.fetchone() is None:
            raise LookupError(f"No existe el registro {id_servicio} en servicios_turisticos.")
        cursor.execute(
            """
            SELECT COUNT(*) AS fuera_de_rango
            FROM reservas
            WHERE id_servicio = %s
              AND fecha_fin >= CURDATE()
              AND estado IN ('CONFIRMADA', 'POR CONFIRMAR')
              AND (
                    fecha_inicio < %s
                    OR fecha_fin > %s
              )
            """,
            (id_servicio, fecha_inicio_disponibilidad, fecha_fin_disponibilidad),
        )
        if int(cursor.fetchone()[0]) > 0:
            raise ValueError(
                "El rango no puede excluir fechas de reservas existentes."
            )
        cursor.execute(
            """
            UPDATE servicios_turisticos
            SET nombre = %s, descripcion = %s, horario = %s,
                fecha_inicio_disponibilidad = %s,
                fecha_fin_disponibilidad = %s, capacidad_maxima = %s,
                cupos_disponibles = %s, activo = %s, id_tarifa = %s,
                descuento_porcentaje = %s
            WHERE id_servicio = %s
            """,
            (
                nombre,
                descripcion,
                horario,
                fecha_inicio_disponibilidad,
                fecha_fin_disponibilidad,
                capacidad_maxima,
                capacidad_maxima,
                activo,
                id_tarifa,
                descuento_porcentaje,
                id_servicio,
            ),
        )
        if cursor.rowcount != 1:
            raise LookupError(f"No existe el registro {id_servicio} en servicios_turisticos.")
        _guardar_cupos_por_fecha(
            cursor,
            id_servicio,
            fecha_inicio_disponibilidad,
            fecha_fin_disponibilidad,
            cupos_por_fecha,
        )
        _guardar_destinos_servicio(
            cursor,
            id_servicio,
            fecha_inicio_disponibilidad,
            fecha_fin_disponibilidad,
            capacidad_maxima,
            int(id_tarifa),
            destinos,
        )
        connection.commit()
    except (Error, LookupError, ValueError):
        connection.rollback()
        raise
    finally:
        cursor.close()
    return require_updated_row(
        obtener_servicio(connection, id_servicio),
        "servicios_turisticos",
        id_servicio,
    )


def eliminar_servicio(connection: MySQLConnection, id_servicio: int) -> None:
    rowcount, _ = execute_write(
        connection,
        "UPDATE servicios_turisticos SET activo = FALSE WHERE id_servicio = %s",
        (id_servicio,),
    )
    if rowcount == 0 and obtener_servicio(connection, id_servicio) is None:
        raise LookupError(f"No existe el registro {id_servicio} en servicios_turisticos.")
