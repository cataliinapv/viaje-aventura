# Pruebas automatizadas de los CRUD y de las reglas de reservas.
# Cada prueba incluye un comentario breve para identificar el comportamiento
# que comprueba y el problema que ayuda a prevenir.

from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest
from mysql.connector import Error

from cruds import (
    crud_clientes,
    crud_reservas,
    crud_servicios,
    crud_tarifas,
    crud_usuarios,
)
from cruds._passwords import verify_password


class FakeCursor:
    def __init__(self, connection, dictionary=False):
        self.connection = connection
        self.dictionary = dictionary
        self.rowcount = 1
        self.lastrowid = connection.insert_id
        self.closed = False

    def execute(self, query, params=()):
        self.connection.queries.append((query, params, self.dictionary))
        self.lookup_rut = "AS id_cuenta, documento" in query
        if self.lookup_rut:
            return
        if self.connection.error is not None:
            raise self.connection.error
        if query.lstrip().upper().startswith(("DELETE", "UPDATE")):
            self.rowcount = self.connection.delete_rowcount

    def fetchone(self):
        return self.connection.one_row

    def fetchall(self):
        if self.lookup_rut:
            return []
        return self.connection.rows

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, one_row=None, rows=None):
        self.in_transaction = False
        self.one_row = one_row
        self.rows = rows or []
        self.insert_id = 41
        self.delete_rowcount = 1
        self.error = None
        self.queries = []
        self.commits = 0
        self.rollbacks = 0

    def cursor(self, dictionary=False):
        return FakeCursor(self, dictionary)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def _last_query(connection):
    query, params, dictionary = connection.queries[-1]
    return query, params, dictionary


def _assert_missing_update_and_delete(connection, update, delete, record_id, values):
    connection.one_row = None
    with pytest.raises(LookupError):
        update(connection, record_id, **values)

    connection.delete_rowcount = 0
    with pytest.raises(LookupError):
        delete(connection, record_id)


# Verifica altas, consultas, modificaciones y bajas de clientes con consultas
# parametrizadas y con nombre y apellido almacenados en columnas separadas.
def test_clientes_crud_uses_split_name_columns_and_parameterized_queries():
    client = {
        "id_cliente": 41,
        "documento": "12.345.678-9",
        "nombre": "Ana",
        "apellido": "Pérez",
        "correo": "ana@example.test",
        "telefono": None,
    }
    connection = FakeConnection(client, [client])

    assert crud_clientes.crear_cliente(
        connection, "12.345.678-9", "Ana", "Pérez", "ana@example.test"
    ) == 41
    query, params, _ = _last_query(connection)
    assert "INSERT INTO clientes" in query
    assert str(UUID(params[0])) == params[0]
    assert params[1:6] == ("12.345.678-9", "Ana", "Pérez", "ana@example.test", None)
    assert connection.commits == 1

    assert crud_clientes.obtener_cliente(connection, 41) == client
    assert _last_query(connection)[1] == (41,)
    assert crud_clientes.listar_clientes(connection) == [client]

    update_values = {
        "documento": "12.345.678-9",
        "nombre": "Ana",
        "apellido": "Pérez",
        "correo": "ana@example.test",
        "telefono": "555-0101",
    }
    assert crud_clientes.actualizar_cliente(connection, 41, **update_values) == client
    query, params, _ = connection.queries[-2]
    assert "SET documento = %s, nombre = %s, apellido = %s" in query
    assert params[:5] == tuple(update_values.values())
    assert params[-1] == 41

    crud_clientes.eliminar_cliente(connection, 41)
    assert _last_query(connection)[1] == (41,)
    _assert_missing_update_and_delete(
        connection,
        crud_clientes.actualizar_cliente,
        crud_clientes.eliminar_cliente,
        41,
        update_values,
    )


