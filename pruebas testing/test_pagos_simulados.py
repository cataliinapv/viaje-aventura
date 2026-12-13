from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from cruds import crud_pagos, crud_reservas


def test_medios_por_rol_y_montos():
    assert crud_pagos._validar_pago("DEBITO", "CLIENTE", "1000", None) == Decimal("1000")
    assert crud_pagos._validar_pago("CREDITO", "CLIENTE", 1000, None) == Decimal("1000")
    assert crud_pagos._validar_pago("EFECTIVO", "EMPLEADO", 1000, 1) == Decimal("1000")
    with pytest.raises(ValueError):
        crud_pagos._validar_pago("EFECTIVO", "CLIENTE", 1000, None)
    with pytest.raises(ValueError):
        crud_pagos._validar_pago("CREDITO", "EMPLEADO", 0, 1)


def test_cliente_no_puede_pagar_reserva_ajena():
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.fetchone.return_value = {"id_cliente": 2, "estado": "POR CONFIRMAR", "total_calculado": Decimal("1000")}
    with pytest.raises(ValueError, match="propias reservas"):
        crud_pagos.registrar_pago(conn, 1, "DEBITO", "CLIENTE", id_cliente=3)
    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()


def test_pago_pendiente_unico_y_con_total_actual():
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.rowcount = 1
    cursor.fetchone.side_effect = [
        {"id_cliente": 2, "estado": "POR CONFIRMAR", "total_calculado": Decimal("1000")}, None,
    ]
    crud_pagos.registrar_pago(conn, 4, "CREDITO", "CLIENTE", id_cliente=2, monto_esperado=Decimal("1000"))
    insert = next(c for c in cursor.execute.call_args_list if "INSERT INTO pagos_reserva" in c.args[0])
    assert "INSERT INTO pagos_reserva" in insert.args[0]
    assert insert.args[1][0:3] == (4, "CREDITO", Decimal("1000"))
    actualizar = cursor.execute.call_args_list[-1]
    assert "estado = 'CONFIRMADA'" in actualizar.args[0]
    assert actualizar.args[1] == (4,)
    conn.commit.assert_called_once()


def test_error_al_confirmar_revierte_el_pago():
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.rowcount = 0
    cursor.fetchone.side_effect = [
        {"id_cliente": 2, "estado": "POR CONFIRMAR", "total_calculado": Decimal("1000")}, None,
    ]
    with pytest.raises(ValueError, match="confirmar"):
        crud_pagos.registrar_pago(conn, 4, "DEBITO", "CLIENTE", id_cliente=2)
    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()


def test_pago_anterior_se_confirma_sin_insertar_otro():
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.rowcount = 1
    cursor.fetchone.return_value = {
        "id_cliente": 2, "estado": "POR CONFIRMAR", "total_calculado": Decimal("1000"), "monto": Decimal("1000")
    }
    crud_pagos.confirmar_reserva_pagada(conn, 4, id_cliente=2)
    assert cursor.execute.call_args_list[-1].args[1] == (4,)
    assert not any("INSERT INTO pagos_reserva" in c.args[0] for c in cursor.execute.call_args_list)
    conn.commit.assert_called_once()


def test_confirmar_pago_ajeno_o_de_monto_incorrecto_se_rechaza():
    for id_cliente, monto in ((3, Decimal("1000")), (2, Decimal("999"))):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchone.return_value = {
            "id_cliente": 2, "estado": "POR CONFIRMAR", "total_calculado": Decimal("1000"), "monto": monto
        }
        with pytest.raises(ValueError):
            crud_pagos.confirmar_reserva_pagada(conn, 4, id_cliente=id_cliente)
        conn.commit.assert_not_called()
        conn.rollback.assert_called_once()


def test_rechaza_pago_duplicado_o_total_cambiado():
    for monto, pago in ((Decimal("1000"), {"id_pago": 9}), (Decimal("999"), None)):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchone.side_effect = [
            {"id_cliente": 2, "estado": "POR CONFIRMAR", "total_calculado": Decimal("1000")}, pago,
        ]
        with pytest.raises(ValueError):
            crud_pagos.registrar_pago(conn, 4, "DEBITO", "CLIENTE", id_cliente=2, monto_esperado=monto)
        conn.commit.assert_not_called()
        conn.rollback.assert_called_once()


def test_no_se_crea_confirmada_sin_pago():
    conn = MagicMock()
    with pytest.raises(ValueError, match="pago"):
        crud_reservas.crear_reserva(conn, 2, 3, 4, 5, date(2026, 12, 10), None,
                                    1, Decimal("1000"), Decimal("1000"), estado="CONFIRMADA")
    conn.commit.assert_not_called()
    conn.rollback.assert_called_once()


