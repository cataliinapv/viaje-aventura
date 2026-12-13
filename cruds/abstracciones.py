#Abstraccion y polimorfismo para las operaciones de módulos.

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any

from mysql.connector import MySQLConnection

from cruds._db import Row
from cruds.descuentos import validar_porcentaje
from modelos import ModeloTabla


Listar = Callable[[MySQLConnection], list[Row]]
Crear = Callable[..., int]
Actualizar = Callable[..., Row]
Eliminar = Callable[[MySQLConnection, int], None]


class ModuloCRUD(ABC):
    """Interfaz común para cualquier módulo administrable."""

    @abstractmethod
    def listar(self, connection: MySQLConnection) -> list[Row]:
        raise NotImplementedError

    @abstractmethod
    def crear(self, connection: MySQLConnection, **values: Any) -> int:
        raise NotImplementedError

    @abstractmethod
    def actualizar(self, connection: MySQLConnection, record_id: int, **values: Any) -> Row:
        raise NotImplementedError

    @abstractmethod
    def eliminar(self, connection: MySQLConnection, record_id: int) -> None:
        raise NotImplementedError


class ModuloCRUDFunciones(ModuloCRUD):
    """Implementación que adapta las funciones CRUD existentes."""

    def __init__(
        self,
        listar: Listar,
        crear: Crear,
        actualizar: Actualizar,
        eliminar: Eliminar,
        modelo: type[ModeloTabla] | None = None,
    ) -> None:
        self._listar = listar
        self._crear = crear
        self._actualizar = actualizar
        self._eliminar = eliminar
        self._modelo = modelo

    def listar(self, connection: MySQLConnection) -> list[Row]:
        filas = self._listar(connection)
        return [self._modelo.from_mapping(fila) for fila in filas] if self._modelo else filas

    def crear(self, connection: MySQLConnection, **values: Any) -> int:
        datos = self._modelo.from_mapping(values).to_dict() if self._modelo else values
        return self._crear(connection, **datos)

    def actualizar(self, connection: MySQLConnection, record_id: int, **values: Any) -> Row:
        datos = self._modelo.from_mapping(values).to_dict() if self._modelo else values
        resultado = self._actualizar(connection, record_id, **datos)
        return self._modelo.from_mapping(resultado) if self._modelo else resultado

    def eliminar(self, connection: MySQLConnection, record_id: int) -> None:
        self._eliminar(connection, record_id)


class ModuloCRUDReservas(ModuloCRUDFunciones):
    """Valida la selección de servicio o paquete."""

    @staticmethod
    def _validar_seleccion(values: dict[str, Any]) -> None:
        if (values.get("id_servicio") is None) == (values.get("id_paquete") is None):
            raise ValueError("Selecciona un servicio individual o un paquete turístico.")
        if values.get("id_paquete") is not None and values.get("id_tarifa") is not None:
            raise ValueError("La tarifa del paquete se calcula desde sus servicios.")

    def crear(self, connection: MySQLConnection, **values: Any) -> int:
        self._validar_seleccion(values)
        return super().crear(connection, **values)

    def actualizar(self, connection: MySQLConnection, record_id: int, **values: Any) -> Row:
        self._validar_seleccion(values)
        return super().actualizar(connection, record_id, **values)


class ModuloCRUDPaquetes(ModuloCRUDFunciones):
    """Valida descuentos totales y por servicio."""

    @staticmethod
    def _validar_descuentos(values: dict[str, Any]) -> None:
        if values.get("descuento_porcentaje") is not None:
            validar_porcentaje(values["descuento_porcentaje"])
        if values.get("servicios") is not None:
            for descuento in values["servicios"].values():
                validar_porcentaje(descuento)

    def crear(self, connection: MySQLConnection, **values: Any) -> int:
        self._validar_descuentos(values)
        return super().crear(connection, **values)

    def actualizar(self, connection: MySQLConnection, record_id: int, **values: Any) -> Row:
        self._validar_descuentos(values)
        return super().actualizar(connection, record_id, **values)

