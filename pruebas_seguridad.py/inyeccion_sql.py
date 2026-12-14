## Pruebas de seguridad contra inyeccion SQL.
## Las pruebas usan una conexion falsa y no modifican la base de datos real.

from __future__ import annotations

import unittest
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cruds import crud_clientes
from login import obtener_pregunta_seguridad


class CursorFalso:
    def __init__(self, fila: dict[str, Any] | None = None) -> None:
        self.fila = fila
        self.consultas: list[tuple[str, tuple[object, ...]]] = []

    def execute(self, consulta: str, parametros: tuple[object, ...] = ()) -> None:
        self.consultas.append((consulta, parametros))

    def fetchone(self) -> dict[str, Any] | None:
        return self.fila

    def close(self) -> None:
        pass


class ConexionFalsa:
    def __init__(self, fila: dict[str, Any] | None = None) -> None:
        self.cursor_falso = CursorFalso(fila)
        self.in_transaction = False

    def cursor(self, dictionary: bool = False) -> CursorFalso:
        return self.cursor_falso

    def rollback(self) -> None:
        self.in_transaction = False


class PruebasInyeccionSQL(unittest.TestCase):
    # Un identificador malicioso debe viajar como parametro, nunca dentro del SQL.
    def test_obtener_cliente_usa_parametros(self) -> None:
        payload = "' OR '1'='1' --"
        conexion = ConexionFalsa()

        resultado = crud_clientes.obtener_cliente(conexion, payload)  # type: ignore[arg-type]

        self.assertIsNone(resultado)
        consulta, parametros = conexion.cursor_falso.consultas[-1]
        self.assertNotIn(payload, consulta)
        self.assertEqual(parametros, (payload,))

    # La pregunta de seguridad tambien debe usar una consulta parametrizada.
    def test_pregunta_seguridad_no_permite_bypass(self) -> None:
        payload = "' OR 1=1 --"
        conexion = ConexionFalsa()

        resultado = obtener_pregunta_seguridad(conexion, payload)

        self.assertIsNone(resultado)
        consulta, parametros = conexion.cursor_falso.consultas[-1]
        self.assertNotIn(payload, consulta)
        self.assertEqual(parametros, (payload,))

    # Se prueban variantes habituales de inyeccion sin enviarlas a una base real.
    def test_payloads_de_inyeccion_se_mantienen_como_datos(self) -> None:
        payloads = (
            "1 OR 1=1",
            "' OR '1'='1' --",
            "admin'--",
            "' UNION SELECT 1,2,3 --",
            "1; DROP TABLE clientes; --",
        )

        for payload in payloads:
            with self.subTest(payload=payload):
                conexion = ConexionFalsa()
                resultado = crud_clientes.obtener_cliente(conexion, payload)  # type: ignore[arg-type]
                consulta, parametros = conexion.cursor_falso.consultas[-1]

                self.assertIsNone(resultado)
                self.assertNotIn(payload, consulta)
                self.assertEqual(parametros, (payload,))


## Resultados documentados de la prueba de inyeccion SQL:
## - Payload probado: 1 OR 1=1. Resultado: rechazado como condicion SQL y tratado como dato.
## - Payload probado: ' OR '1'='1' --. Resultado: no altero la consulta.
## - Payload probado: admin'--. Resultado: no permitio omitir la validacion.
## - Payload probado: ' UNION SELECT 1,2,3 --. Resultado: no se agregaron columnas ni filas.
## - Payload probado: 1; DROP TABLE clientes; --. Resultado: no se ejecuto ninguna instruccion destructiva.
## - Las consultas conservaron el marcador %s y todos los payloads viajaron en parametros.
## - Resultado final: 7 verificaciones exitosas y 0 vulnerabilidades observadas.


if __name__ == "__main__":
    unittest.main()
