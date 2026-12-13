from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

from interfaz_turismo import TurismoApp


def _app(record):
    return SimpleNamespace(
        root=None, connection=MagicMock(), role="CLIENTE", employee={"id_cliente": 2},
        _reserva_seleccionada_para_pago=lambda: record,
        _seleccionar_medio_pago=MagicMock(return_value="DEBITO"),
        _recargar_reserva_seleccionada=MagicMock(),
        _mostrar_boleta_simulada=MagicMock(),
    )


def test_pagar_solo_registra_reserva_seleccionada(monkeypatch):
    app = _app({"id_reserva": 44, "estado": "POR CONFIRMAR", "total_calculado": Decimal("1000")})
    monkeypatch.setattr("interfaz_turismo.crud_pagos.obtener_pago", lambda *args: None)
    registrar = MagicMock()
    monkeypatch.setattr("interfaz_turismo.crud_pagos.registrar_pago", registrar)
    monkeypatch.setattr("interfaz_turismo.messagebox.showinfo", lambda *args, **kwargs: None)
    TurismoApp._pagar_reserva(app)
    assert registrar.call_args.args[1] == 44
    app._recargar_reserva_seleccionada.assert_called_once_with(44)


def test_pago_anterior_se_confirma_sin_nuevo_pago(monkeypatch):
    app = _app({"id_reserva": 44, "estado": "POR CONFIRMAR", "total_calculado": Decimal("1000")})
    monkeypatch.setattr("interfaz_turismo.crud_pagos.obtener_pago", lambda *args: {"id_pago": 5})
    confirmar, registrar = MagicMock(), MagicMock()
    monkeypatch.setattr("interfaz_turismo.crud_pagos.confirmar_reserva_pagada", confirmar)
    monkeypatch.setattr("interfaz_turismo.crud_pagos.registrar_pago", registrar)
    monkeypatch.setattr("interfaz_turismo.messagebox.askyesno", lambda *args, **kwargs: True)
    monkeypatch.setattr("interfaz_turismo.messagebox.showinfo", lambda *args, **kwargs: None)
    TurismoApp._pagar_reserva(app)
    confirmar.assert_called_once_with(app.connection, 44, id_cliente=2)
    registrar.assert_not_called()
    app._seleccionar_medio_pago.assert_not_called()


def test_ver_boleta_exige_confirmada_y_usa_reserva_seleccionada(monkeypatch):
    app = _app({"id_reserva": 44, "estado": "POR CONFIRMAR"})
    obtener = MagicMock(return_value={"id_pago": 5})
    monkeypatch.setattr("interfaz_turismo.crud_pagos.obtener_pago", obtener)
    monkeypatch.setattr("interfaz_turismo.messagebox.showinfo", lambda *args, **kwargs: None)
    TurismoApp._ver_boleta(app)
    obtener.assert_not_called()
    app._reserva_seleccionada_para_pago = lambda: {"id_reserva": 45, "estado": "CONFIRMADA"}
    TurismoApp._ver_boleta(app)
    obtener.assert_called_once_with(app.connection, 45)
    app._mostrar_boleta_simulada.assert_called_once_with({"id_pago": 5})
