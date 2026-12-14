from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Literal
from uuid import uuid4

from mysql.connector import Error, MySQLConnection
from modelos import ReservaCupoPersona, ReservaPaqueteServicio, ReservaCupoFecha
from cruds.descuentos import validar_porcentaje
from rut import mostrar_rut_guardado, rut_de_pasajero
from cruds import crud_pagos

from cruds._db import (
    Row,
    fetch_all,
    fetch_one,
    require_updated_row,
    required_insert_id,
)


EstadoReserva = Literal[
    "CONFIRMADA",
    "POR CONFIRMAR",
    "CANCELADA",
    "FINALIZADA",
]


def asegurar_esquema_datos_pasajeros(connection: MySQLConnection) -> None:
    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = DATABASE()
              AND table_name = 'reservas'
              AND column_name IN ('cantidad_menores', 'detalles_pasajeros')
            """
        )
        columns = {str(row[0]) for row in cursor.fetchall()}
        if "cantidad_menores" not in columns:
            cursor.execute(
                "ALTER TABLE reservas ADD COLUMN cantidad_menores INT UNSIGNED NOT NULL DEFAULT 0"
            )
        if "detalles_pasajeros" not in columns:
            cursor.execute(
                "ALTER TABLE reservas ADD COLUMN detalles_pasajeros TEXT NULL"
            )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS reservas_cupos_personas (
                id_reserva INT NOT NULL,
                numero_cupo INT UNSIGNED NOT NULL,
                nombre VARCHAR(100) NULL,
                apellido VARCHAR(100) NULL,
                documento VARCHAR(40) NULL,
                PRIMARY KEY (id_reserva, numero_cupo),
                CONSTRAINT fk_reserva_cupo_persona
                    FOREIGN KEY (id_reserva) REFERENCES reservas(id_reserva)
                    ON UPDATE CASCADE ON DELETE CASCADE
            )
            """
        )
        connection.commit()
    except Error:
        connection.rollback()
        raise
    finally:
        cursor.close()


