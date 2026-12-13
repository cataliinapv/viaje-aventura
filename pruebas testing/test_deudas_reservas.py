from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from cruds import crud_reservas


@pytest.mark.parametrize("medio,tipo,empleado", [
    (None, None, None),
    ("CREDITO", "CLIENTE", None),
    ("EFECTIVO", "EMPLEADO", 3),
])
def test_reserva_nueva_bloqueada_si_hay_deuda(medio, tipo, empleado):
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.fetchone.side_effect = [{"id_cliente": 2}, {"id_reserva": 15}]
    with pytest.raises(ValueError, match="sin pagar"):
        crud_reservas.crear_reserva(
            conn, 2, 4, 5, 3, date(2026, 12, 15), None, 1,
            Decimal("1000"), Decimal("1000"), estado="POR CONFIRMAR",
            medio_pago=medio, tipo_pagador=tipo, id_empleado_pago=empleado,
        )
    assert "FOR UPDATE" in cursor.execute.call_args_list[0].args[0]
    assert "FOR UPDATE" in cursor.execute.call_args_list[1].args[0]
    assert not any("INSERT INTO reservas (" in c.args[0] for c in cursor.execute.call_args_list)
    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()


def test_consulta_solo_pendientes_sin_pago_suficiente():
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.fetchall.return_value = [{"id_reserva": 1}]
    assert crud_reservas.obtener_reservas_sin_pagar(conn, 2) == [{"id_reserva": 1}]
    sql, parametros = cursor.execute.call_args.args
    assert "r.estado = 'POR CONFIRMAR'" in sql
    assert "COALESCE(p.monto, 0) < r.total_calculado" in sql
    assert parametros == (2,)
