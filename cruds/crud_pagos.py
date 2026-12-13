"""Pagos y boletas de demostración; no procesa tarjetas ni emite documentos SII."""

from decimal import Decimal, InvalidOperation
from uuid import uuid4

from mysql.connector import Error, MySQLConnection

from cruds._db import fetch_one

MEDIOS_CLIENTE = frozenset({"DEBITO", "CREDITO"})
MEDIOS_EMPLEADO = MEDIOS_CLIENTE | {"EFECTIVO"}


def asegurar_esquema_pagos(connection: MySQLConnection) -> None:
    cursor = connection.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pagos_reserva (
                id_pago INT NOT NULL AUTO_INCREMENT,
                id_reserva INT NOT NULL,
                medio_pago VARCHAR(10) NOT NULL,
                monto DECIMAL(12,2) NOT NULL,
                folio_simulado CHAR(36) NOT NULL,
                fecha_pago DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                tipo_registro VARCHAR(10) NOT NULL,
                id_empleado INT NULL,
                PRIMARY KEY (id_pago),
                UNIQUE KEY uq_pago_reserva (id_reserva),
                UNIQUE KEY uq_pago_folio (folio_simulado),
                CONSTRAINT fk_pago_reserva FOREIGN KEY (id_reserva)
                    REFERENCES reservas (id_reserva) ON UPDATE CASCADE,
                CONSTRAINT fk_pago_empleado FOREIGN KEY (id_empleado)
                    REFERENCES empleados (id_empleado) ON UPDATE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        connection.commit()
    except Error:
        connection.rollback()
        raise
    finally:
        cursor.close()


def _validar_pago(medio: str, tipo: str, monto: object, id_empleado: int | None) -> Decimal:
    if tipo not in {"CLIENTE", "EMPLEADO"}:
        raise ValueError("Tipo de usuario no válido para el pago.")
    permitidos = MEDIOS_CLIENTE if tipo == "CLIENTE" else MEDIOS_EMPLEADO
    if medio not in permitidos:
        raise ValueError("Medio de pago no permitido para este usuario.")
    if tipo == "EMPLEADO" and not id_empleado:
        raise ValueError("El pago de un empleado debe identificar al empleado.")
    if tipo == "CLIENTE" and id_empleado is not None:
        raise ValueError("El pago de cliente no debe registrar un empleado.")
    try:
        valor = Decimal(str(monto))
    except (ValueError, InvalidOperation) as exc:
        raise ValueError("El monto del pago no es válido.") from exc
    if not valor.is_finite() or valor <= 0:
        raise ValueError("El monto del pago debe ser mayor que cero.")
    return valor


def insertar_pago(cursor, id_reserva: int, medio: str, tipo: str,
                   monto: object, id_empleado: int | None = None) -> str:
    """Inserta sin confirmar la transacción, junto a la reserva que lo originó."""
    valor = _validar_pago(medio, tipo, monto, id_empleado)
    folio = str(uuid4())
    cursor.execute(
        """INSERT INTO pagos_reserva
           (id_reserva, medio_pago, monto, folio_simulado, tipo_registro, id_empleado)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (id_reserva, medio, valor, folio, tipo, id_empleado),
    )
    return folio


def obtener_pago(connection: MySQLConnection, id_reserva: int):
    return fetch_one(connection, """
        SELECT p.id_pago, p.id_reserva, p.medio_pago, p.monto, p.folio_simulado,
               p.fecha_pago, p.tipo_registro, r.codigo_trazabilidad,
               c.nombre, c.apellido, c.documento
        FROM pagos_reserva AS p
        JOIN reservas AS r ON r.id_reserva = p.id_reserva
        JOIN clientes AS c ON c.id_cliente = r.id_cliente
        WHERE p.id_reserva = %s
    """, (id_reserva,))


def registrar_pago(connection: MySQLConnection, id_reserva: int, medio: str,
                   tipo: str, id_cliente: int | None = None,
                   id_empleado: int | None = None, monto_esperado: Decimal | None = None) -> None:
    """Registra un único pago simulado para una reserva pendiente."""
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id_cliente, estado, total_calculado FROM reservas WHERE id_reserva = %s FOR UPDATE", (id_reserva,))
        reserva = cursor.fetchone()
        if not reserva:
            raise LookupError("No existe la reserva seleccionada.")
        if tipo == "CLIENTE" and (id_cliente is None or int(reserva["id_cliente"]) != id_cliente):
            raise ValueError("Solo puedes pagar tus propias reservas.")
        if reserva["estado"] != "POR CONFIRMAR":
            raise ValueError("Solo se pueden pagar reservas por confirmar.")
        if monto_esperado is not None and Decimal(str(reserva["total_calculado"])) != monto_esperado:
            raise ValueError("El total cambió. Actualiza la reserva y revisa el monto antes de pagar.")
        cursor.execute("SELECT id_pago FROM pagos_reserva WHERE id_reserva = %s", (id_reserva,))
        if cursor.fetchone():
            raise ValueError("Esta reserva ya tiene un pago registrado.")
        insertar_pago(cursor, id_reserva, medio, tipo, reserva["total_calculado"], id_empleado)
        cursor.execute(
            "UPDATE reservas SET estado = 'CONFIRMADA' WHERE id_reserva = %s AND estado = 'POR CONFIRMAR'",
            (id_reserva,),
        )
        if cursor.rowcount != 1:
            raise ValueError("No se pudo confirmar la reserva seleccionada.")
        connection.commit()
    except (Error, ValueError, LookupError):
        connection.rollback()
        raise
    finally:
        cursor.close()


def confirmar_reserva_pagada(connection: MySQLConnection, id_reserva: int,
                              id_cliente: int | None = None) -> None:
    """Confirma un pago anterior ya existente, sin crear otro ni cobrar de nuevo."""
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT r.id_cliente, r.estado, r.total_calculado, p.monto
               FROM reservas AS r
               LEFT JOIN pagos_reserva AS p ON p.id_reserva = r.id_reserva
               WHERE r.id_reserva = %s FOR UPDATE""",
            (id_reserva,),
        )
        reserva = cursor.fetchone()
        if not reserva:
            raise LookupError("No existe la reserva seleccionada.")
        if id_cliente is not None and int(reserva["id_cliente"]) != id_cliente:
            raise ValueError("Solo puedes confirmar tus propias reservas.")
        if reserva["estado"] != "POR CONFIRMAR":
            raise ValueError("La reserva ya no está por confirmar.")
        if reserva["monto"] is None or Decimal(str(reserva["monto"])) != Decimal(str(reserva["total_calculado"])):
            raise ValueError("La reserva no tiene un pago registrado por el monto total.")
        cursor.execute(
            "UPDATE reservas SET estado = 'CONFIRMADA' WHERE id_reserva = %s AND estado = 'POR CONFIRMAR'",
            (id_reserva,),
        )
        if cursor.rowcount != 1:
            raise ValueError("No se pudo confirmar la reserva seleccionada.")
        connection.commit()
    except (Error, ValueError, LookupError):
        connection.rollback()
        raise
    finally:
        cursor.close()