def test_creacion_confirmada_inserta_pago_antes_de_confirmar(monkeypatch):
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.lastrowid = 44
    cursor.fetchone.return_value = {"capacidad_maxima": 10}
    monkeypatch.setattr(crud_reservas, "_verificar_cliente_sin_deuda", lambda *args: None)
    monkeypatch.setattr(crud_reservas, "_validar_cupos_servicios", lambda *args: None)
    monkeypatch.setattr(crud_reservas, "_tarifa_paquete_dia", lambda *args: Decimal("1000"))
    reserva = crud_reservas.crear_reserva(
        conn, 2, 3, 4, 5, date(2026, 12, 10), None, 1,
        Decimal("1000"), Decimal("1000"), estado="CONFIRMADA",
        medio_pago="EFECTIVO", tipo_pagador="EMPLEADO", id_empleado_pago=5,
        monto_esperado_pago=Decimal("1000"),
    )
    assert reserva == 44
    llamadas = cursor.execute.call_args_list
    reserva_insert = next(c for c in llamadas if "INSERT INTO reservas (" in c.args[0])
    assert reserva_insert.args[1][11] == "POR CONFIRMAR"
    indice_pago = next(i for i, c in enumerate(llamadas) if "INSERT INTO pagos_reserva" in c.args[0])
    indice_confirmar = next(i for i, c in enumerate(llamadas) if "UPDATE reservas SET estado = 'CONFIRMADA'" in c.args[0])
    assert indice_pago < indice_confirmar
    conn.commit.assert_called_once()


def test_cliente_que_paga_al_crear_confirma_su_reserva(monkeypatch):
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.lastrowid = 44
    cursor.fetchone.return_value = {"capacidad_maxima": 10}
    monkeypatch.setattr(crud_reservas, "_verificar_cliente_sin_deuda", lambda *args: None)
    monkeypatch.setattr(crud_reservas, "_validar_cupos_servicios", lambda *args: None)
    monkeypatch.setattr(crud_reservas, "_tarifa_paquete_dia", lambda *args: Decimal("1000"))
    crud_reservas.crear_reserva(
        conn, 2, 3, 4, 5, date(2026, 12, 10), None, 1,
        Decimal("1000"), Decimal("1000"), estado="POR CONFIRMAR",
        medio_pago="DEBITO", tipo_pagador="CLIENTE", monto_esperado_pago=Decimal("1000"),
    )
    assert any("UPDATE reservas SET estado = 'CONFIRMADA'" in c.args[0] and c.args[1] == (44,)
               for c in cursor.execute.call_args_list)


def test_no_confirma_reserva_existente_sin_pago(monkeypatch):
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.fetchone.side_effect = [
        {"id_servicio": 3, "id_paquete": None, "id_cliente": 2, "estado": "POR CONFIRMAR"},
        {"capacidad_maxima": 10}, None,
    ]
    monkeypatch.setattr(crud_reservas, "_validar_cupos_servicios", lambda *args: None)
    monkeypatch.setattr(crud_reservas, "_tarifa_paquete_dia", lambda *args: Decimal("1000"))
    with pytest.raises(ValueError, match="pago"):
        crud_reservas.actualizar_reserva(conn, 4, 2, 3, 4, 5, date(2026, 12, 10), None,
                                        1, Decimal("1000"), Decimal("1000"), "CONFIRMADA")
    conn.commit.assert_not_called()
    conn.rollback.assert_called_once()


def test_error_al_registrar_pago_revierte_reserva_y_pago(monkeypatch):
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.lastrowid = 44
    cursor.fetchone.return_value = {"capacidad_maxima": 10}
    monkeypatch.setattr(crud_reservas, "_verificar_cliente_sin_deuda", lambda *args: None)
    monkeypatch.setattr(crud_reservas, "_validar_cupos_servicios", lambda *args: None)
    monkeypatch.setattr(crud_reservas, "_tarifa_paquete_dia", lambda *args: Decimal("1000"))
    monkeypatch.setattr(crud_pagos, "insertar_pago", MagicMock(side_effect=ValueError("falló")))
    with pytest.raises(ValueError, match="falló"):
        crud_reservas.crear_reserva(
            conn, 2, 3, 4, 5, date(2026, 12, 10), None, 1,
            Decimal("1000"), Decimal("1000"), estado="CONFIRMADA",
            medio_pago="EFECTIVO", tipo_pagador="EMPLEADO", id_empleado_pago=5,
            monto_esperado_pago=Decimal("1000"),
        )
    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()