def _guardar_info_cupos(
    cursor: Any, id_reserva: int, pasajeros: list[dict[str, str]] | None
) -> None:
    if not pasajeros:
        return
    for numero, pasajero in enumerate(pasajeros, start=1):
        cupo = ReservaCupoPersona(
            id_reserva=id_reserva, numero_cupo=numero,
            nombre=pasajero.get("nombre", "").strip() or None,
            apellido=pasajero.get("apellido", "").strip() or None,
            documento=rut_de_pasajero(pasajero.get("documento") or "", numero),
        )
        cursor.execute(
            """
            INSERT INTO reservas_cupos_personas
                (id_reserva, numero_cupo, nombre, apellido, documento)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                cupo.getIdReserva(), cupo.getNumeroCupo(), cupo.getNombre(),
                cupo.getApellido(), cupo.getDocumento(),
            ),
        )


def obtener_info_cupos(
    connection: MySQLConnection, id_reserva: int
) -> list[Row]:
    filas = fetch_all(
        connection,
        """
        SELECT numero_cupo, nombre, apellido, documento
        FROM reservas_cupos_personas
        WHERE id_reserva = %s
        ORDER BY numero_cupo
        """,
        (id_reserva,),
    )
    for fila in filas:
        if fila.get("documento"):
            fila["documento"] = mostrar_rut_guardado(fila["documento"])
    return [ReservaCupoPersona.from_mapping(fila) for fila in filas]


def _fechas_incluidas(fecha_inicio: date, fecha_fin: date) -> list[date]:
    if fecha_fin < fecha_inicio:
        raise ValueError("La fecha final no puede ser anterior a la fecha inicial.")
    dias = (fecha_fin - fecha_inicio).days
    return [
        fecha_inicio.fromordinal(fecha_inicio.toordinal() + offset)
        for offset in range(dias + 1)
    ]


def _cupos_disponibles_dia(
    cursor: Any,
    id_servicio: int,
    fecha: date,
    id_reserva_excluida: int | None = None,
) -> int:
    exclusion = "AND r.id_reserva <> %s" if id_reserva_excluida is not None else ""
    params: tuple[object, ...] = (fecha, fecha, fecha, fecha)
    if id_reserva_excluida is not None:
        params += (id_reserva_excluida,)
    params += (fecha, id_servicio)
    cursor.execute(
        f"""
        SELECT GREATEST(
                   COALESCE(c.cupos_maximos, s.capacidad_maxima)
                   - COALESCE(SUM(COALESCE(rc.cantidad_cupos, r.cantidad_cupos)), 0),
                   0
               ) AS cupos_disponibles,
               s.fecha_inicio_disponibilidad,
               s.fecha_fin_disponibilidad
        FROM servicios_turisticos AS s
        LEFT JOIN servicios_turisticos_cupos_fecha AS c
          ON c.id_servicio = s.id_servicio
         AND c.fecha = %s
        LEFT JOIN reservas AS r
          ON (r.id_servicio = s.id_servicio OR EXISTS (
              SELECT 1 FROM reservas_paquetes_servicios AS rps
              WHERE rps.id_reserva = r.id_reserva
                AND rps.id_servicio = s.id_servicio AND rps.activo = TRUE
          ))
         AND r.estado IN ('CONFIRMADA', 'POR CONFIRMAR')
         AND r.fecha_inicio <= %s
         AND r.fecha_fin >= %s
         AND (
             NOT EXISTS (
                 SELECT 1 FROM reservas_cupos_fecha AS rcx
                 WHERE rcx.id_reserva = r.id_reserva AND rcx.activo = TRUE
             )
             OR EXISTS (
                 SELECT 1 FROM reservas_cupos_fecha AS rcx
                 WHERE rcx.id_reserva = r.id_reserva
                   AND rcx.fecha = %s AND rcx.activo = TRUE
             )
         )
         {exclusion}
        LEFT JOIN reservas_cupos_fecha AS rc
          ON rc.id_reserva = r.id_reserva
         AND rc.fecha = %s
         AND rc.activo = TRUE
        WHERE s.id_servicio = %s
        GROUP BY s.capacidad_maxima, c.cupos_maximos,
                 s.fecha_inicio_disponibilidad, s.fecha_fin_disponibilidad
        """,
        params,
    )
    row = cursor.fetchone()
    if row is None:
        raise LookupError(f"No existe el servicio {id_servicio}.")
    if (
        fecha < row["fecha_inicio_disponibilidad"]
        or fecha > row["fecha_fin_disponibilidad"]
    ):
        raise ValueError(
            "El servicio está disponible entre "
            f"{row['fecha_inicio_disponibilidad']:%d-%m-%Y} y "
            f"{row['fecha_fin_disponibilidad']:%d-%m-%Y}."
        )
    # Read the per-date capacity independently of the reservation aggregate.
    # This keeps an explicitly configured daily limit authoritative even when
    # the service has no reservations yet (or the legacy aggregate has no row).
    cursor.execute(
        """
        SELECT cupos_maximos
        FROM servicios_turisticos_cupos_fecha
        WHERE id_servicio = %s AND fecha = %s
        """,
        (id_servicio, fecha),
    )
    daily_capacity = cursor.fetchone()
    if daily_capacity is not None:
        daily_capacity_value = int(daily_capacity["cupos_maximos"])
        row["cupos_disponibles"] = min(
            int(row["cupos_disponibles"]), daily_capacity_value
        )
    exclusion_destino = "AND r.id_reserva <> %s" if id_reserva_excluida is not None else ""
    params_destino: tuple[object, ...] = (fecha, fecha, fecha, fecha)
    if id_reserva_excluida is not None:
        params_destino += (id_reserva_excluida,)
    params_destino += (id_servicio, fecha, fecha)
    cursor.execute(
        f"""
        SELECT MIN(
                   GREATEST(
                       sd.cupos_maximos - COALESCE((
                           SELECT SUM(COALESCE(rc.cantidad_cupos, r.cantidad_cupos))
                           FROM reservas AS r
                           LEFT JOIN reservas_cupos_fecha AS rc
                             ON rc.id_reserva = r.id_reserva
                            AND rc.fecha = %s
                            AND rc.activo = TRUE
                           WHERE (r.id_servicio = sd.id_servicio
                             OR EXISTS (
                                SELECT 1 FROM reservas_paquetes_servicios AS rps
                                WHERE rps.id_reserva = r.id_reserva
                                  AND rps.id_servicio = sd.id_servicio
                                  AND rps.activo = TRUE
                             ))
                             AND r.estado IN ('CONFIRMADA', 'POR CONFIRMAR')
                             AND r.fecha_inicio <= %s
                             AND r.fecha_fin >= %s
                             AND (
                                 NOT EXISTS (
                                     SELECT 1 FROM reservas_cupos_fecha AS rcx
                                     WHERE rcx.id_reserva = r.id_reserva
                                       AND rcx.activo = TRUE
                                 )
                                 OR EXISTS (
                                     SELECT 1 FROM reservas_cupos_fecha AS rcx
                                     WHERE rcx.id_reserva = r.id_reserva
                                       AND rcx.fecha = %s AND rcx.activo = TRUE
                                 )
                             )
                             {exclusion_destino}
                       ), 0),
                       0
                   )
               ) AS cupos_destino
        FROM servicios_destinos AS sd
        WHERE sd.id_servicio = %s
          AND sd.activo = TRUE
          AND sd.fecha_inicio <= %s
          AND sd.fecha_fin >= %s
        """,
        params_destino,
    )
    destino_row = cursor.fetchone()
    cupos_destino = destino_row["cupos_destino"] if destino_row else None
    if cupos_destino is None:
        return int(row["cupos_disponibles"])
    return min(int(row["cupos_disponibles"]), int(cupos_destino))


def _validar_paquete_en_rango(
    cursor: Any, id_servicio: int, fecha_inicio: date, fecha_fin: date
) -> None:
    cursor.execute(
        """
        SELECT COUNT(*) AS destinos_fuera_fecha
        FROM servicios_destinos
        WHERE id_servicio = %s AND activo = TRUE
          AND (fecha_fin < %s OR fecha_inicio > %s)
        """,
        (id_servicio, fecha_inicio, fecha_fin),
    )
    if int(cursor.fetchone()["destinos_fuera_fecha"]) > 0:
        raise ValueError(
            "El paquete no esta disponible en las fechas elegidas; "
            "uno o mas destinos no coinciden con el rango de la reserva."
        )


def _costo_destinos_dia(
    cursor: Any, id_servicio: int, fecha: date, tarifa_base: Decimal
) -> Decimal:
    cursor.execute(
        """
        SELECT COALESCE(SUM(sd.costo_diario_por_persona), 0) AS costo_destinos,
               s.descuento_porcentaje,
               (SELECT COUNT(*)
                FROM servicios_destinos AS todos
                WHERE todos.id_servicio = s.id_servicio AND todos.activo = TRUE)
                   AS cantidad_destinos
        FROM servicios_turisticos AS s
        LEFT JOIN servicios_destinos AS sd
          ON sd.id_servicio = s.id_servicio AND sd.activo = TRUE
         AND sd.fecha_inicio <= %s AND sd.fecha_fin >= %s
        WHERE s.id_servicio = %s
        GROUP BY s.id_servicio, s.descuento_porcentaje
        """,
        (fecha, fecha, id_servicio),
    )
    row = cursor.fetchone()
    if row is None:
        return Decimal("0")
    cost = Decimal(str(row["costo_destinos"]))
    if cost <= 0:
        cost = tarifa_base
    if int(row["cantidad_destinos"] or 0) > 1:
        cost = aplicar_descuento_paquete(
            cost, Decimal(str(row["descuento_porcentaje"] or 0)),
            int(row["cantidad_destinos"]),
        )
    return cost


def aplicar_descuento_paquete(
    costo: Decimal, descuento_porcentaje: Decimal, cantidad_destinos: int
) -> Decimal:
    descuento_porcentaje = validar_porcentaje(descuento_porcentaje)
    try:
        costo = Decimal(str(costo))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("El costo debe ser un monto no negativo.") from exc
    if not costo.is_finite() or costo < 0:
        raise ValueError("El costo debe ser un monto no negativo.")
    if cantidad_destinos < 2 or descuento_porcentaje <= 0:
        return costo
    return (costo * (Decimal("100") - descuento_porcentaje) / Decimal("100")).quantize(
        Decimal("0.01")
    )


def _tarifa_paquete_dia(
    cursor: Any, id_servicio: int, fecha: date, tarifa_base: Decimal
) -> Decimal:
    return _costo_destinos_dia(cursor, id_servicio, fecha, tarifa_base)


def _servicios_de_paquete(cursor: Any, id_paquete: int) -> tuple[Decimal, list[Row]]:
    cursor.execute(
        """SELECT p.descuento_porcentaje AS descuento_paquete,
                  p.activo AS paquete_activo,
                  ps.id_servicio, ps.descuento_porcentaje,
                  t.precio_por_dia AS tarifa_diaria
           FROM paquetes_turisticos AS p
           JOIN paquetes_turisticos_servicios AS ps
             ON ps.id_paquete = p.id_paquete AND ps.activo = TRUE
           JOIN servicios_turisticos AS s
             ON s.id_servicio = ps.id_servicio AND s.activo = TRUE
           JOIN tarifas AS t ON t.id_tarifa = s.id_tarifa AND t.activa = TRUE
           WHERE p.id_paquete = %s AND p.activo = TRUE
           ORDER BY ps.id_servicio""",
        (id_paquete,),
    )
    rows = cursor.fetchall()
    if not rows:
        raise ValueError("El paquete no existe, está inactivo o no tiene servicios activos.")
    return Decimal(str(rows[0]["descuento_paquete"] or 0)), rows


def _precio_paquete_dia(
    cursor: Any, servicios: list[Row], fecha: date, descuento_paquete: Decimal
) -> Decimal:
    subtotal = sum(
        (
            aplicar_descuento_paquete(
                _tarifa_paquete_dia(
                    cursor,
                    int(servicio["id_servicio"]),
                    fecha,
                    Decimal(str(servicio["tarifa_diaria"])),
                ),
                Decimal(str(servicio["descuento_porcentaje"] or 0)),
                2,
            )
            for servicio in servicios
        ),
        Decimal("0"),
    )
    return aplicar_descuento_paquete(subtotal, descuento_paquete, 2)


def _validar_cupos_servicios(
    cursor: Any,
    service_ids: list[int],
    fechas: list[date],
    cantidades: dict[date, int],
    estado: EstadoReserva,
    id_reserva: int | None = None,
) -> None:
    for service_id in service_ids:
        _validar_paquete_en_rango(cursor, service_id, fechas[0], fechas[-1])
        for fecha in fechas:
            disponibles = _cupos_disponibles_dia(
                cursor, service_id, fecha, id_reserva
            )
            cantidad = cantidades[fecha]
            if cantidad > disponibles:
                raise ValueError(
                    f"Solo quedan {disponibles} cupos para {fecha:%d-%m-%Y} "
                    f"en el servicio {service_id}; solicitaste {cantidad}."
                )


def _guardar_lineas_paquete(
    cursor: Any, id_reserva: int, servicios: list[Row]
) -> None:
    for servicio in servicios:
        linea = ReservaPaqueteServicio(
            id_reserva=id_reserva, id_servicio=int(servicio["id_servicio"]),
            tarifa_diaria_congelada=Decimal(str(servicio["tarifa_diaria"])),
            descuento_porcentaje=Decimal(str(servicio["descuento_porcentaje"] or 0)),
        )
        cursor.execute(
            """INSERT INTO reservas_paquetes_servicios
               (id_reserva, id_servicio, tarifa_diaria_congelada,
                descuento_porcentaje, activo)
               VALUES (%s, %s, %s, %s, TRUE)
               ON DUPLICATE KEY UPDATE
                   tarifa_diaria_congelada = VALUES(tarifa_diaria_congelada),
                   descuento_porcentaje = VALUES(descuento_porcentaje), activo = TRUE""",
            (
                linea.getIdReserva(), linea.getIdServicio(),
                linea.getTarifaDiariaCongelada(), linea.getDescuentoPorcentaje(),
            ),
        )


def obtener_reservas_sin_pagar(connection: MySQLConnection, id_cliente: int) -> list[Row]:
    """Reservas pendientes cuyo pago registrado no cubre el total."""
    return fetch_all(
        connection,
        """
        SELECT r.id_reserva, r.codigo_trazabilidad, r.total_calculado,
               COALESCE(p.monto, 0) AS monto_pagado
        FROM reservas AS r
        LEFT JOIN pagos_reserva AS p ON p.id_reserva = r.id_reserva
        WHERE r.id_cliente = %s AND r.estado = 'POR CONFIRMAR'
          AND COALESCE(p.monto, 0) < r.total_calculado
        ORDER BY r.id_reserva
        """,
        (id_cliente,),
    )


def _verificar_cliente_sin_deuda(cursor: Any, id_cliente: int) -> None:
    """Serializa las nuevas reservas del cliente y consulta su deuda actual."""
    cursor.execute("SELECT id_cliente FROM clientes WHERE id_cliente = %s FOR UPDATE", (id_cliente,))
    if cursor.fetchone() is None:
        raise LookupError("No existe el cliente seleccionado.")
    # Una lectura con bloqueo evita depender de una instantánea anterior de la
    # interfaz y mantiene la comprobación dentro de la transacción de creación.
    cursor.execute(
        """
        SELECT r.id_reserva
        FROM reservas AS r
        LEFT JOIN pagos_reserva AS p ON p.id_reserva = r.id_reserva
        WHERE r.id_cliente = %s AND r.estado = 'POR CONFIRMAR'
          AND COALESCE(p.monto, 0) < r.total_calculado
        LIMIT 1 FOR UPDATE
        """,
        (id_cliente,),
    )
    if cursor.fetchone() is not None:
        raise ValueError(
            "El cliente tiene una reserva POR CONFIRMAR sin pagar. "
            "Debe pagarla antes de realizar otra reserva."
        )


def crear_reserva(
    connection: MySQLConnection,
    id_cliente: int,
    id_servicio: int,
    id_tarifa: int,
    id_empleado: int,
    fecha_inicio: date,
    fecha_fin: date | None,
    cantidad_cupos: int,
    tarifa_congelada: Decimal,
    total_calculado: Decimal,
    estado: EstadoReserva = "POR CONFIRMAR",
    codigo_trazabilidad: str | None = None,
    cupos_por_fecha: dict[date, int] | None = None,
    id_paquete: int | None = None,
    cantidad_menores: int = 0,
    detalles_pasajeros: str | None = None,
    pasajeros: list[dict[str, str]] | None = None,
    medio_pago: str | None = None,
    tipo_pagador: str | None = None,
    id_empleado_pago: int | None = None,
    monto_esperado_pago: Decimal | None = None,
) -> int:
    fecha_fin = fecha_fin or fecha_inicio
    if cupos_por_fecha:
        fechas_reservadas = sorted(cupos_por_fecha)
        if any(
            fecha < fecha_inicio or fecha > fecha_fin for fecha in fechas_reservadas
        ):
            raise ValueError("Las fechas seleccionadas deben estar dentro del rango de la reserva.")
    else:
        fechas_reservadas = _fechas_incluidas(fecha_inicio, fecha_fin)
    cantidades_por_fecha = {
        fecha: int((cupos_por_fecha or {}).get(fecha, cantidad_cupos))
        for fecha in fechas_reservadas
    }
    if any(cantidad < 1 for cantidad in cantidades_por_fecha.values()):
        raise ValueError("Cada fecha debe tener al menos un cupo reservado.")
    if cantidad_menores < 0 or cantidad_menores > min(cantidades_por_fecha.values()):
        raise ValueError("La cantidad de menores debe estar entre 0 y los cupos reservados por día.")
    if codigo_trazabilidad is None:
        codigo_trazabilidad = str(uuid4())

    cursor = connection.cursor(dictionary=True)
    try:
        if estado not in {"POR CONFIRMAR", "CONFIRMADA"}:
            raise ValueError("Una reserva nueva debe estar por confirmar o confirmada.")
        if estado == "CONFIRMADA" and not medio_pago:
            raise ValueError("Debes registrar el pago antes de confirmar la reserva.")
        if medio_pago and estado not in {"POR CONFIRMAR", "CONFIRMADA"}:
            raise ValueError("Solo se puede registrar un pago para una reserva activa.")
        _verificar_cliente_sin_deuda(cursor, id_cliente)
        estado_inicial = "POR CONFIRMAR" if estado == "CONFIRMADA" else estado
        if (id_paquete is None) == (id_servicio is None):
            raise ValueError("Selecciona un servicio individual o un paquete turístico.")
        package_services: list[Row] = []
        package_discount = Decimal("0")
        if id_paquete is not None:
            if id_tarifa is not None:
                raise ValueError("La tarifa del paquete se calcula desde sus servicios.")
            package_discount, package_services = _servicios_de_paquete(cursor, id_paquete)
            service_ids = [int(row["id_servicio"]) for row in package_services]
        else:
            if id_tarifa is None:
                raise ValueError("Selecciona una tarifa para el servicio.")
            service_ids = [int(id_servicio)]

        for service_id in service_ids:
            cursor.execute(
                "SELECT capacidad_maxima FROM servicios_turisticos WHERE id_servicio = %s FOR UPDATE",
                (service_id,),
            )
            if cursor.fetchone() is None:
                raise LookupError(f"No existe el servicio {service_id}.")
        _validar_cupos_servicios(
            cursor,
            service_ids,
            fechas_reservadas,
            cantidades_por_fecha,
            estado,
        )
        if id_paquete is None:
            precio_por_fecha = {
                fecha: _tarifa_paquete_dia(
                    cursor, int(id_servicio), fecha, tarifa_congelada
                )
                for fecha in fechas_reservadas
            }
        else:
            precio_por_fecha = {
                fecha: _precio_paquete_dia(
                    cursor, package_services, fecha, package_discount
                )
                for fecha in fechas_reservadas
            }
            tarifa_congelada = precio_por_fecha[fechas_reservadas[0]]
        total_calculado = sum(
            precio_por_fecha[fecha] * cantidad
            for fecha, cantidad in cantidades_por_fecha.items()
        )
        if tarifa_congelada <= 0 or total_calculado <= 0:
            raise ValueError("La reserva debe tener una tarifa y un total mayores que cero. Revisa los descuentos aplicados.")
        if medio_pago and (monto_esperado_pago is None or Decimal(str(monto_esperado_pago)) != total_calculado):
            raise ValueError("El total cambió. Revisa nuevamente el monto antes de pagar.")

        insert_con_paquete = """
            INSERT INTO reservas (
                codigo_trazabilidad, id_cliente, id_servicio, id_tarifa, id_paquete,
                id_empleado, fecha_inicio, fecha_fin, cantidad_cupos,
                tarifa_congelada, total_calculado, estado,
                cantidad_menores, detalles_pasajeros
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
        insert_sin_paquete = """
            INSERT INTO reservas (
                codigo_trazabilidad, id_cliente, id_servicio, id_tarifa,
                id_empleado, fecha_inicio, fecha_fin, cantidad_cupos,
                tarifa_congelada, total_calculado, estado,
                cantidad_menores, detalles_pasajeros
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
        try:
            cursor.execute(
                insert_con_paquete,
                (
                    codigo_trazabilidad,
                    id_cliente,
                    id_servicio,
                    id_tarifa,
                    id_paquete,
                    id_empleado,
                    fecha_inicio,
                    fecha_fin,
                    max(cantidades_por_fecha.values()),
                    tarifa_congelada,
                    total_calculado,
                    estado_inicial,
                    cantidad_menores,
                    detalles_pasajeros,
                ),
            )
        except Error as exc:
            if getattr(exc, "errno", None) == 1054:
                raise ValueError(
                    "La base de datos todavía no tiene la columna id_paquete. "
                    "Ejecuta schemasa/migracion_paquetes_reservas.sql y vuelve a intentar."
                ) from exc
            # Bases antiguas pueden conservar id_servicio como NOT NULL.
            # En ese caso usamos el primer servicio del paquete como valor
            # compatible, manteniendo también el id_paquete y sus líneas.
            if id_paquete is None:
                cursor.execute(
                    insert_sin_paquete,
                    (
                        codigo_trazabilidad,
                        id_cliente,
                        id_servicio,
                        id_tarifa,
                        id_empleado,
                        fecha_inicio,
                        fecha_fin,
                        max(cantidades_por_fecha.values()),
                        tarifa_congelada,
                        total_calculado,
                        estado_inicial,
                        cantidad_menores,
                        detalles_pasajeros,
                    ),
                )
            else:
                if not package_services:
                    raise
                cursor.execute(
                    insert_con_paquete,
                    (
                        codigo_trazabilidad,
                        id_cliente,
                        int(package_services[0]["id_servicio"]),
                        id_tarifa,
                        id_paquete,
                        id_empleado,
                        fecha_inicio,
                        fecha_fin,
                        max(cantidades_por_fecha.values()),
                        tarifa_congelada,
                        total_calculado,
                        estado_inicial,
                        cantidad_menores,
                        detalles_pasajeros,
                    ),
                )
        lastrowid = required_insert_id(cursor.lastrowid, "reservas")
        if id_paquete is not None:
            _guardar_lineas_paquete(cursor, lastrowid, package_services)
        _guardar_info_cupos(cursor, lastrowid, pasajeros)
        for fecha, cantidad_dia in cantidades_por_fecha.items():
            cupo = ReservaCupoFecha(id_reserva=lastrowid, fecha=fecha, cantidad_cupos=cantidad_dia)
            cursor.execute(
                """
                INSERT INTO reservas_cupos_fecha (
                    id_reserva, fecha, cantidad_cupos, activo
                ) VALUES (%s, %s, %s, TRUE)
                """,
                (cupo.getIdReserva(), cupo.getFecha(), cupo.getCantidadCupos()),
            )
        if medio_pago:
            crud_pagos.insertar_pago(cursor, lastrowid, medio_pago, tipo_pagador or "", total_calculado, id_empleado_pago)
        if medio_pago:
            cursor.execute("UPDATE reservas SET estado = 'CONFIRMADA' WHERE id_reserva = %s", (lastrowid,))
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


def obtener_cupos_reservados_por_fecha(
    connection: MySQLConnection, id_reserva: int
) -> dict[date, int]:
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT fecha, cantidad_cupos
            FROM reservas_cupos_fecha
            WHERE id_reserva = %s AND activo = TRUE
            """,
            (id_reserva,),
        )
        cupos = [ReservaCupoFecha.from_mapping(row) for row in cursor.fetchall()]
        return {cupo.getFecha(): int(cupo.getCantidadCupos()) for cupo in cupos}
    finally:
        cursor.close()


def listar_reservas(connection: MySQLConnection) -> list[Row]:
    query_con_paquete = """
        SELECT r.*,
               CASE WHEN EXISTS (
                   SELECT 1 FROM pagos_reserva AS pago
                   WHERE pago.id_reserva = r.id_reserva AND pago.monto >= r.total_calculado
               ) THEN 'PAGADA' ELSE 'SIN PAGAR' END AS estado_pago,
               CONCAT(c.nombre, ' ', c.apellido) AS cliente_nombre,
               COALESCE(
                   CONCAT(p.nombre, CASE WHEN rp.servicios IS NULL THEN ''
                       ELSE CONCAT(' - ', rp.servicios) END),
                   CONCAT(s.nombre, CASE WHEN sd.destinos IS NULL THEN ''
                       ELSE CONCAT(' - ', sd.destinos) END)
               ) AS servicio_nombre,
               COALESCE(CONCAT(t.temporada, ' - ', t.precio_por_dia, '/dia'),
                        CASE WHEN p.id_paquete IS NOT NULL
                             THEN 'Tarifas incluidas en el paquete' END) AS tarifa_nombre,
               CONCAT(e.nombre, ' ', e.apellido) AS empleado_nombre,
               COALESCE(
                   rc.cupos_por_fecha,
                   CONCAT(r.cantidad_cupos, ' cupos/día')
               ) AS cupos_por_fecha
        FROM reservas AS r
        JOIN clientes AS c ON c.id_cliente = r.id_cliente
        LEFT JOIN servicios_turisticos AS s ON s.id_servicio = r.id_servicio
        LEFT JOIN paquetes_turisticos AS p ON p.id_paquete = r.id_paquete
        LEFT JOIN (
            SELECT sd.id_servicio,
                   GROUP_CONCAT(d.nombre ORDER BY d.nombre SEPARATOR ', ') AS destinos
            FROM servicios_destinos AS sd
            JOIN destinos AS d ON d.id_destino = sd.id_destino AND d.activo = TRUE
            WHERE sd.activo = TRUE
            GROUP BY sd.id_servicio
        ) AS sd ON sd.id_servicio = s.id_servicio
        LEFT JOIN tarifas AS t ON t.id_tarifa = r.id_tarifa
        JOIN empleados AS e ON e.id_empleado = r.id_empleado
        LEFT JOIN (
            SELECT rps.id_reserva,
                   GROUP_CONCAT(s.nombre ORDER BY s.nombre SEPARATOR ', ') AS servicios
            FROM reservas_paquetes_servicios AS rps
            JOIN servicios_turisticos AS s ON s.id_servicio = rps.id_servicio
            WHERE rps.activo = TRUE
            GROUP BY rps.id_reserva
        ) AS rp ON rp.id_reserva = r.id_reserva
        LEFT JOIN (
            SELECT id_reserva,
                   GROUP_CONCAT(
                       CONCAT(DATE_FORMAT(fecha, '%d-%m-%Y'), ': ', cantidad_cupos)
                       ORDER BY fecha SEPARATOR ', '
                   ) AS cupos_por_fecha
            FROM reservas_cupos_fecha
            WHERE activo = TRUE
            GROUP BY id_reserva
        ) AS rc ON rc.id_reserva = r.id_reserva
        ORDER BY r.id_reserva
    """
    query_sin_paquete = """
        SELECT r.*,
               CASE WHEN EXISTS (
                   SELECT 1 FROM pagos_reserva AS pago
                   WHERE pago.id_reserva = r.id_reserva AND pago.monto >= r.total_calculado
               ) THEN 'PAGADA' ELSE 'SIN PAGAR' END AS estado_pago,
               CONCAT(c.nombre, ' ', c.apellido) AS cliente_nombre,
               CONCAT(s.nombre, CASE WHEN sd.destinos IS NULL THEN ''
                   ELSE CONCAT(' - ', sd.destinos) END) AS servicio_nombre,
               CONCAT(t.temporada, ' - ', t.precio_por_dia, '/dia') AS tarifa_nombre,
               CONCAT(e.nombre, ' ', e.apellido) AS empleado_nombre,
               COALESCE(
                   rc.cupos_por_fecha,
                   CONCAT(r.cantidad_cupos, ' cupos/día')
               ) AS cupos_por_fecha
        FROM reservas AS r
        JOIN clientes AS c ON c.id_cliente = r.id_cliente
        LEFT JOIN servicios_turisticos AS s ON s.id_servicio = r.id_servicio
        LEFT JOIN (
            SELECT sd.id_servicio,
                   GROUP_CONCAT(d.nombre ORDER BY d.nombre SEPARATOR ', ') AS destinos
            FROM servicios_destinos AS sd
            JOIN destinos AS d ON d.id_destino = sd.id_destino AND d.activo = TRUE
            WHERE sd.activo = TRUE
            GROUP BY sd.id_servicio
        ) AS sd ON sd.id_servicio = s.id_servicio
        LEFT JOIN tarifas AS t ON t.id_tarifa = r.id_tarifa
        JOIN empleados AS e ON e.id_empleado = r.id_empleado
        LEFT JOIN (
            SELECT id_reserva,
                   GROUP_CONCAT(
                       CONCAT(DATE_FORMAT(fecha, '%d-%m-%Y'), ': ', cantidad_cupos)
                       ORDER BY fecha SEPARATOR ', '
                   ) AS cupos_por_fecha
            FROM reservas_cupos_fecha
            WHERE activo = TRUE
            GROUP BY id_reserva
        ) AS rc ON rc.id_reserva = r.id_reserva
        ORDER BY r.id_reserva
    """
    try:
        return fetch_all(connection, query_con_paquete)
    except Error:
        return fetch_all(connection, query_sin_paquete)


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
    disponibilidad = obtener_disponibilidad_por_fecha(
        connection,
        id_servicio,
        fecha_inicio,
        fecha_fin,
        id_reserva,
    )
    return min(item["cupos_disponibles"] for item in disponibilidad)


def obtener_disponibilidad_por_fecha(
    connection: MySQLConnection,
    id_servicio: int,
    fecha_inicio: date,
    fecha_fin: date,
    id_reserva: int | None = None,
    validar_paquete: bool = True,
) -> list[dict[str, object]]:
    fechas = _fechas_incluidas(fecha_inicio, fecha_fin)
    cursor = connection.cursor(dictionary=True)
    try:
        if validar_paquete:
            _validar_paquete_en_rango(cursor, id_servicio, fecha_inicio, fecha_fin)
        return [
            {
                "fecha": fecha,
                "cupos_disponibles": _cupos_disponibles_dia(
                    cursor, id_servicio, fecha, id_reserva
                ),
            }
            for fecha in fechas
        ]
    finally:
        cursor.close()


def actualizar_reserva(
    connection: MySQLConnection,
    id_reserva: int,
    id_cliente: int,
    id_servicio: int | None,
    id_tarifa: int | None,
    id_empleado: int,
    fecha_inicio: date,
    fecha_fin: date | None,
    cantidad_cupos: int,
    tarifa_congelada: Decimal,
    total_calculado: Decimal,
    estado: EstadoReserva,
    cupos_por_fecha: dict[date, int] | None = None,
    id_paquete: int | None = None,
    cantidad_menores: int = 0,
    detalles_pasajeros: str | None = None,
    pasajeros: list[dict[str, str]] | None = None,
) -> Row:
    fecha_fin = fecha_fin or fecha_inicio
    if cupos_por_fecha:
        fechas_reservadas = sorted(cupos_por_fecha)
        if any(
            fecha < fecha_inicio or fecha > fecha_fin for fecha in fechas_reservadas
        ):
            raise ValueError("Las fechas seleccionadas deben estar dentro del rango de la reserva.")
    else:
        fechas_reservadas = _fechas_incluidas(fecha_inicio, fecha_fin)
    cantidades_por_fecha = {
        fecha: int((cupos_por_fecha or {}).get(fecha, cantidad_cupos))
        for fecha in fechas_reservadas
    }
    if any(cantidad < 1 for cantidad in cantidades_por_fecha.values()):
        raise ValueError("Cada fecha debe tener al menos un cupo reservado.")
    if cantidad_menores < 0 or cantidad_menores > min(cantidades_por_fecha.values()):
        raise ValueError("La cantidad de menores debe estar entre 0 y los cupos reservados por día.")
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT id_servicio, id_paquete, id_cliente, estado
            FROM reservas
            WHERE id_reserva = %s
            FOR UPDATE
            """,
            (id_reserva,),
        )
        current = cursor.fetchone()
        if current is None:
            raise LookupError(f"No existe el registro {id_reserva} en reservas.")
        if str(current["estado"]) == "FINALIZADA":
            raise ValueError("Una reserva finalizada no se puede modificar.")

        if (id_paquete is None) == (id_servicio is None):
            raise ValueError("Selecciona un servicio individual o un paquete turístico.")
        old_service_ids = {int(current["id_servicio"])} if current["id_servicio"] else set()
        if current.get("id_paquete") is not None:
            cursor.execute(
                """SELECT id_servicio FROM reservas_paquetes_servicios
                   WHERE id_reserva = %s AND activo = TRUE""",
                (id_reserva,),
            )
            old_service_ids.update(int(row["id_servicio"]) for row in cursor.fetchall())
        package_services: list[Row] = []
        package_discount = Decimal("0")
        if id_paquete is not None:
            if id_tarifa is not None:
                raise ValueError("La tarifa del paquete se calcula desde sus servicios.")
            package_discount, package_services = _servicios_de_paquete(cursor, id_paquete)
            service_ids = [int(row["id_servicio"]) for row in package_services]
        else:
            if id_tarifa is None:
                raise ValueError("Selecciona una tarifa para el servicio.")
            service_ids = [int(id_servicio)]

        for service_id in sorted(old_service_ids | set(service_ids)):
            cursor.execute(
                """
                SELECT capacidad_maxima
                FROM servicios_turisticos
                WHERE id_servicio = %s
                FOR UPDATE
                """,
                (service_id,),
            )
            if cursor.fetchone() is None:
                raise LookupError(f"No existe el servicio {service_id}.")

        _validar_cupos_servicios(
            cursor,
            service_ids,
            fechas_reservadas,
            cantidades_por_fecha,
            estado,
            id_reserva,
        )
        if id_paquete is None:
            precio_por_fecha = {
                fecha: _tarifa_paquete_dia(
                    cursor, int(id_servicio), fecha, tarifa_congelada
                )
                for fecha in fechas_reservadas
            }
        else:
            precio_por_fecha = {
                fecha: _precio_paquete_dia(
                    cursor, package_services, fecha, package_discount
                )
                for fecha in fechas_reservadas
            }
            tarifa_congelada = precio_por_fecha[fechas_reservadas[0]]
        total_calculado = sum(
            precio_por_fecha[fecha] * cantidad
            for fecha, cantidad in cantidades_por_fecha.items()
        )
        if tarifa_congelada <= 0 or total_calculado <= 0:
            raise ValueError("La reserva debe tener una tarifa y un total mayores que cero. Revisa los descuentos aplicados.")

        cursor.execute("SELECT monto FROM pagos_reserva WHERE id_reserva = %s", (id_reserva,))
        pago = cursor.fetchone()
        if pago and (Decimal(str(pago["monto"])) != total_calculado or int(current["id_cliente"]) != id_cliente):
            raise ValueError("No se puede cambiar el cliente o el monto de una reserva pagada.")
        if estado in {"CONFIRMADA", "FINALIZADA"} and not pago:
            raise ValueError("Debes registrar el pago antes de confirmar o finalizar la reserva.")

        update_con_paquete = """
            UPDATE reservas
            SET id_cliente = %s, id_servicio = %s, id_tarifa = %s, id_paquete = %s,
                id_empleado = %s, fecha_inicio = %s, fecha_fin = %s,
                cantidad_cupos = %s, tarifa_congelada = %s,
                total_calculado = %s, estado = %s,
                cantidad_menores = %s, detalles_pasajeros = %s
            WHERE id_reserva = %s
            """
        update_sin_paquete = """
            UPDATE reservas
            SET id_cliente = %s, id_servicio = %s, id_tarifa = %s,
                id_empleado = %s, fecha_inicio = %s, fecha_fin = %s,
                cantidad_cupos = %s, tarifa_congelada = %s,
                total_calculado = %s, estado = %s,
                cantidad_menores = %s, detalles_pasajeros = %s
            WHERE id_reserva = %s
            """
        try:
            cursor.execute(
                update_con_paquete,
                (
                    id_cliente,
                    id_servicio,
                    id_tarifa,
                    id_paquete,
                    id_empleado,
                    fecha_inicio,
                    fecha_fin,
                    max(cantidades_por_fecha.values()),
                    tarifa_congelada,
                    total_calculado,
                    estado,
                    cantidad_menores,
                    detalles_pasajeros,
                    id_reserva,
                ),
            )
        except Error as exc:
            if getattr(exc, "errno", None) == 1054:
                raise ValueError(
                    "La base de datos todavía no tiene la columna id_paquete. "
                    "Ejecuta schemasa/migracion_paquetes_reservas.sql y vuelve a intentar."
                ) from exc
            if id_paquete is None:
                cursor.execute(
                    update_sin_paquete,
                    (
                        id_cliente,
                        id_servicio,
                        id_tarifa,
                        id_empleado,
                        fecha_inicio,
                        fecha_fin,
                        max(cantidades_por_fecha.values()),
                        tarifa_congelada,
                        total_calculado,
                        estado,
                        cantidad_menores,
                        detalles_pasajeros,
                        id_reserva,
                    ),
                )
            else:
                if not package_services:
                    raise
                cursor.execute(
                    update_con_paquete,
                    (
                        id_cliente,
                        int(package_services[0]["id_servicio"]),
                        id_tarifa,
                        id_paquete,
                        id_empleado,
                        fecha_inicio,
                        fecha_fin,
                        max(cantidades_por_fecha.values()),
                        tarifa_congelada,
                        total_calculado,
                        estado,
                        cantidad_menores,
                        detalles_pasajeros,
                        id_reserva,
                    ),
                )
        if cursor.rowcount != 1:
            raise LookupError(f"No existe el registro {id_reserva} en reservas.")
        cursor.execute(
            "UPDATE reservas_cupos_fecha SET activo = FALSE WHERE id_reserva = %s",
            (id_reserva,),
        )
        cursor.execute(
            "DELETE FROM reservas_cupos_personas WHERE id_reserva = %s",
            (id_reserva,),
        )
        _guardar_info_cupos(cursor, id_reserva, pasajeros)
        cursor.execute(
            "UPDATE reservas_paquetes_servicios SET activo = FALSE WHERE id_reserva = %s",
            (id_reserva,),
        )
        if id_paquete is not None:
            _guardar_lineas_paquete(cursor, id_reserva, package_services)
        for fecha, cantidad_dia in cantidades_por_fecha.items():
            cupo = ReservaCupoFecha(id_reserva=id_reserva, fecha=fecha, cantidad_cupos=cantidad_dia)
            cursor.execute(
                """
                INSERT INTO reservas_cupos_fecha (
                    id_reserva, fecha, cantidad_cupos, activo
                ) VALUES (%s, %s, %s, TRUE)
                ON DUPLICATE KEY UPDATE
                    cantidad_cupos = VALUES(cantidad_cupos), activo = TRUE
                """,
                (cupo.getIdReserva(), cupo.getFecha(), cupo.getCantidadCupos()),
            )
        connection.commit()
        return require_updated_row(
            obtener_reserva(connection, id_reserva), "reservas", id_reserva
        )
    except (Error, LookupError, ValueError, RuntimeError):
        connection.rollback()
        raise
    finally:
        cursor.close()


def anular_reserva(
    connection: MySQLConnection, id_reserva: int, id_cliente: int | None = None
) -> Row:
    eliminar_reserva(connection, id_reserva, id_cliente=id_cliente)
    return require_updated_row(
        obtener_reserva(connection, id_reserva), "reservas", id_reserva
    )


def eliminar_reserva(
    connection: MySQLConnection, id_reserva: int, id_cliente: int | None = None
) -> None:
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT estado, id_cliente FROM reservas WHERE id_reserva = %s FOR UPDATE",
            (id_reserva,),
        )
        reserva = cursor.fetchone()
        if reserva is None:
            raise LookupError(f"No existe el registro {id_reserva} en reservas.")
        if id_cliente is not None and int(reserva["id_cliente"]) != int(id_cliente):
            raise ValueError("No puedes cancelar una reserva de otro cliente.")
        if str(reserva["estado"]) == "FINALIZADA":
            raise ValueError("Una reserva finalizada no se puede anular.")
        cursor.execute(
            "UPDATE reservas SET estado = 'CANCELADA' WHERE id_reserva = %s",
            (id_reserva,),
        )
        # Al anular se liberan los cupos diarios y los servicios de un paquete.
        # Se conservan las filas para mantener el historial de la reserva.
        cursor.execute(
            "UPDATE reservas_cupos_fecha SET activo = FALSE WHERE id_reserva = %s",
            (id_reserva,),
        )
        cursor.execute(
            "UPDATE reservas_paquetes_servicios SET activo = FALSE WHERE id_reserva = %s",
            (id_reserva,),
        )
        connection.commit()
    except (Error, LookupError, ValueError):
        connection.rollback()
        raise
    finally:
        cursor.close()
