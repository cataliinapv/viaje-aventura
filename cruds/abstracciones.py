#Abstraccion y polimorfismo para las operaciones de módulos.

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any

from mysql.connector import MySQLConnection

from cruds._db import Row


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
    ) -> None:
        self._listar = listar
        self._crear = crear
        self._actualizar = actualizar
        self._eliminar = eliminar

    def listar(self, connection: MySQLConnection) -> list[Row]:
        return self._listar(connection)

    def crear(self, connection: MySQLConnection, **values: Any) -> int:
        return self._crear(connection, **values)

    def actualizar(self, connection: MySQLConnection, record_id: int, **values: Any) -> Row:
        return self._actualizar(connection, record_id, **values)

    def eliminar(self, connection: MySQLConnection, record_id: int) -> None:
        self._eliminar(connection, record_id)


class ModuloCRUDReservas(ModuloCRUDFunciones):
    """Implementación polimórfica especializada para reservas."""

    def listar(self, connection: MySQLConnection) -> list[Row]:
        # Mantiene un punto de extensión para reglas específicas de reservas.
        return super().listar(connection)

