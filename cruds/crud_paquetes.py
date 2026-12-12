from decimal import Decimal
from uuid import uuid4

from mysql.connector import Error, MySQLConnection

from cruds._db import Row, fetch_all, fetch_one, required_insert_id


def _validar_descuento(value: Decimal, label: str) -> Decimal:
    descuento = Decimal(str(value))
    if not descuento.is_finite() or not 0 <= descuento <= 100:
        raise ValueError(f"{label} debe estar entre 0 y 100%.")
    return descuento


def _guardar_servicios(cursor, id_paquete: int, servicios: dict[int, Decimal]) -> None:
    if not servicios:
        raise ValueError("Agrega al menos un servicio al paquete.")
    cursor.execute(
        "UPDATE paquetes_turisticos_servicios SET activo = FALSE WHERE id_paquete = %s",
        (id_paquete,),
    )
    for id_servicio, descuento in servicios.items():
        cursor.execute(
            "SELECT activo FROM servicios_turisticos WHERE id_servicio = %s FOR UPDATE",
            (id_servicio,),
        )
        service = cursor.fetchone()
        if service is None or not bool(service[0]):
            raise ValueError("Todos los servicios del paquete deben estar activos.")
        descuento = _validar_descuento(descuento, "El descuento individual")
        cursor.execute(
            """INSERT INTO paquetes_turisticos_servicios
               (id_paquete, id_servicio, descuento_porcentaje, activo)
               VALUES (%s, %s, %s, TRUE)
               ON DUPLICATE KEY UPDATE
                   descuento_porcentaje = VALUES(descuento_porcentaje), activo = TRUE""",
            (id_paquete, id_servicio, descuento),
        )


def crear_paquete(
    connection: MySQLConnection,
    nombre: str,
    descripcion: str,
    descuento_porcentaje: Decimal = Decimal("0"),
    activo: bool = True,
    servicios: dict[int, Decimal] | None = None,
) -> int:
    descuento = _validar_descuento(descuento_porcentaje, "El descuento del paquete")
    if not servicios:
        raise ValueError("Agrega al menos un servicio al paquete.")
    cursor = connection.cursor()
    try:
        cursor.execute(
            """INSERT INTO paquetes_turisticos
               (codigo, nombre, descripcion, descuento_porcentaje, activo)
               VALUES (%s, %s, %s, %s, %s)""",
            (str(uuid4()), nombre, descripcion or "", descuento, activo),
        )
        id_paquete = required_insert_id(cursor.lastrowid, "paquetes_turisticos")
        _guardar_servicios(cursor, id_paquete, servicios)
        connection.commit()
        return id_paquete
    except (Error, LookupError, ValueError, RuntimeError):
        connection.rollback()
        raise
    finally:
        cursor.close()


def listar_paquetes(connection: MySQLConnection) -> list[Row]:
    return fetch_all(
        connection,
        """SELECT p.*,
                  COALESCE(GROUP_CONCAT(
                      CONCAT(s.nombre, ' (-', ps.descuento_porcentaje, '%)')
                      ORDER BY s.nombre SEPARATOR ', '
                  ), '') AS servicios,
                  COALESCE(SUM(t.precio_por_dia *
                      (1 - ps.descuento_porcentaje / 100)), 0) AS subtotal_diario,
                  COALESCE(SUM(t.precio_por_dia *
                      (1 - ps.descuento_porcentaje / 100)), 0) *
                      (1 - p.descuento_porcentaje / 100) AS total_diario_con_descuento
           FROM paquetes_turisticos AS p
           LEFT JOIN paquetes_turisticos_servicios AS ps
             ON ps.id_paquete = p.id_paquete AND ps.activo = TRUE
           LEFT JOIN servicios_turisticos AS s
             ON s.id_servicio = ps.id_servicio
           LEFT JOIN tarifas AS t ON t.id_tarifa = s.id_tarifa
           GROUP BY p.id_paquete
           ORDER BY p.id_paquete""",
    )


def obtener_paquete(connection: MySQLConnection, id_paquete: int) -> Row | None:
    return fetch_one(
        connection,
        "SELECT * FROM paquetes_turisticos WHERE id_paquete = %s",
        (id_paquete,),
    )


def listar_servicios_paquete(
    connection: MySQLConnection, id_paquete: int
) -> list[Row]:
    return fetch_all(
        connection,
        """SELECT s.id_servicio, s.codigo, s.nombre, s.horario,
                  t.precio_por_dia AS tarifa_diaria,
                  ps.descuento_porcentaje, ps.activo
           FROM paquetes_turisticos_servicios AS ps
           JOIN servicios_turisticos AS s ON s.id_servicio = ps.id_servicio
           JOIN tarifas AS t ON t.id_tarifa = s.id_tarifa
           WHERE ps.id_paquete = %s AND ps.activo = TRUE
           ORDER BY s.nombre""",
        (id_paquete,),
    )


def actualizar_paquete(
    connection: MySQLConnection,
    id_paquete: int,
    nombre: str,
    descripcion: str,
    descuento_porcentaje: Decimal,
    activo: bool,
    servicios: dict[int, Decimal] | None = None,
) -> Row:
    descuento = _validar_descuento(descuento_porcentaje, "El descuento del paquete")
    cursor = connection.cursor()
    try:
        cursor.execute(
            "SELECT id_paquete FROM paquetes_turisticos WHERE id_paquete = %s FOR UPDATE",
            (id_paquete,),
        )
        if cursor.fetchone() is None:
            raise LookupError(f"No existe el registro {id_paquete} en paquetes_turisticos.")
        cursor.execute(
            """UPDATE paquetes_turisticos
               SET nombre = %s, descripcion = %s,
                   descuento_porcentaje = %s, activo = %s
               WHERE id_paquete = %s""",
            (nombre, descripcion or "", descuento, activo, id_paquete),
        )
        if servicios is not None:
            _guardar_servicios(cursor, id_paquete, servicios)
        connection.commit()
    except (Error, LookupError, ValueError, RuntimeError):
        connection.rollback()
        raise
    finally:
        cursor.close()
    return obtener_paquete(connection, id_paquete) or {}


def eliminar_paquete(connection: MySQLConnection, id_paquete: int) -> None:
    cursor = connection.cursor()
    try:
        cursor.execute(
            "UPDATE paquetes_turisticos SET activo = FALSE WHERE id_paquete = %s",
            (id_paquete,),
        )
        if cursor.rowcount == 0:
            raise LookupError(f"No existe el registro {id_paquete} en paquetes_turisticos.")
        cursor.execute(
            "UPDATE paquetes_turisticos_servicios SET activo = FALSE WHERE id_paquete = %s",
            (id_paquete,),
        )
        connection.commit()
    except (Error, LookupError):
        connection.rollback()
        raise
    finally:
        cursor.close()
