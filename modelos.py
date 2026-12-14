"""Modelos de dominio para las tablas de Viajes Turismo.

Las entidades se usan en los módulos de la interfaz y se convierten a los
parámetros esperados por los CRUD al guardar. Los resultados de consultas
pueden incluir campos calculados o nombres de otras tablas.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, ClassVar
from cruds.descuentos import validar_porcentaje


def _camel(campo: str) -> str:
    return "".join(parte.capitalize() for parte in campo.split("_"))


class ModeloTabla(Mapping[str, Any]):
    """Datos de una entidad; los hashes de autenticación no se exponen."""

    campos: ClassVar[tuple[str, ...]] = ()
    campos_sensibles: ClassVar[frozenset[str]] = frozenset({
        "password_hash", "respuesta_seguridad_hash", "token_hash",
    })

    def __init__(self, **valores: Any) -> None:
        self.__valores: dict[str, Any] = {}
        self.__complementos: dict[str, Any] = {}
        for campo, valor in valores.items():
            if campo not in self.campos:
                raise AttributeError(f"El campo «{campo}» no pertenece a {type(self).__name__}.")
            self.set_valor(campo, valor)

    def get_valor(self, campo: str) -> Any:
        if campo in self.campos_sensibles:
            raise AttributeError("Los hashes de seguridad no se exponen en los modelos.")
        if campo not in self.campos:
            raise AttributeError(f"El campo «{campo}» no pertenece a {type(self).__name__}.")
        return self.__valores.get(campo)

    def set_valor(self, campo: str, valor: Any) -> None:
        if campo in self.campos_sensibles:
            raise AttributeError("Los hashes de seguridad se administran mediante autenticación.")
        if campo not in self.campos:
            raise AttributeError(f"El campo «{campo}» no pertenece a {type(self).__name__}.")
        no_negativos = {"cantidad_menores", "cupos_disponibles", "cupos_maximos", "intentos_fallidos"}
        positivos = {"capacidad_maxima", "cantidad_cupos", "numero_cupo"}
        if valor is not None and campo in no_negativos | positivos:
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ValueError(f"El campo «{campo}» debe ser un número entero.")
            if valor < (1 if campo in positivos else 0):
                raise ValueError(f"El campo «{campo}» tiene un valor fuera del rango permitido.")
            if campo == "cupos_maximos" and isinstance(self, ServicioDestino) and valor == 0:
                raise ValueError("El destino debe tener al menos un cupo.")
        if valor is not None and campo.startswith("id_"):
            if isinstance(valor, bool) or not isinstance(valor, int) or valor < 1:
                raise ValueError(f"El campo «{campo}» debe ser un identificador positivo.")
        if valor is not None and campo in {"activo", "activa", "revocada"}:
            if valor not in (True, False, 0, 1):
                raise ValueError(f"El campo «{campo}» debe indicar sí o no.")
        if valor is not None and campo == "fecha":
            if not isinstance(valor, date) or isinstance(valor, datetime):
                raise ValueError("El campo «fecha» debe ser una fecha válida.")
        if valor is not None and campo == "descuento_porcentaje":
            valor = validar_porcentaje(valor)
        if valor is not None and campo in {
            "precio_por_dia", "tarifa_congelada", "total_calculado",
            "costo_diario_por_persona", "tarifa_diaria_congelada", "monto",
        }:
            try:
                monto = Decimal(str(valor))
            except (InvalidOperation, ValueError) as exc:
                raise ValueError(f"El campo «{campo}» debe ser un monto válido.") from exc
            if not monto.is_finite() or monto < 0 or (campo in {"precio_por_dia", "tarifa_congelada", "total_calculado"} and monto == 0):
                raise ValueError(f"El campo «{campo}» debe ser un monto válido.")
        pares_fecha = {"fecha_inicio": "fecha_fin", "fecha_inicio_disponibilidad": "fecha_fin_disponibilidad"}
        if valor is not None and campo in set(pares_fecha) | set(pares_fecha.values()):
            if not isinstance(valor, date) or isinstance(valor, datetime):
                raise ValueError(f"El campo «{campo}» debe ser una fecha.")
            for inicio, fin in pares_fecha.items():
                if campo in {inicio, fin}:
                    desde = valor if campo == inicio else self.__valores.get(inicio)
                    hasta = valor if campo == fin else self.__valores.get(fin)
                    if desde is not None and hasta is not None and desde > hasta:
                        raise ValueError("La fecha de término no puede ser anterior a la de inicio.")
        if valor is not None and campo == "estado" and isinstance(self, Reserva):
            if valor not in {"CONFIRMADA", "POR CONFIRMAR", "CANCELADA", "FINALIZADA"}:
                raise ValueError("Estado de reserva no válido.")
        if valor is not None and isinstance(self, Reserva) and campo in {"cantidad_menores", "cantidad_cupos"}:
            menores = valor if campo == "cantidad_menores" else self.__valores.get("cantidad_menores")
            cupos = valor if campo == "cantidad_cupos" else self.__valores.get("cantidad_cupos")
            if menores is not None and cupos is not None and menores > cupos:
                raise ValueError("La cantidad de menores no puede superar los cupos.")
        self.__valores[campo] = valor

    def to_dict(self) -> dict[str, Any]:
        return dict(self)

    def __getitem__(self, campo: str) -> Any:
        if campo in self.__valores:
            return self.__valores[campo]
        return self.__complementos[campo]

    def __iter__(self) -> Iterator[str]:
        yield from self.__valores
        yield from self.__complementos

    def __len__(self) -> int:
        return len(self.__valores) + len(self.__complementos)

    @classmethod
    def from_mapping(cls, valores: Mapping[str, Any]) -> "ModeloTabla":
        entidad = cls(**{
            campo: valor for campo, valor in valores.items()
            if campo in cls.campos and campo not in cls.campos_sensibles
        })
        entidad.__complementos = {
            campo: valor for campo, valor in valores.items()
            if campo not in cls.campos and campo not in cls.campos_sensibles
        }
        return entidad


def _instalar_getters_setters(clase: type[ModeloTabla]) -> type[ModeloTabla]:
    """Instala getters/setters explícitos para cada campo de una entidad."""
    for campo in clase.campos:
        if campo in clase.campos_sensibles:
            continue
        nombre = _camel(campo)

        def getter(self: ModeloTabla, nombre_campo: str = campo) -> Any:
            return self.get_valor(nombre_campo)

        def setter(self: ModeloTabla, valor: Any, nombre_campo: str = campo) -> None:
            self.set_valor(nombre_campo, valor)

        setattr(clase, f"get{nombre}", getter)
        setattr(clase, f"set{nombre}", setter)
        if campo.startswith("activo") or campo == "activa":
            setattr(clase, f"is{nombre}", getter)
    return clase


@_instalar_getters_setters
class Rol(ModeloTabla):
    campos = ("id_rol", "codigo", "nombre_rol", "descripcion", "activo")


@_instalar_getters_setters
class Cliente(ModeloTabla):
    campos = (
        "id_cliente", "codigo", "documento", "usuario", "password_hash",
        "nombre", "apellido", "correo", "telefono", "activo",
        "fecha_inscripcion", "fecha_baja", "intentos_fallidos", "bloqueado_hasta",
        "pregunta_seguridad", "respuesta_seguridad_hash",
    )


@_instalar_getters_setters
class Empleado(ModeloTabla):
    campos = (
        "id_empleado", "codigo", "documento", "nombre", "apellido", "usuario",
        "password_hash", "id_rol", "rol", "activo", "intentos_fallidos",
        "bloqueado_hasta",
    )


@_instalar_getters_setters
class Tarifa(ModeloTabla):
    campos = ("id_tarifa", "codigo", "temporada", "precio_por_dia", "activa")


@_instalar_getters_setters
class ServicioTuristico(ModeloTabla):
    campos = (
        "id_servicio", "codigo", "nombre", "descripcion", "horario",
        "fecha_inicio_disponibilidad", "fecha_fin_disponibilidad",
        "capacidad_maxima", "cupos_disponibles", "activo", "id_tarifa",
        "descuento_porcentaje",
    )


@_instalar_getters_setters
class Destino(ModeloTabla):
    campos = ("id_destino", "codigo", "nombre", "descripcion", "activo")


@_instalar_getters_setters
class ServicioDestino(ModeloTabla):
    campos = (
        "id_servicio", "id_destino", "fecha_inicio", "fecha_fin",
        "cupos_maximos", "costo_diario_por_persona", "activo",
    )


@_instalar_getters_setters
class PaqueteTuristico(ModeloTabla):
    campos = (
        "id_paquete", "codigo", "nombre", "descripcion",
        "descuento_porcentaje", "activo",
    )


@_instalar_getters_setters
class PaqueteTuristicoServicio(ModeloTabla):
    campos = ("id_paquete", "id_servicio", "descuento_porcentaje", "activo")


@_instalar_getters_setters
class Reserva(ModeloTabla):
    campos = (
        "id_reserva", "codigo_trazabilidad", "id_cliente", "id_servicio",
        "id_tarifa", "id_paquete", "id_empleado", "fecha_inicio", "fecha_fin",
        "cantidad_cupos", "tarifa_congelada", "total_calculado", "estado",
        "fecha_creacion", "cantidad_menores", "detalles_pasajeros",
    )


@_instalar_getters_setters
class PagoReserva(ModeloTabla):
    """Pago simulado asociado a una reserva."""

    campos = (
        "id_pago", "id_reserva", "medio_pago", "monto", "folio_simulado",
        "fecha_pago", "tipo_registro", "id_empleado",
    )


@_instalar_getters_setters
class ServicioTuristicoCupoFecha(ModeloTabla):
    campos = ("id_servicio", "fecha", "cupos_maximos")


@_instalar_getters_setters
class ReservaCupoFecha(ModeloTabla):
    campos = ("id_reserva", "fecha", "cantidad_cupos", "activo")


@_instalar_getters_setters
class ReservaCupoPersona(ModeloTabla):
    campos = ("id_reserva", "numero_cupo", "nombre", "apellido", "documento")


@_instalar_getters_setters
class CupoAsignado(ModeloTabla):
    campos = (
        "id_cupo", "id_reserva", "documento_pasajero", "nombre_pasajero",
        "apellido_pasajero", "observacion",
    )


@_instalar_getters_setters
class ReservaPaqueteServicio(ModeloTabla):
    campos = (
        "id_reserva", "id_servicio", "tarifa_diaria_congelada",
        "descuento_porcentaje", "activo",
    )


@_instalar_getters_setters
class AuditoriaReserva(ModeloTabla):
    campos = (
        "id_auditoria", "id_reserva", "id_empleado", "estado_anterior",
        "estado_nuevo", "detalle_cambio", "fecha_evento",
    )


@_instalar_getters_setters
class SesionAutenticacion(ModeloTabla):
    campos = (
        "id_sesion", "tipo_usuario", "id_empleado", "id_cliente", "token_hash",
        "expira_en", "revocada", "creado_en",
    )

