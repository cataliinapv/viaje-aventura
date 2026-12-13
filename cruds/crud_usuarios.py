from uuid import uuid4

from mysql.connector import MySQLConnection

from cruds._db import (
    Row,
    execute_write,
    fetch_all,
    fetch_one,
    require_deleted_row,
    require_updated_row,
    required_insert_id,
)
from cruds._passwords import hash_password


def crear_usuario(
    connection: MySQLConnection,
    documento: str,
    nombre: str,
    apellido: str,
    usuario: str,
    id_rol: int,
    password: str,
    activo: bool = True,
) -> int:
    _, lastrowid = execute_write(
        connection,
        """
        INSERT INTO empleados (
            codigo, documento, nombre, apellido, usuario, password_hash, id_rol, activo
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            str(uuid4()),
            documento,
            nombre,
            apellido,
            usuario,
            hash_password(password),
            id_rol,
            activo,
        ),
    )
    return required_insert_id(lastrowid, "empleados")


def obtener_usuario(connection: MySQLConnection, id_empleado: int) -> Row | None:
    return fetch_one(
        connection,
        """
        SELECT e.id_empleado, e.codigo, e.documento, e.nombre, e.apellido, e.usuario,
               e.id_rol, e.activo, e.intentos_fallidos, e.bloqueado_hasta,
               r.nombre_rol
        FROM empleados AS e
        JOIN roles AS r ON r.id_rol = e.id_rol
        WHERE e.id_empleado = %s
        """,
        (id_empleado,),
    )


def listar_usuarios(connection: MySQLConnection) -> list[Row]:
    return fetch_all(
        connection,
        """
        SELECT e.id_empleado, e.codigo, e.documento, e.nombre, e.apellido, e.usuario,
               e.id_rol, e.activo, e.intentos_fallidos, e.bloqueado_hasta,
               r.nombre_rol
        FROM empleados AS e
        JOIN roles AS r ON r.id_rol = e.id_rol
        ORDER BY e.id_empleado
        """,
    )


def actualizar_usuario(
    connection: MySQLConnection,
    id_empleado: int,
    documento: str,
    nombre: str,
    apellido: str,
    usuario: str,
    id_rol: int,
    activo: bool,
    password: str | None = None,
) -> Row:
    if password is None:
        execute_write(
            connection,
            """
            UPDATE empleados
            SET documento = %s, nombre = %s, apellido = %s, usuario = %s,
                id_rol = %s, activo = %s
            WHERE id_empleado = %s
            """,
            (documento, nombre, apellido, usuario, id_rol, activo, id_empleado),
        )
    else:
        execute_write(
            connection,
            """
            UPDATE empleados
            SET documento = %s, nombre = %s, apellido = %s, usuario = %s,
                id_rol = %s, activo = %s, password_hash = %s
            WHERE id_empleado = %s
            """,
            (
                documento,
                nombre,
                apellido,
                usuario,
                id_rol,
                activo,
                hash_password(password),
                id_empleado,
            ),
        )
    return require_updated_row(
        obtener_usuario(connection, id_empleado), "empleados", id_empleado
    )


def eliminar_usuario(connection: MySQLConnection, id_empleado: int) -> None:
    rowcount, _ = execute_write(
        connection,
        "UPDATE empleados SET activo = FALSE WHERE id_empleado = %s",
        (id_empleado,),
    )
    if rowcount == 0 and obtener_usuario(connection, id_empleado) is None:
        raise LookupError(f"No existe el registro {id_empleado} en empleados.")