# Verifica que una reserva genere código de trazabilidad y conserve fechas y
# valores monetarios decimales al crear, consultar, actualizar y eliminar.
def referencia_antigua_reservas_crud_generates_trace_code_and_preserves_decimal_dates():
    reservation = {
        "id_reserva": 41,
        "codigo_trazabilidad": "trace",
        "id_cliente": 2,
        "id_servicio": 3,
        "id_tarifa": 4,
        "id_empleado": 5,
        "fecha_inicio": date(2026, 12, 10),
        "fecha_fin": date(2026, 12, 12),
        "cantidad_cupos": 2,
        "tarifa_congelada": Decimal("12.50"),
        "total_calculado": Decimal("50.00"),
        "estado": "CONFIRMADA",
        "cliente_nombre": "Ana Pérez",
        "servicio_nombre": "Senderismo",
        "tarifa_nombre": "Alta Verano - 45000/día",
        "empleado_nombre": "Luis Rojas",
    }
    connection = FakeConnection(
        {"cupos_disponibles": 20},
        [reservation],
    )
    create_values = {
        key: value
        for key, value in reservation.items()
        if key
        not in {
            "id_reserva",
            "codigo_trazabilidad",
            "estado",
            "cliente_nombre",
            "servicio_nombre",
            "tarifa_nombre",
            "empleado_nombre",
        }
    }

    assert crud_reservas.crear_reserva(connection, **create_values) == 41
    query, params, _ = connection.queries[-2]
    assert "INSERT INTO reservas" in query
    assert str(UUID(params[0])) == params[0]
    assert params[1:] == (
        2,
        3,
        4,
        5,
        date(2026, 12, 10),
        date(2026, 12, 12),
        2,
        Decimal("12.50"),
        Decimal("50.00"),
        "CONFIRMADA",
    )
    connection.one_row = reservation
    assert crud_reservas.obtener_reserva(connection, 41) == reservation
    assert crud_reservas.listar_reservas(connection) == [reservation]
    query, _, _ = _last_query(connection)
    assert "CONCAT(c.nombre, ' ', c.apellido) AS cliente_nombre" in query
    assert "s.nombre AS servicio_nombre" in query
    assert "e.nombre, ' ', e.apellido" in query

    update_values = {
        "id_cliente": 2,
        "id_servicio": 3,
        "id_tarifa": 4,
        "id_empleado": 5,
        "fecha_inicio": date(2026, 12, 10),
        "fecha_fin": date(2026, 12, 12),
        "cantidad_cupos": 2,
        "tarifa_congelada": Decimal("12.50"),
        "total_calculado": Decimal("50.00"),
        "estado": "MODIFICADA",
    }
    assert crud_reservas.actualizar_reserva(connection, 41, **update_values) == reservation
    query, params, _ = connection.queries[-2]
    assert "SET id_cliente = %s" in query
    assert params == (*update_values.values(), 41)

    crud_reservas.eliminar_reserva(connection, 41)
    _assert_missing_update_and_delete(
        connection,
        crud_reservas.actualizar_reserva,
        crud_reservas.eliminar_reserva,
        41,
        update_values,
    )


# Verifica la búsqueda de reservas por código, rango de fechas, cliente y día,
# además de la anulación y el rechazo de rangos de fechas invertidos.
def test_reservas_search_filters_and_cancellation():
    reservation = {
        "id_reserva": 41,
        "codigo_trazabilidad": "trace",
        "id_cliente": 2,
        "id_servicio": 3,
        "id_tarifa": 4,
        "id_empleado": 5,
        "fecha_inicio": date(2026, 12, 10),
        "fecha_fin": date(2026, 12, 12),
        "cantidad_cupos": 2,
        "tarifa_congelada": Decimal("12.50"),
        "total_calculado": Decimal("50.00"),
        "estado": "CONFIRMADA",
    }
    connection = FakeConnection(reservation, [reservation])

    assert crud_reservas.obtener_reserva_por_codigo(connection, "trace") == reservation
    assert _last_query(connection)[1] == ("trace",)

    assert crud_reservas.listar_reservas_por_fecha(
        connection, date(2026, 12, 10), date(2026, 12, 12)
    ) == [reservation]
    query, params, _ = _last_query(connection)
    assert "fecha_inicio <= %s AND fecha_fin >= %s" in query
    assert params == (date(2026, 12, 12), date(2026, 12, 10))

    assert crud_reservas.listar_reservas_por_cliente(connection, 2) == [reservation]
    assert _last_query(connection)[1] == (2,)

    assert crud_reservas.listar_reservas_del_dia(
        connection, date(2026, 12, 11)
    ) == [reservation]
    assert _last_query(connection)[1] == (
        date(2026, 12, 11),
        date(2026, 12, 11),
    )

    cancelled = dict(reservation, estado="CANCELADA")
    connection.one_row = cancelled
    assert crud_reservas.anular_reserva(connection, 41) == cancelled
    query, params, _ = connection.queries[-2]
    assert "SET estado = 'CANCELADA'" in query
    assert params == (41,)

    with pytest.raises(ValueError):
        crud_reservas.listar_reservas_por_fecha(
            connection, date(2026, 12, 12), date(2026, 12, 10)
        )


