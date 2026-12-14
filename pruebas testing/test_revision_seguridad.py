"""Pruebas de seguridad y disponibilidad sin modificar la base de datos."""

import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import login
from cruds.auditoria import exportar_filas_excel, exportar_tabla_csv
from cruds.crud_reservas import _cupos_disponibles_dia


class RevisionSeguridadTest(unittest.TestCase):
    def test_respuesta_incorrecta_registra_intento_y_confirma(self):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchone.side_effect = [
            {"id_cliente": 1, "activo": True, "fecha_baja": None,
             "bloqueado_hasta": None, "respuesta_seguridad_hash": "hash"},
            {"intentos_fallidos": 1},
        ]
        with patch.object(login, "verify_password", return_value=False):
            with self.assertRaises(ValueError):
                login.recuperar_password_cliente(conn, "usuario", "incorrecta", "nueva1234")
        conn.commit.assert_called_once()
        self.assertTrue(any("intentos_fallidos = intentos_fallidos + 1" in call.args[0]
                            for call in cursor.execute.call_args_list))

    def test_reset_admin_cuenta_intentos_de_clave_incorrecta(self):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchone.side_effect = [
            {"id_empleado": 2, "password_hash": "hash", "bloqueado_hasta": None},
            {"intentos_fallidos": 1},
        ]
        with patch.object(login, "verify_password", return_value=False):
            with self.assertRaises(ValueError):
                login.restablecer_password_admin(conn, "12.345.678-5", "incorrecta", "cliente", "u", "nueva1234")
        conn.commit.assert_called_once()

    def test_disponibilidad_descuenta_reservas_pendientes(self):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {"cupos_disponibles": 4, "fecha_inicio_disponibilidad": date(2026, 1, 1),
             "fecha_fin_disponibilidad": date(2026, 12, 31)},
            None, {"cupos_destino": 4},
        ]
        self.assertEqual(_cupos_disponibles_dia(cursor, 1, date(2026, 2, 1)), 4)
        self.assertIn("'POR CONFIRMAR'", cursor.execute.call_args_list[0].args[0])
        self.assertIn("'POR CONFIRMAR'", cursor.execute.call_args_list[2].args[0])

    def test_exportacion_omite_hashes_y_no_crea_formulas(self):
        from openpyxl import load_workbook
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchall.return_value = [{"nombre": "=1+1", "password_hash": "secreto"}]
        cursor.description = [("nombre",), ("password_hash",)]
        with TemporaryDirectory() as carpeta:
            csv_path = exportar_tabla_csv(conn, "clientes", Path(carpeta) / "clientes.csv")
            texto = csv_path.read_text(encoding="utf-8-sig")
            self.assertNotIn("secreto", texto)
            self.assertNotIn("password_hash", texto)
            excel = exportar_filas_excel(["nombre"], [["=1+1"]], Path(carpeta) / "vista.xlsx")
            workbook = load_workbook(excel)
            self.assertEqual(workbook.active["A2"].data_type, "s")
            workbook.close()


if __name__ == "__main__":
    unittest.main()
