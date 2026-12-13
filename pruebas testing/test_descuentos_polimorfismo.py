from decimal import Decimal
from datetime import date
from unittest.mock import MagicMock

import pytest

from cruds.abstracciones import ModuloCRUDPaquetes, ModuloCRUDReservas
from cruds.crud_reservas import aplicar_descuento_paquete
from cruds import crud_reservas
from cruds.descuentos import validar_porcentaje
from interfaz_turismo import FieldSpec, _crear_operaciones_modulos, _parse_field
from modelos import PaqueteTuristico


@pytest.mark.parametrize("valor", ["-1", "100.01", "NaN", "Infinity", "abc"])
def test_porcentajes_fuera_de_rango_se_rechazan_en_calculo_y_formulario(valor):
    with pytest.raises(ValueError):
        validar_porcentaje(valor)
    with pytest.raises(ValueError):
        aplicar_descuento_paquete(Decimal("10000"), valor, 2)
    with pytest.raises(ValueError):
        aplicar_descuento_paquete(Decimal("10000"), valor, 1)
    with pytest.raises(ValueError):
        _parse_field(FieldSpec("descuento", "Descuento", "discount"), valor)


@pytest.mark.parametrize("porcentaje,esperado", [
    ("0", Decimal("10000")),
    ("25", Decimal("7500.00")),
    ("100", Decimal("0.00")),
])
def test_limites_de_descuento_no_generan_montos_negativos(porcentaje, esperado):
    assert aplicar_descuento_paquete(Decimal("10000"), Decimal(porcentaje), 2) == esperado
    assert PaqueteTuristico(descuento_porcentaje=porcentaje).getDescuentoPorcentaje() == Decimal(porcentaje)


def test_fabrica_entrega_implementaciones_polimorficas():
    modulos = _crear_operaciones_modulos()
    assert isinstance(modulos["reservas"], ModuloCRUDReservas)
    assert isinstance(modulos["paquetes"], ModuloCRUDPaquetes)


def test_reservas_valida_seleccion_antes_de_llamar_crud():
    crear = MagicMock(return_value=9)
    actualizar = MagicMock(return_value={"id_reserva": 9})
    modulo = ModuloCRUDReservas(lambda conn: [], crear, actualizar, lambda conn, id: None)
    with pytest.raises(ValueError):
        modulo.crear(None, id_servicio=None, id_paquete=None)
    with pytest.raises(ValueError):
        modulo.actualizar(None, 9, id_servicio=1, id_paquete=2)
    crear.assert_not_called()
    actualizar.assert_not_called()
    assert modulo.crear(None, id_servicio=1, id_paquete=None, id_tarifa=2) == 9
    assert modulo.actualizar(None, 9, id_servicio=None, id_paquete=2, id_tarifa=None) == {"id_reserva": 9}


def test_paquetes_valida_descuentos_antes_de_llamar_crud():
    crear = MagicMock(return_value=4)
    actualizar = MagicMock(return_value={"id_paquete": 4})
    modulo = ModuloCRUDPaquetes(lambda conn: [], crear, actualizar, lambda conn, id: None)
    with pytest.raises(ValueError):
        modulo.crear(None, descuento_porcentaje=101, servicios={1: 0})
    with pytest.raises(ValueError):
        modulo.actualizar(None, 4, descuento_porcentaje=0, servicios={1: 101})
    crear.assert_not_called()
    actualizar.assert_not_called()
    assert modulo.crear(None, descuento_porcentaje=100, servicios={1: 0}) == 4


def test_reserva_gratuita_muestra_error_antes_de_insertar(monkeypatch):
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.fetchone.return_value = {"capacidad_maxima": 10}
    monkeypatch.setattr(crud_reservas, "_verificar_cliente_sin_deuda", lambda *args: None)
    monkeypatch.setattr(crud_reservas, "_validar_cupos_servicios", lambda *args: None)
    monkeypatch.setattr(crud_reservas, "_tarifa_paquete_dia", lambda *args: Decimal("0"))
    with pytest.raises(ValueError, match="mayores que cero"):
        crud_reservas.crear_reserva(
            conn, 1, 2, 3, 4, date(2026, 12, 1), date(2026, 12, 1),
            1, Decimal("100"), Decimal("100"),
        )
    assert not any("INSERT INTO reservas (" in call.args[0] for call in cursor.execute.call_args_list)