# Verifica la consulta de cupos disponibles cuando se excluye la reserva que
# se está editando.
def referencia_antigua_reservas_available_seats_exclude_current_reservation():
    connection = FakeConnection({"cupos_disponibles": 7})

    assert crud_reservas.obtener_cupos_disponibles(
        connection,
        3,
        date(2026, 12, 10),
        date(2026, 12, 12),
        41,
    ) == 7
    query, params, _ = _last_query(connection)
    assert "SELECT cupos_disponibles" in query
    assert "FROM servicios_turisticos" in query
    assert params == (3,)


# Verifica que una modificación de reserva ajuste los cupos del servicio solo
# por la diferencia entre la cantidad anterior y la nueva.
def referencia_antigua_actualizar_reserva_adjusts_service_cupos_by_difference():
    reservation = {
        "id_reserva": 41,
        "id_cliente": 2,
        "id_servicio": 3,
        "id_tarifa": 4,
        "id_empleado": 5,
        "fecha_inicio": date(2026, 12, 10),
        "fecha_fin": date(2026, 12, 12),
        "cantidad_cupos": 2,
        "tarifa_congelada": Decimal("12.50"),
        "total_calculado": Decimal("50.00"),
        "estado": "CONFIRMADA",
    }
    connection = FakeConnection(reservation)

    assert crud_reservas.actualizar_reserva(
        connection,
        41,
        id_cliente=2,
        id_servicio=3,
        id_tarifa=4,
        id_empleado=5,
        fecha_inicio=date(2026, 12, 10),
        fecha_fin=date(2026, 12, 12),
        cantidad_cupos=4,
        tarifa_congelada=Decimal("12.50"),
        total_calculado=Decimal("100.00"),
        estado="MODIFICADA",
    ) == reservation

    service_query, service_params, _ = connection.queries[-2]
    assert "cupos_disponibles = cupos_disponibles - %s" in service_query
    assert service_params == (2, 3, 2)


