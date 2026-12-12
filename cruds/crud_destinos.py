from uuid import uuid4

from mysql.connector import Error, MySQLConnection

from cruds._db import (
    Row,
    fetch_all,
    fetch_one,
    require_updated_row,
    required_insert_id,
)


def crear_destino(
    connection: MySQLConnection,
    nombre: str,
    descripcion: str,
    activo: bool = True,
) -> int:
    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO destinos (codigo, nombre, descripcion, activo)
            VALUES (%s, %s, %s, %s)
            """,
            (str(uuid4()), nombre, descripcion or "", activo),
        )
        destino_id = required_insert_id(cursor.lastrowid, "destinos")
        connection.commit()
        return destino_id
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()


def obtener_destino(connection: MySQLConnection, id_destino: int) -> Row | None:
    return fetch_one(
        connection,
        "SELECT * FROM destinos WHERE id_destino = %s",
        (id_destino,),
    )


def listar_destinos(connection: MySQLConnection) -> list[Row]:
    return fetch_all(
        connection,
        "SELECT * FROM destinos ORDER BY nombre, id_destino",
    )


def actualizar_destino(
    connection: MySQLConnection,
    id_destino: int,
    nombre: str,
    descripcion: str,
    activo: bool,
) -> Row:
    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            UPDATE destinos
            SET nombre = %s, descripcion = %s, activo = %s
            WHERE id_destino = %s
            """,
            (nombre, descripcion or "", activo, id_destino),
        )
        if cursor.rowcount != 1:
            cursor.execute("SELECT id_destino FROM destinos WHERE id_destino = %s", (id_destino,))
            if cursor.fetchone() is None:
                raise LookupError(f"No existe el registro {id_destino} en destinos.")
        if not activo:
            cursor.execute(
                "UPDATE servicios_destinos SET activo = FALSE WHERE id_destino = %s",
                (id_destino,),
            )
        connection.commit()
    except (Error, LookupError):
        connection.rollback()
        raise
    finally:
        cursor.close()
    return require_updated_row(obtener_destino(connection, id_destino), "destinos", id_destino)


def eliminar_destino(connection: MySQLConnection, id_destino: int) -> None:
    cursor = connection.cursor()
    try:
        cursor.execute(
            "UPDATE destinos SET activo = FALSE WHERE id_destino = %s",
            (id_destino,),
        )
        rowcount = cursor.rowcount
        cursor.execute(
            "UPDATE servicios_destinos SET activo = FALSE WHERE id_destino = %s",
            (id_destino,),
        )
        connection.commit()
    except Error:
        connection.rollback()
        raise
    finally:
        cursor.close()
    if rowcount == 0 and obtener_destino(connection, id_destino) is None:
        raise LookupError(f"No existe el registro {id_destino} en destinos.")
