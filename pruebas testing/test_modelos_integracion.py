"""Comprueba la conversión entre modelos, interfaz y funciones CRUD."""

import unittest
import inspect
import modelos
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

from cruds.abstracciones import ModuloCRUDFunciones
from cruds import crud_paquetes, crud_reservas, crud_servicios
from modelos import (Cliente, Empleado, Reserva, SesionAutenticacion, ServicioDestino,
                     ServicioTuristicoCupoFecha, PaqueteTuristicoServicio, ReservaCupoPersona)


class ModelosIntegracionTest(unittest.TestCase):
    def test_cada_campo_publico_tiene_getter_y_setter_correctos(self):
        for _, clase in inspect.getmembers(modelos, inspect.isclass):
            if clase is modelos.ModeloTabla or not issubclass(clase, modelos.ModeloTabla):
                continue
            entidad = clase()
            for campo in clase.campos:
                nombre = "".join(parte.capitalize() for parte in campo.split("_"))
                with self.subTest(modelo=clase.__name__, campo=campo):
                    if campo in clase.campos_sensibles:
                        self.assertFalse(hasattr(entidad, "get" + nombre))
                        self.assertFalse(hasattr(entidad, "set" + nombre))
                    else:
                        setter = getattr(entidad, "set" + nombre)
                        getter = getattr(entidad, "get" + nombre)
                        setter(None)
                        self.assertIsNone(getter())
                        self.assertIn(campo, entidad)

    def test_listado_devuelve_objetos_y_conserva_campos_calculados(self):
        modulo = ModuloCRUDFunciones(
            lambda conn: [{"id_reserva": 7, "estado": "CONFIRMADA", "cliente_nombre": "Ana"}],
            lambda conn, **valores: 7,
            lambda conn, record_id, **valores: valores,
            lambda conn, record_id: None,
            modelo=Reserva,
        )
        reserva = modulo.listar(None)[0]
        self.assertIsInstance(reserva, Reserva)
        self.assertEqual(reserva.getEstado(), "CONFIRMADA")
        self.assertEqual(reserva.get("cliente_nombre"), "Ana")
        self.assertEqual(reserva["id_reserva"], 7)

    def test_guardado_conserva_datos_de_formulario_y_relaciones(self):
        recibidos = {}

        def crear(conn, **valores):
            recibidos.update(valores)
            return 8

        modulo = ModuloCRUDFunciones(
            lambda conn: [], crear, lambda conn, record_id, **valores: valores,
            lambda conn, record_id: None, modelo=Reserva,
        )
        self.assertEqual(modulo.crear(None, id_cliente=3, pasajeros=[{"nombre": "Ana"}]), 8)
        self.assertEqual(recibidos, {"id_cliente": 3, "pasajeros": [{"nombre": "Ana"}]})

    def test_getter_setter_y_copia_del_modelo(self):
        cliente = Cliente(nombre="Ana")
        cliente.setNombre("María")
        self.assertEqual(cliente.getNombre(), "María")
        copia = cliente.to_dict()
        copia["nombre"] = "Otra"
        self.assertEqual(cliente.getNombre(), "María")

    def test_hashes_no_se_exponen_en_modelos_ni_getters(self):
        for modelo, campo, metodo in (
            (Cliente, "password_hash", "getPasswordHash"),
            (Cliente, "respuesta_seguridad_hash", "getRespuestaSeguridadHash"),
            (Empleado, "password_hash", "getPasswordHash"),
            (SesionAutenticacion, "token_hash", "getTokenHash"),
        ):
            with self.subTest(modelo=modelo.__name__, campo=campo):
                entidad = modelo.from_mapping({campo: "hash", "dato_calculado": "visible"})
                self.assertNotIn(campo, entidad.to_dict())
                self.assertEqual(entidad["dato_calculado"], "visible")
                self.assertFalse(hasattr(entidad, metodo))
                with self.assertRaises(AttributeError):
                    entidad.get_valor(campo)
                with self.assertRaises(AttributeError):
                    entidad.set_valor(campo, "otro")

    def test_password_de_formulario_llega_al_crud(self):
        recibidos = {}

        def crear(conn, **valores):
            recibidos.update(valores)
            return 1

        modulo = ModuloCRUDFunciones(
            lambda conn: [], crear, lambda conn, record_id, **valores: valores,
            lambda conn, record_id: None, modelo=Cliente,
        )
        modulo.crear(None, nombre="Ana", password="contraseña de prueba")
        self.assertEqual(recibidos["password"], "contraseña de prueba")

    def test_cupos_invalidos_se_rechazan_en_setters(self):
        reserva = Reserva(cantidad_cupos=2, cantidad_menores=0)
        with self.assertRaises(ValueError):
            reserva.setCantidadCupos(-1)
        with self.assertRaises(ValueError):
            reserva.setCantidadMenores(-1)
        self.assertEqual(reserva.getCantidadCupos(), 2)

    def test_validaciones_de_descuentos_fechas_y_menores(self):
        relacion = ServicioDestino(fecha_inicio=date(2026, 1, 1), fecha_fin=date(2026, 1, 2), cupos_maximos=2)
        with self.assertRaises(ValueError):
            relacion.setFechaFin(date(2025, 12, 31))
        with self.assertRaises(ValueError):
            relacion.setCuposMaximos(0)
        paquete = PaqueteTuristicoServicio(descuento_porcentaje=Decimal("15"))
        with self.assertRaises(ValueError):
            paquete.setDescuentoPorcentaje(Decimal("101"))
        reserva = Reserva(cantidad_cupos=2, cantidad_menores=1)
        with self.assertRaises(ValueError):
            reserva.setCantidadMenores(3)
        self.assertEqual(reserva.getCantidadMenores(), 1)

    def test_getters_secundarios_corresponden_a_su_campo(self):
        cupo = ServicioTuristicoCupoFecha(id_servicio=4, fecha=date(2026, 2, 1), cupos_maximos=10)
        self.assertEqual((cupo.getIdServicio(), cupo.getFecha(), cupo.getCuposMaximos()),
                         (4, date(2026, 2, 1), 10))
        cupo.setCuposMaximos(5)
        self.assertEqual(cupo.getCuposMaximos(), 5)

    def test_lecturas_secundarias_devuelven_clases_compatibles_con_vista(self):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchall.return_value = [{"numero_cupo": 1, "nombre": "Ana"}]
        pasajero = crud_reservas.obtener_info_cupos(conn, 1)[0]
        self.assertIsInstance(pasajero, ReservaCupoPersona)
        self.assertEqual(pasajero.getNombre(), "Ana")
        cursor.fetchall.return_value = [{"id_destino": 2, "nombre": "Chiloé", "cupos_maximos": 5}]
        destino = crud_servicios.listar_destinos_servicio(conn, 1)[0]
        self.assertIsInstance(destino, ServicioDestino)
        self.assertEqual(destino["nombre"], "Chiloé")
        cursor.fetchall.return_value = [{"id_servicio": 3, "descuento_porcentaje": Decimal("5"), "nombre": "Tour"}]
        servicio = crud_paquetes.listar_servicios_paquete(conn, 1)[0]
        self.assertIsInstance(servicio, PaqueteTuristicoServicio)
        self.assertEqual(servicio.getDescuentoPorcentaje(), Decimal("5"))


if __name__ == "__main__":
    unittest.main()