# Verifica el CRUD de servicios, su capacidad máxima, sus cupos disponibles y
# el cambio del estado activo.
def referencia_antigua_servicios_crud_handles_active_flag_and_capacity():
    service = {
        "id_servicio": 41,
        "nombre": "Senderismo",
        "descripcion": "Recorrido guiado por el parque.",
        "tarifa": "Alta Verano - 45000/día",
        "id_tarifa": 1,
        "capacidad_maxima": 12,
        "cupos_disponibles": 10,
        "activo": True,
    }
    connection = FakeConnection(service, [service])

    assert crud_servicios.crear_servicio(
        connection,
        "Senderismo",
        "Recorrido guiado por el parque.",
        12,
        10,
        id_tarifa=1,
    ) == 41
    query, params, _ = _last_query(connection)
    assert "INSERT INTO servicios_turisticos" in query
    assert params == (
        "Senderismo",
        "Recorrido guiado por el parque.",
        12,
        10,
        True,
        1,
    )
    assert crud_servicios.obtener_servicio(connection, 41) == service
    assert crud_servicios.listar_servicios(connection) == [service]

    update_values = {
        "nombre": "Senderismo avanzado",
        "descripcion": "Recorrido avanzado por el parque.",
        "id_tarifa": 1,
        "capacidad_maxima": 10,
        "cupos_disponibles": 8,
        "activo": False,
    }
    assert crud_servicios.actualizar_servicio(connection, 41, **update_values) == service
    service_query, service_params, _ = connection.queries[-2]
    assert "descripcion = %s" in service_query
    assert "cupos_disponibles = %s" in service_query
    assert service_params == (
        "Senderismo avanzado",
        "Recorrido avanzado por el parque.",
        10,
        8,
        False,
        1,
        41,
    )

    crud_servicios.eliminar_servicio(connection, 41)
    _assert_missing_update_and_delete(
        connection,
        crud_servicios.actualizar_servicio,
        crud_servicios.eliminar_servicio,
        41,
        update_values,
    )


# Verifica que el CRUD de tarifas conserve el precio decimal, sus fechas de
# vigencia y el estado de la tarifa.
def referencia_antigua_tarifas_crud_keeps_decimal_and_validity_dates():
    tariff = {
        "id_tarifa": 41,
        "temporada": "Verano",
        "precio_por_dia": Decimal("99.90"),
        "fecha_inicio_vigencia": date(2026, 12, 1),
        "fecha_fin_vigencia": date(2027, 3, 1),
        "activa": True,
    }
    connection = FakeConnection(tariff, [tariff])
    create_values = {
        key: value for key, value in tariff.items() if key != "id_tarifa"
    }

    assert crud_tarifas.crear_tarifa(connection, **create_values) == 41
    query, params, _ = _last_query(connection)
    assert "INSERT INTO tarifas" in query
    assert params == (
        "Verano",
        Decimal("99.90"),
        date(2026, 12, 1),
        date(2027, 3, 1),
        True,
    )
    assert crud_tarifas.obtener_tarifa(connection, 41) == tariff
    assert crud_tarifas.listar_tarifas(connection) == [tariff]

    update_values = dict(create_values, activa=False)
    assert crud_tarifas.actualizar_tarifa(connection, 41, **update_values) == tariff
    query, params, _ = connection.queries[-2]
    assert "SET temporada = %s, precio_por_dia = %s" in query
    assert params == (*update_values.values(), 41)

    crud_tarifas.eliminar_tarifa(connection, 41)
    _assert_missing_update_and_delete(
        connection,
        crud_tarifas.actualizar_tarifa,
        crud_tarifas.eliminar_tarifa,
        41,
        update_values,
    )


# Verifica que las contraseñas de empleados se guarden como hash y que nunca
# se devuelvan en las consultas de usuarios.
def test_usuarios_crud_hashes_password_and_does_not_return_hash():
    employee = {
        "id_empleado": 41,
        "documento": "11.222.333-4",
        "nombre": "Luis",
        "apellido": "Rojas",
        "usuario": "lrojas",
        "id_rol": 2,
        "activo": True,
        "nombre_rol": "AGENTE",
    }
    connection = FakeConnection(employee, [employee])

    assert crud_usuarios.crear_usuario(
        connection,
        "11.222.333-4",
        "Luis",
        "Rojas",
        "lrojas",
        2,
        "clave-local-segura",
    ) == 41
    query, params, _ = _last_query(connection)
    assert "password_hash" in query
    assert params[5] != "clave-local-segura"
    assert verify_password("clave-local-segura", params[5])

    assert crud_usuarios.obtener_usuario(connection, 41) == employee
    assert crud_usuarios.listar_usuarios(connection) == [employee]
    query, _, _ = _last_query(connection)
    assert "password_hash" not in query

    update_values = {
        "documento": "11.222.333-4",
        "nombre": "Luis",
        "apellido": "Rojas",
        "usuario": "lrojas",
        "id_rol": 2,
        "activo": True,
    }
    assert crud_usuarios.actualizar_usuario(connection, 41, **update_values) == employee
    query, _, _ = connection.queries[-2]
    assert "password_hash" not in query

    crud_usuarios.actualizar_usuario(
        connection,
        41,
        **update_values,
        password="nueva-clave-segura",
    )
    query, params, _ = connection.queries[-2]
    assert "password_hash = %s" in query
    assert verify_password("nueva-clave-segura", params[-2])

    crud_usuarios.eliminar_usuario(connection, 41)
    _assert_missing_update_and_delete(
        connection,
        crud_usuarios.actualizar_usuario,
        crud_usuarios.eliminar_usuario,
        41,
        update_values,
    )


