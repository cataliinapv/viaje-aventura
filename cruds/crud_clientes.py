from uuid import uuid4
from importlib import import_module

from mysql.connector import Error, MySQLConnection

from cruds._db import (
    Row,
    execute_write,
    fetch_all,
    fetch_one,
    require_deleted_row,
    require_updated_row,
    required_insert_id,
    rut_para_guardar,
)
from cruds._passwords import hash_password
from rut import mostrar_rut_guardado

_auth = import_module("archivos de seguridad.auth_bash")
normalize_security_answer = _auth.normalize_security_answer
hash_security_answer = _auth.hash_security_answer


def asegurar_esquema_acceso(connection: MySQLConnection) -> None:
    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = DATABASE()
              AND table_name = 'clientes'
              AND column_name IN (
                  'usuario', 'password_hash', 'pregunta_seguridad',
                  'respuesta_seguridad_hash'
              )
            """
        )
        columns = {str(row[0]) for row in cursor.fetchall()}
        if "usuario" not in columns:
            cursor.execute(
                "ALTER TABLE clientes ADD COLUMN usuario VARCHAR(80) NULL AFTER documento"
            )
        if "password_hash" not in columns:
            cursor.execute(
                "ALTER TABLE clientes ADD COLUMN password_hash VARCHAR(255) NULL AFTER usuario"
            )
        if "pregunta_seguridad" not in columns:
            cursor.execute(
                "ALTER TABLE clientes ADD COLUMN pregunta_seguridad VARCHAR(255) NULL"
            )
        if "respuesta_seguridad_hash" not in columns:
            cursor.execute(
                "ALTER TABLE clientes ADD COLUMN respuesta_seguridad_hash VARCHAR(255) NULL"
            )
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.statistics
            WHERE table_schema = DATABASE()
              AND table_name = 'clientes'
              AND index_name = 'uq_clientes_usuario'
            """
        )
        if int(cursor.fetchone()[0]) == 0:
            cursor.execute(
                "ALTER TABLE clientes ADD CONSTRAINT uq_clientes_usuario UNIQUE (usuario)"
            )
        connection.commit()
    except Error:
        connection.rollback()
        raise
    finally:
        cursor.close()


def crear_cliente(
    connection: MySQLConnection,
    documento: str,
    nombre: str,
    apellido: str,
    correo: str,
    telefono: str | None = None,
    activo: bool = True,
    usuario: str | None = None,
    password: str | None = None,
    pregunta_seguridad: str | None = None,
    respuesta_seguridad: str | None = None,
) -> int:
    documento = rut_para_guardar(connection, "clientes", documento)
    try:
        _, lastrowid = execute_write(
            connection,
            """
            INSERT INTO clientes (
                codigo, documento, nombre, apellido, correo, telefono, activo,
                usuario, password_hash, pregunta_seguridad, respuesta_seguridad_hash
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                str(uuid4()), documento, nombre, apellido, correo, telefono, activo,
                usuario.strip() if usuario else None,
                hash_password(password) if password else None,
                pregunta_seguridad.strip() if pregunta_seguridad else None,
                hash_security_answer(normalize_security_answer(respuesta_seguridad))
                if respuesta_seguridad else None,
            ),
        )
    except Error as exc:
        if getattr(exc, "errno", None) == 1054:
            raise ValueError(
                "La tabla clientes aún no tiene usuario y password_hash. "
                "Ejecuta schemasa/migracion_clientes_login.sql."
            ) from exc
        raise
    return required_insert_id(lastrowid, "clientes")


def obtener_cliente(connection: MySQLConnection, id_cliente: int) -> Row | None:
    return fetch_one(
        connection,
        "SELECT * FROM clientes WHERE id_cliente = %s",
        (id_cliente,),
    )


def listar_clientes(connection: MySQLConnection) -> list[Row]:
    filas = fetch_all(connection, "SELECT * FROM clientes ORDER BY id_cliente")
    for fila in filas:
        fila["documento"] = mostrar_rut_guardado(fila["documento"])
    return filas


def actualizar_cliente(
    connection: MySQLConnection,
    id_cliente: int,
    documento: str,
    nombre: str,
    apellido: str,
    correo: str,
    telefono: str | None,
    activo: bool = True,
    usuario: str | None = None,
    password: str | None = None,
) -> Row:
    documento = rut_para_guardar(connection, "clientes", documento, id_cliente)
    execute_write(
        connection,
        """
        UPDATE clientes
        SET documento = %s, nombre = %s, apellido = %s, correo = %s, telefono = %s,
            activo = %s, usuario = COALESCE(%s, usuario),
            password_hash = COALESCE(%s, password_hash),
            fecha_baja = CASE
                WHEN %s = FALSE THEN COALESCE(fecha_baja, CURRENT_TIMESTAMP)
                ELSE NULL
            END
        WHERE id_cliente = %s
        """,
        (
            documento,
            nombre,
            apellido,
            correo,
            telefono,
            activo,
            usuario.strip() if usuario else None,
            hash_password(password) if password else None,
            activo,
            id_cliente,
        ),
    )
    return require_updated_row(
        obtener_cliente(connection, id_cliente), "clientes", id_cliente
    )


def eliminar_cliente(connection: MySQLConnection, id_cliente: int) -> None:
    rowcount, _ = execute_write(
        connection,
        """UPDATE clientes
           SET activo = FALSE,
               fecha_baja = COALESCE(fecha_baja, CURRENT_TIMESTAMP)
           WHERE id_cliente = %s""",
        (id_cliente,),
    )
    if rowcount == 0 and obtener_cliente(connection, id_cliente) is None:
        raise LookupError(f"No existe el registro {id_cliente} en clientes.")
