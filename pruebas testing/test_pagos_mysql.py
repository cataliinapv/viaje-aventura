"""Pruebas opcionales con tablas temporales aisladas de los datos reales."""

import os
from decimal import Decimal
from datetime import date

import pytest

from conexion import ReservaRepositorio
from cruds import crud_pagos, crud_reservas


@pytest.mark.skipif(os.getenv("VIAJES_TEST_MYSQL") != "1", reason="Requiere MySQL de prueba explícitamente habilitado")
def test_pago_y_boleta_con_tablas_temporales():
    repo = ReservaRepositorio()
    conn = repo.conexion
    cursor = conn.cursor()
    try:
        # Las tablas TEMPORARY ocultan las reales solo en esta conexión y se
        # eliminan automáticamente al cerrar la conexión.
        cursor.execute("""CREATE TEMPORARY TABLE clientes (
            id_cliente INT PRIMARY KEY, nombre VARCHAR(60), apellido VARCHAR(60), documento VARCHAR(30)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TEMPORARY TABLE reservas (
            id_reserva INT PRIMARY KEY, id_cliente INT NOT NULL,
            estado VARCHAR(20), total_calculado DECIMAL(12,2), codigo_trazabilidad CHAR(36)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TEMPORARY TABLE pagos_reserva (
            id_pago INT AUTO_INCREMENT PRIMARY KEY, id_reserva INT NOT NULL UNIQUE,
            medio_pago VARCHAR(10), monto DECIMAL(12,2), folio_simulado CHAR(36),
            fecha_pago DATETIME DEFAULT CURRENT_TIMESTAMP, tipo_registro VARCHAR(10), id_empleado INT NULL
        ) ENGINE=InnoDB""")
        cursor.execute("INSERT INTO clientes VALUES (1, 'Cliente', 'Prueba', '12345678-9')")
        cursor.execute("INSERT INTO reservas VALUES (8, 1, 'POR CONFIRMAR', 12500, 'reserva-prueba')")
        cursor.execute("INSERT INTO reservas VALUES (9, 1, 'POR CONFIRMAR', 12500, 'otra-reserva')")
        conn.commit()
        crud_pagos.registrar_pago(conn, 8, "DEBITO", "CLIENTE", id_cliente=1, monto_esperado=Decimal("12500"))
        pago = crud_pagos.obtener_pago(conn, 8)
        assert pago["monto"] == Decimal("12500.00")
        assert pago["medio_pago"] == "DEBITO"
        assert pago["documento"] == "12345678-9"
        assert crud_pagos.obtener_pago(conn, 9) is None
        cursor.execute("SELECT id_reserva, estado FROM reservas ORDER BY id_reserva")
        assert cursor.fetchall() == [(8, "CONFIRMADA"), (9, "POR CONFIRMAR")]
        with pytest.raises(ValueError, match="Solo se pueden pagar"):
            crud_pagos.registrar_pago(conn, 8, "CREDITO", "CLIENTE", id_cliente=1)
    finally:
        cursor.close()
        repo.cerrar()


@pytest.mark.skipif(os.getenv("VIAJES_TEST_MYSQL") != "1", reason="Requiere MySQL de prueba explícitamente habilitado")
def test_creacion_y_confirmacion_con_mysql_temporal(monkeypatch):
    repo = ReservaRepositorio()
    conn = repo.conexion
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("CREATE TEMPORARY TABLE clientes (id_cliente INT PRIMARY KEY) ENGINE=InnoDB")
        cursor.execute("""CREATE TEMPORARY TABLE reservas (
            id_reserva INT AUTO_INCREMENT PRIMARY KEY, codigo_trazabilidad CHAR(36),
            id_cliente INT, id_servicio INT NULL, id_tarifa INT NULL, id_paquete INT NULL,
            id_empleado INT, fecha_inicio DATE, fecha_fin DATE, cantidad_cupos INT,
            tarifa_congelada DECIMAL(10,2), total_calculado DECIMAL(12,2),
            estado VARCHAR(20), cantidad_menores INT DEFAULT 0, detalles_pasajeros TEXT NULL
        ) ENGINE=InnoDB""")
        cursor.execute("CREATE TEMPORARY TABLE servicios_turisticos (id_servicio INT PRIMARY KEY, capacidad_maxima INT) ENGINE=InnoDB")
        cursor.execute("""CREATE TEMPORARY TABLE reservas_cupos_fecha (
            id_reserva INT, fecha DATE, cantidad_cupos INT, activo BOOLEAN,
            PRIMARY KEY (id_reserva, fecha)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TEMPORARY TABLE pagos_reserva (
            id_pago INT AUTO_INCREMENT PRIMARY KEY, id_reserva INT NOT NULL UNIQUE,
            medio_pago VARCHAR(10), monto DECIMAL(12,2), folio_simulado CHAR(36),
            fecha_pago DATETIME DEFAULT CURRENT_TIMESTAMP, tipo_registro VARCHAR(10), id_empleado INT NULL
        ) ENGINE=InnoDB""")
        cursor.execute("INSERT INTO clientes VALUES (2)")
        cursor.execute("INSERT INTO servicios_turisticos VALUES (3, 10)")
        conn.commit()
        monkeypatch.setattr(crud_reservas, "_validar_cupos_servicios", lambda *args: None)
        monkeypatch.setattr(crud_reservas, "_tarifa_paquete_dia", lambda *args: Decimal("1000"))
        ident = crud_reservas.crear_reserva(
            conn, 2, 3, 4, 5, date(2026, 12, 10), None, 1,
            Decimal("1000"), Decimal("1000"), estado="CONFIRMADA",
            medio_pago="EFECTIVO", tipo_pagador="EMPLEADO", id_empleado_pago=5,
            monto_esperado_pago=Decimal("1000"),
        )
        cursor.execute("SELECT estado, total_calculado FROM reservas WHERE id_reserva=%s", (ident,))
        reserva = cursor.fetchone()
        cursor.execute("SELECT medio_pago, monto FROM pagos_reserva WHERE id_reserva=%s", (ident,))
        pago = cursor.fetchone()
        assert reserva == {"estado": "CONFIRMADA", "total_calculado": Decimal("1000.00")}
        assert pago == {"medio_pago": "EFECTIVO", "monto": Decimal("1000.00")}
        # Una reserva pendiente sin pago bloquea la siguiente. Al pagarla,
        # permite reservar de nuevo sin exigir que el empleado ya la confirme.
        pendiente = crud_reservas.crear_reserva(
            conn, 2, 3, 4, 5, date(2026, 12, 11), None, 1,
            Decimal("1000"), Decimal("1000"), estado="POR CONFIRMAR",
        )
        assert len(crud_reservas.obtener_reservas_sin_pagar(conn, 2)) == 1
        with pytest.raises(ValueError, match="sin pagar"):
            crud_reservas.crear_reserva(
                conn, 2, 3, 4, 5, date(2026, 12, 12), None, 1,
                Decimal("1000"), Decimal("1000"), estado="POR CONFIRMAR",
            )
        crud_pagos.registrar_pago(conn, pendiente, "DEBITO", "CLIENTE", id_cliente=2)
        assert crud_reservas.obtener_reservas_sin_pagar(conn, 2) == []
        otra = crud_reservas.crear_reserva(
            conn, 2, 3, 4, 5, date(2026, 12, 12), None, 1,
            Decimal("1000"), Decimal("1000"), estado="POR CONFIRMAR",
        )
        assert otra != pendiente
    finally:
        cursor.close()
        repo.cerrar()