# Verifica que un error de escritura haga rollback y cierre el cursor sin
# confirmar cambios parciales.
def test_mysql_write_error_rolls_back_and_closes_cursor():
    connection = FakeConnection()
    connection.error = Error("simulated write failure")

    with pytest.raises(Error, match="simulated write failure"):
        crud_clientes.crear_cliente(
            connection,
            "12.345.678-9",
            "Ana",
            "Pérez",
            "ana@example.test",
        )

    assert connection.commits == 0
    assert connection.rollbacks == 1


# Pruebas actualizadas para el esquema con paquetes y cupos por fecha.
# Las pruebas anteriores se conservan como referencia histórica, sin ejecutarse.
# Verifica el total de una reserva con cupos distintos por fecha y el guardado
# de una fila de disponibilidad diaria para cada fecha seleccionada.
def test_reservas_crear_calcula_total_y_guarda_cupos_por_fecha(monkeypatch):
    conn = FakeConnection({"capacidad_maxima": 10})
    verificar = []
    monkeypatch.setattr(crud_reservas, "_verificar_cliente_sin_deuda", lambda *args: None)
    monkeypatch.setattr(crud_reservas, "_validar_cupos_servicios", lambda *args: verificar.append(args))
    monkeypatch.setattr(crud_reservas, "_tarifa_paquete_dia", lambda *args: Decimal("12.50"))
    inicio, fin = date(2026, 12, 10), date(2026, 12, 11)
    assert crud_reservas.crear_reserva(
        conn, 2, 3, 4, 5, inicio, fin, 2, Decimal("12.50"), Decimal("999"),
        cupos_por_fecha={inicio: 2, fin: 3},
    ) == 41
    inserts = [(query, params) for query, params, _ in conn.queries if "INSERT INTO reservas (" in query]
    assert len(inserts) == 1
    params = inserts[0][1]
    assert str(UUID(params[0])) == params[0]
    assert params[8] == 3  # máximo por fecha, no la suma de pasajeros
    assert params[10] == Decimal("62.50")
    assert len([q for q, _, _ in conn.queries if "INSERT INTO reservas_cupos_fecha" in q]) == 2
    assert verificar and conn.commits == 1


# Verifica que la disponibilidad diaria consulte todas las fechas y excluya la
# reserva actual para no contarse dos veces al editarla.
def test_reservas_disponibilidad_excluye_reserva_actual(monkeypatch):
    conn = FakeConnection()
    llamadas = []
    monkeypatch.setattr(crud_reservas, "_validar_paquete_en_rango", lambda *args: None)
    def disponibilidad(cursor, servicio, fecha, excluir=None):
        llamadas.append((servicio, fecha, excluir))
        return 7
    monkeypatch.setattr(crud_reservas, "_cupos_disponibles_dia", disponibilidad)
    assert crud_reservas.obtener_cupos_disponibles(conn, 3, date(2026, 12, 10), date(2026, 12, 12), 41) == 7
    assert len(llamadas) == 3 and all(item[2] == 41 for item in llamadas)


