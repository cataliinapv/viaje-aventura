import os
from unittest.mock import MagicMock

import pytest

import login
from cruds import crud_clientes, crud_reservas, crud_usuarios
from cruds._db import rut_para_guardar
from interfaz_turismo import FieldSpec, _parse_field
from rut import mostrar_rut_guardado, validar_rut


@pytest.mark.parametrize(("entrada", "esperado"), [
    ("12.345.678-5", "12.345.678-5"),
    ("1.234.567-4", "1.234.567-4"),
    ("9.876.543-k", "9.876.543-K"),
])
def test_admite_los_dos_formatos_y_k(entrada, esperado):
    assert validar_rut(entrada) == esperado
    assert _parse_field(FieldSpec("id_cliente", "RUT", "client"), entrada,
                        option_ids_by_label={esperado: 4}) == 4


@pytest.mark.parametrize("entrada", [
    "", "123456785", "12345678-5", "12.345.6785", "12.34.567-8",
    "123.456.789-0", "12.345.678-A", "12.345.678-55", "1,234,567-4",
])
def test_rechaza_formato_incorrecto(entrada):
    with pytest.raises(ValueError, match="puntos y guion"):
        validar_rut(entrada)


def test_altas_y_ediciones_rechazan_rut_sin_puntos_antes_de_escribir():
    conexion = MagicMock()
    with pytest.raises(ValueError):
        crud_clientes.crear_cliente(conexion, "123456785", "Ana", "Sol", "ana@example.test")
    with pytest.raises(ValueError):
        crud_clientes.actualizar_cliente(conexion, 1, "123456785", "Ana", "Sol", "ana@example.test", None)
    with pytest.raises(ValueError):
        crud_usuarios.crear_usuario(conexion, "123456785", "Ana", "Sol", "agente", 2, "prueba123")
    with pytest.raises(ValueError):
        crud_usuarios.actualizar_usuario(conexion, 1, "123456785", "Ana", "Sol", "agente", 2, True)
    conexion.cursor.assert_not_called()


def test_rut_opcional_en_cupos():
    cursor = MagicMock()
    crud_reservas._guardar_info_cupos(cursor, 12, [{}, {"documento": "9.876.543-k"}])
    assert [call.args[1][-1] for call in cursor.execute.call_args_list] == [None, "9.876.543-K"]
    with pytest.raises(ValueError, match="Cupo 2"):
        crud_reservas._guardar_info_cupos(cursor, 12, [{}, {"documento": "mal"}])


def test_busqueda_historica_y_prevencion_de_duplicados():
    conexion = MagicMock()
    cursor = conexion.cursor.return_value
    cursor.fetchall.return_value = [{"id_cuenta": 5, "documento": "9876543k"}]
    rut = mostrar_rut_guardado("9876543k")
    assert rut == "9.876.543-K"
    assert login._documento_empleado_guardado(conexion, rut) == "9876543k"
    assert "9876543K" in cursor.execute.call_args.args[1]
    with pytest.raises(ValueError, match="otra cuenta"):
        rut_para_guardar(conexion, "clientes", rut)
    assert rut_para_guardar(conexion, "clientes", rut, 5) == rut
    cursor.fetchall.return_value.append({"id_cuenta": 6, "documento": rut})
    with pytest.raises(ValueError, match="varias cuentas"):
        login._documento_empleado_guardado(conexion, rut)


@pytest.mark.skipif(os.getenv("VIAJES_TEST_MYSQL") != "1", reason="Requiere MySQL de prueba")
def test_cliente_historico_en_tabla_temporal():
    from conexion import ReservaRepositorio

    repo = ReservaRepositorio()
    conn = repo.conexion
    cursor = conn.cursor()
    try:
        cursor.execute("CREATE TEMPORARY TABLE plantilla_clientes LIKE clientes")
        cursor.execute("CREATE TEMPORARY TABLE clientes LIKE plantilla_clientes")
        cursor.execute("""INSERT INTO clientes (codigo, documento, nombre, apellido, correo)
                          VALUES (UUID(), '123456785', 'Ana', 'Sol', 'ana@example.test')""")
        cliente_id = cursor.lastrowid
        conn.commit()
        assert crud_clientes.listar_clientes(conn)[0]["documento"] == "12.345.678-5"
        with pytest.raises(ValueError, match="otra cuenta"):
            crud_clientes.crear_cliente(conn, "12.345.678-5", "Otra", "Sol", "otra@example.test")
        crud_clientes.actualizar_cliente(conn, cliente_id, "12.345.678-5", "Ana", "Sol",
                                        "ana@example.test", None)
        assert crud_clientes.obtener_cliente(conn, cliente_id)["documento"] == "12.345.678-5"
    finally:
        cursor.close()
        conn.close()