# Verifica que la edición recalcule el total, compruebe el pago existente y
# excluya los cupos de la misma reserva durante la validación.
def test_actualizar_reserva_recalcula_y_excluye_su_propio_cupo(monkeypatch):
    existente = {"id_servicio": 3, "id_paquete": None, "id_cliente": 2, "estado": "CONFIRMADA"}
    conn = FakeConnection(existente)
    class CursorConPago(FakeCursor):
        def execute(self, query, params=()):
            self.query_actual = query
            super().execute(query, params)

        def fetchone(self):
            if "SELECT monto FROM pagos_reserva" in self.query_actual:
                return {"monto": Decimal("100.00")}
            return super().fetchone()

    conn.cursor = lambda dictionary=False: CursorConPago(conn, dictionary)
    verificaciones = []
    monkeypatch.setattr(crud_reservas, "_validar_cupos_servicios", lambda *args: verificaciones.append(args))
    monkeypatch.setattr(crud_reservas, "_tarifa_paquete_dia", lambda *args: Decimal("12.50"))
    monkeypatch.setattr(crud_reservas, "obtener_reserva", lambda *args: existente)
    assert crud_reservas.actualizar_reserva(
        conn, 41, 2, 3, 4, 5, date(2026, 12, 10), date(2026, 12, 11),
        4, Decimal("12.50"), Decimal("999"), "CONFIRMADA",
    ) == existente
    query, params = next((q, p) for q, p, _ in conn.queries if "UPDATE reservas\n" in q)
    assert params[9] == Decimal("100.00")
    assert verificaciones[0][-1] == 41
    assert len([q for q, _, _ in conn.queries if "INSERT INTO reservas_cupos_fecha" in q]) == 2


# Verifica creación y actualización de servicios, guardado de destinos y
# rechazo de un servicio sin destinos obligatorios.
def test_servicios_crear_actualizar_y_validar_requeridos(monkeypatch):
    conn = FakeConnection((0,))
    monkeypatch.setattr(crud_servicios, "_guardar_cupos_por_fecha", lambda *args: None)
    destinos_guardados = []
    monkeypatch.setattr(crud_servicios, "_guardar_destinos_servicio", lambda *args: destinos_guardados.append(args))
    inicio, fin = date(2026, 1, 1), date(2026, 12, 31)
    destinos = {1: {"fecha_inicio": inicio, "fecha_fin": fin, "cupos_maximos": 10}}
    assert crud_servicios.crear_servicio(conn, "Tour", "Desc", "09:00", inicio, fin, 10, id_tarifa=1, destinos=destinos) == 41
    query, params, _ = conn.queries[0]
    assert "INSERT INTO servicios_turisticos" in query and params[6:8] == (10, 10)
    assert destinos_guardados
    monkeypatch.setattr(crud_servicios, "obtener_servicio", lambda *args: {"id_servicio": 41})
    assert crud_servicios.actualizar_servicio(conn, 41, "Tour", "Desc", "09:00", inicio, fin, 10, True, id_tarifa=1) == {"id_servicio": 41}
    with pytest.raises(ValueError):
        crud_servicios.crear_servicio(conn, "Tour", "Desc", "09:00", inicio, fin, 10, id_tarifa=1, destinos={})


# Verifica creación, consulta, actualización y desactivación de una tarifa con
# precio decimal.
def test_tarifas_crud_precio_decimal_y_estado():
    tariff = {"id_tarifa": 41, "temporada": "Verano", "precio_por_dia": Decimal("99.90"), "activa": True}
    conn = FakeConnection(tariff, [tariff])
    assert crud_tarifas.crear_tarifa(conn, "Verano", Decimal("99.90")) == 41
    query, params, _ = _last_query(conn)
    assert "INSERT INTO tarifas" in query and params[1:] == ("Verano", Decimal("99.90"), True)
    assert crud_tarifas.obtener_tarifa(conn, 41) == tariff
    assert crud_tarifas.listar_tarifas(conn) == [tariff]
    assert crud_tarifas.actualizar_tarifa(conn, 41, "Verano", Decimal("99.90"), False) == tariff
    crud_tarifas.eliminar_tarifa(conn, 41)
    assert "SET activa = FALSE" in _last_query(conn)[0]
