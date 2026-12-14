from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from importlib import import_module
from tkinter import messagebox, ttk
import tkinter as tk

from mysql.connector import Error, MySQLConnection

from conexion import ReservaRepositorio
from cruds import crud_clientes
from cruds import crud_reservas
from cruds import crud_pagos
from cruds._db import Row, cuentas_por_rut, fetch_one
from rut import FORMATO_RUT, validar_rut
from cruds._passwords import hash_password, verify_password
_auth = import_module("archivos de seguridad.auth_bash")
LOCKOUT_MINUTES = _auth.LOCKOUT_MINUTES
MAX_FAILED_ATTEMPTS = _auth.MAX_FAILED_ATTEMPTS
SESSION_HOURS = _auth.SESSION_HOURS
create_session_token = _auth.create_session_token
dummy_password_hash = _auth.dummy_password_hash
hash_session_token = _auth.hash_session_token
normalize_security_answer = _auth.normalize_security_answer


BACKGROUND = "#F3F7F2"
PANEL = "#FFFFFF"
PINE = "#17443F"
SEA = "#21877D"
TEXT = "#203B38"
MUTED = "#71827D"

AuthenticatedCallback = Callable[[Row], None]
CloseCallback = Callable[[], None]


def _leer_acceso(connection: MySQLConnection, query: str, params: tuple = ()) -> Row | None:
    """Cierra solo la transacción de lectura que esta función haya iniciado."""
    ya_habia_transaccion = connection.in_transaction
    try:
        return fetch_one(connection, query, params)
    finally:
        if not ya_habia_transaccion and connection.in_transaction:
            connection.rollback()


def _ahora_utc_sin_zona() -> datetime:
    """Hora UTC sin tzinfo, compatible con columnas MySQL DATETIME."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _esta_bloqueado(bloqueado_hasta: object, ahora: datetime) -> bool:
    if not isinstance(bloqueado_hasta, datetime):
        return False
    if bloqueado_hasta.tzinfo is not None:
        bloqueado_hasta = bloqueado_hasta.replace(tzinfo=None)
    return ahora < bloqueado_hasta


def _registrar_fallo(cursor: object, tabla: str, clave: str, valor: int, ahora: datetime) -> None:
    # El registro está bloqueado con SELECT ... FOR UPDATE en la transacción
    # de autenticación, evitando perder incrementos concurrentes.
    cursor.execute(
        f"UPDATE {tabla} SET intentos_fallidos = intentos_fallidos + 1 WHERE {clave} = %s",
        (valor,),
    )
    cursor.execute(
        f"SELECT intentos_fallidos FROM {tabla} WHERE {clave} = %s",
        (valor,),
    )
    row = cursor.fetchone()
    intentos = int(row[0] if not isinstance(row, dict) else row["intentos_fallidos"])
    bloqueado_hasta = (
        ahora + timedelta(minutes=LOCKOUT_MINUTES)
        if intentos >= MAX_FAILED_ATTEMPTS
        else None
    )
    cursor.execute(
        f"UPDATE {tabla} SET bloqueado_hasta = %s WHERE {clave} = %s",
        (bloqueado_hasta, valor),
    )


def _crear_sesion(cursor: object, tipo: str, id_empleado: int | None, id_cliente: int | None) -> tuple[str, datetime, int]:
    token = create_session_token()
    expira = _ahora_utc_sin_zona() + timedelta(hours=SESSION_HOURS)
    cursor.execute(
        """
        INSERT INTO sesiones_autenticacion
            (tipo_usuario, id_empleado, id_cliente, token_hash, expira_en, revocada)
        VALUES (%s, %s, %s, %s, %s, FALSE)
        """,
        (tipo, id_empleado, id_cliente, hash_session_token(token), expira),
    )
    return token, expira, int(cursor.lastrowid)


def revocar_sesion(connection: MySQLConnection, token: str | None) -> None:
    if not token:
        return
    cursor = connection.cursor()
    try:
        cursor.execute(
            "UPDATE sesiones_autenticacion SET revocada = TRUE WHERE token_hash = %s",
            (hash_session_token(token),),
        )
        connection.commit()
    finally:
        cursor.close()


def validar_sesion(connection: MySQLConnection, token: str | None) -> bool:
    """Valida existencia, expiración, revocación y estado de la cuenta."""
    if not token:
        return False
    ya_habia_transaccion = connection.in_transaction
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT s.id_sesion, s.tipo_usuario, s.expira_en, s.revocada,
                   e.activo AS empleado_activo, r.activo AS rol_activo,
                   c.activo AS cliente_activo, c.fecha_baja
            FROM sesiones_autenticacion AS s
            LEFT JOIN empleados AS e ON e.id_empleado = s.id_empleado
            LEFT JOIN roles AS r ON r.id_rol = e.id_rol
            LEFT JOIN clientes AS c ON c.id_cliente = s.id_cliente
            WHERE s.token_hash = %s
            """,
            (hash_session_token(token),),
        )
        session = cursor.fetchone()
        if not session or bool(session["revocada"]):
            return False
        expira = session["expira_en"]
        if expira.tzinfo is not None:
            expira = expira.replace(tzinfo=None)
        if _ahora_utc_sin_zona() >= expira:
            cursor.execute(
                "UPDATE sesiones_autenticacion SET revocada = TRUE WHERE id_sesion = %s",
                (session["id_sesion"],),
            )
            connection.commit()
            return False
        if session["tipo_usuario"] == "EMPLEADO":
            return bool(session["empleado_activo"] and session["rol_activo"])
        return bool(session["cliente_activo"] and session["fecha_baja"] is None)
    finally:
        cursor.close()
        if not ya_habia_transaccion and connection.in_transaction:
            connection.rollback()


def _documento_empleado_guardado(connection: MySQLConnection, documento: str) -> str:
    rut = validar_rut(documento)
    filas = cuentas_por_rut(connection, "empleados", rut)
    if len(filas) > 1:
        raise ValueError("Hay varias cuentas de empleado con ese RUT. Contacta al administrador.")
    return filas[0]["documento"] if filas else rut


def obtener_bloqueo(
    connection: MySQLConnection, modo: str, identificador: str
) -> datetime | None:
    tabla, columna = ("clientes", "usuario") if modo == "cliente" else ("empleados", "documento")
    if modo != "cliente":
        identificador = _documento_empleado_guardado(connection, identificador)
    ya_habia_transaccion = connection.in_transaction
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            f"SELECT bloqueado_hasta FROM {tabla} WHERE {columna} = %s",
            (identificador.strip(),),
        )
        row = cursor.fetchone()
        return row["bloqueado_hasta"] if row else None
    finally:
        cursor.close()
        if not ya_habia_transaccion and connection.in_transaction:
            connection.rollback()


def restablecer_password_admin(
    connection: MySQLConnection,
    documento_admin: str,
    password_admin: str,
    tipo_objetivo: str,
    identificador_objetivo: str,
    nueva_password: str,
) -> None:
    """Restablece una contraseña solo tras validar una cuenta ADMIN activa."""
    if len(nueva_password) < 8:
        raise ValueError("La nueva contraseña debe tener al menos 8 caracteres.")
    cursor = connection.cursor(dictionary=True)
    try:
        connection.start_transaction()
        documento_admin = _documento_empleado_guardado(connection, documento_admin)
        cursor.execute(
            """
            SELECT e.id_empleado, e.password_hash, e.bloqueado_hasta
            FROM empleados AS e
            JOIN roles AS r ON r.id_rol = e.id_rol
            WHERE e.documento = %s AND e.activo = TRUE
              AND r.nombre_rol = 'ADMIN' AND r.activo = TRUE
            FOR UPDATE
            """,
            (documento_admin.strip(),),
        )
        admin = cursor.fetchone()
        ahora = _ahora_utc_sin_zona()
        if not admin:
            verify_password(password_admin, dummy_password_hash())
            raise ValueError("Las credenciales del administrador no son válidas.")
        if _esta_bloqueado(admin["bloqueado_hasta"], ahora):
            verify_password(password_admin, dummy_password_hash())
            raise ValueError("Las credenciales del administrador no son válidas.")
        if not verify_password(password_admin, str(admin["password_hash"] or "")):
            _registrar_fallo(cursor, "empleados", "id_empleado", int(admin["id_empleado"]), ahora)
            connection.commit()
            raise ValueError("Las credenciales del administrador no son válidas.")
        cursor.execute(
            "UPDATE empleados SET intentos_fallidos = 0, bloqueado_hasta = NULL WHERE id_empleado = %s",
            (admin["id_empleado"],),
        )

        if tipo_objetivo == "cliente":
            tabla, columna, id_columna = "clientes", "usuario", "id_cliente"
        else:
            tabla, columna, id_columna = "empleados", "documento", "id_empleado"
            identificador_objetivo = _documento_empleado_guardado(connection, identificador_objetivo)
        cursor.execute(
            f"SELECT {id_columna} FROM {tabla} WHERE {columna} = %s FOR UPDATE",
            (identificador_objetivo.strip(),),
        )
        target = cursor.fetchone()
        if not target:
            raise ValueError("No se encontró la cuenta que quieres recuperar.")
        target_id = int(target[id_columna])
        cursor.execute(
            f"UPDATE {tabla} SET password_hash = %s, intentos_fallidos = 0, bloqueado_hasta = NULL WHERE {id_columna} = %s",
            (hash_password(nueva_password), target_id),
        )
        cursor.execute(
            f"UPDATE sesiones_autenticacion SET revocada = TRUE WHERE {id_columna.replace('id_', 'id_')} = %s",
            (target_id,),
        )
        connection.commit()
    except (Error, ValueError):
        connection.rollback()
        raise
    finally:
        cursor.close()


def obtener_pregunta_seguridad(connection: MySQLConnection, usuario: str) -> str | None:
    row = _leer_acceso(connection,
        "SELECT pregunta_seguridad FROM clientes WHERE usuario = %s AND activo = TRUE",
        (usuario.strip(),))
    return str(row["pregunta_seguridad"]) if row and row.get("pregunta_seguridad") else None


def recuperar_password_cliente(
    connection: MySQLConnection,
    usuario: str,
    respuesta: str,
    nueva_password: str,
) -> None:
    if len(nueva_password) < 8:
        raise ValueError("La nueva contraseña debe tener al menos 8 caracteres.")
    cursor = connection.cursor(dictionary=True)
    try:
        connection.start_transaction()
        cursor.execute(
            """
            SELECT id_cliente, respuesta_seguridad_hash, activo, fecha_baja, bloqueado_hasta
            FROM clientes
            WHERE usuario = %s
            FOR UPDATE
            """,
            (usuario.strip(),),
        )
        client = cursor.fetchone()
        ahora = _ahora_utc_sin_zona()
        if not client or not client["activo"] or client["fecha_baja"] is not None or not client["respuesta_seguridad_hash"]:
            verify_password(normalize_security_answer(respuesta), dummy_password_hash())
            raise ValueError("No se pudo validar la respuesta de seguridad.")
        if _esta_bloqueado(client["bloqueado_hasta"], ahora):
            verify_password(normalize_security_answer(respuesta), dummy_password_hash())
            raise ValueError("No se pudo validar la respuesta de seguridad.")
        if not verify_password(normalize_security_answer(respuesta), str(client["respuesta_seguridad_hash"])):
            _registrar_fallo(cursor, "clientes", "id_cliente", int(client["id_cliente"]), ahora)
            connection.commit()
            raise ValueError("La respuesta de seguridad no es correcta.")
        client_id = int(client["id_cliente"])
        cursor.execute(
            """
            UPDATE clientes
            SET password_hash = %s, intentos_fallidos = 0, bloqueado_hasta = NULL
            WHERE id_cliente = %s
            """,
            (hash_password(nueva_password), client_id),
        )
        cursor.execute(
            "UPDATE sesiones_autenticacion SET revocada = TRUE WHERE id_cliente = %s",
            (client_id,),
        )
        connection.commit()
    except (Error, ValueError):
        connection.rollback()
        raise
    finally:
        cursor.close()


def asegurar_esquema_credenciales(connection: MySQLConnection) -> None:
    """Prepara columnas de bloqueo y la tabla de sesiones si faltan."""
    cursor = connection.cursor()
    try:
        cursor.execute("SELECT DATABASE()")
        database = cursor.fetchone()[0]
        for table in ("empleados", "clientes"):
            cursor.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = %s AND table_name = %s
                  AND column_name IN ('intentos_fallidos', 'bloqueado_hasta')
                """,
                (database, table),
            )
            columns = {row[0] for row in cursor.fetchall()}
            if "intentos_fallidos" not in columns:
                cursor.execute(
                    f"ALTER TABLE {table} ADD COLUMN intentos_fallidos INT NOT NULL DEFAULT 0"
                )
            if "bloqueado_hasta" not in columns:
                cursor.execute(
                    f"ALTER TABLE {table} ADD COLUMN bloqueado_hasta DATETIME NULL DEFAULT NULL"
                )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sesiones_autenticacion (
                id_sesion INT NOT NULL AUTO_INCREMENT,
                tipo_usuario ENUM('EMPLEADO', 'CLIENTE') NOT NULL,
                id_empleado INT NULL,
                id_cliente INT NULL,
                token_hash CHAR(64) NOT NULL,
                expira_en DATETIME NOT NULL,
                revocada BOOLEAN NOT NULL DEFAULT FALSE,
                creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (id_sesion),
                UNIQUE KEY uq_sesion_token_hash (token_hash),
                KEY fk_sesion_empleado (id_empleado),
                KEY fk_sesion_cliente (id_cliente),
                KEY idx_sesiones_expiracion (expira_en, revocada),
                CONSTRAINT fk_sesion_empleado FOREIGN KEY (id_empleado)
                    REFERENCES empleados (id_empleado) ON UPDATE CASCADE,
                CONSTRAINT fk_sesion_cliente FOREIGN KEY (id_cliente)
                    REFERENCES clientes (id_cliente) ON UPDATE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """
        )
        connection.commit()
    except Error:
        connection.rollback()
        raise
    finally:
        cursor.close()


def autenticar_cliente(
    connection: MySQLConnection, usuario: str, password: str
) -> Row | None:
    ahora = _ahora_utc_sin_zona()
    cursor = connection.cursor(dictionary=True)
    try:
        connection.start_transaction()
        cursor.execute(
            """
            SELECT c.id_cliente, c.documento, c.nombre, c.apellido, c.usuario,
                   c.password_hash, c.activo, c.fecha_baja,
                   c.intentos_fallidos, c.bloqueado_hasta,
                   (
                       SELECT e.id_empleado
                       FROM empleados AS e
                       WHERE e.activo = TRUE
                       ORDER BY e.id_empleado
                       LIMIT 1
                   ) AS id_empleado
            FROM clientes AS c
            WHERE c.usuario = %s
            FOR UPDATE
            """,
            (usuario.strip(),),
        )
        client = cursor.fetchone()
        if client is None:
            verify_password(password, dummy_password_hash())
            connection.rollback()
            return None
        if _esta_bloqueado(client["bloqueado_hasta"], ahora):
            verify_password(password, dummy_password_hash())
            connection.rollback()
            return None
        if not bool(client["activo"]) or client["fecha_baja"] is not None:
            verify_password(password, dummy_password_hash())
            connection.rollback()
            return None
        if client["id_empleado"] is None or not verify_password(
            password, str(client["password_hash"] or "")
        ):
            _registrar_fallo(cursor, "clientes", "id_cliente", int(client["id_cliente"]), ahora)
            connection.commit()
            return None

        cursor.execute(
            "UPDATE clientes SET intentos_fallidos = 0, bloqueado_hasta = NULL WHERE id_cliente = %s",
            (client["id_cliente"],),
        )
        token, expira, id_sesion = _crear_sesion(
            cursor, "CLIENTE", None, int(client["id_cliente"])
        )
        connection.commit()
        return {
            "id_cliente": int(client["id_cliente"]),
            "documento": client["documento"],
            "nombre": client["nombre"],
            "apellido": client["apellido"],
            "usuario": client["usuario"],
            "id_empleado": int(client["id_empleado"]),
            "nombre_rol": "CLIENTE",
            "token_sesion": token,
            "id_sesion": id_sesion,
            "expira_en": expira,
        }
    except Error:
        connection.rollback()
        raise
    finally:
        cursor.close()


def registrar_cliente(
    connection: MySQLConnection,
    usuario: str,
    documento: str,
    nombre: str,
    apellido: str,
    correo: str,
    telefono: str | None,
    password: str,
    confirmacion: str,
    pregunta_seguridad: str,
    respuesta_seguridad: str,
) -> int:
    if not usuario.strip():
        raise ValueError("Ingresa un nombre de usuario.")
    if password != confirmacion:
        raise ValueError("Las contraseñas no coinciden.")
    if not pregunta_seguridad.strip() or not respuesta_seguridad.strip():
        raise ValueError("Configura una pregunta y respuesta de seguridad.")
    try:
        return crud_clientes.crear_cliente(
            connection,
            documento.strip(),
            nombre.strip(),
            apellido.strip(),
            correo.strip(),
            telefono.strip() if telefono else None,
            True,
            usuario.strip(),
            password,
            pregunta_seguridad.strip(),
            normalize_security_answer(respuesta_seguridad),
        )
    except Error as exc:
        if getattr(exc, "errno", None) == 1054:
            raise ValueError(
                "La base de datos aún no tiene las columnas de acceso del cliente. "
                "Ejecuta schemasa/migracion_clientes_login.sql y vuelve a intentar."
            ) from exc
        raise


def autenticar_empleado(
    connection: MySQLConnection, documento: str, password: str
) -> Row | None:
    ahora = _ahora_utc_sin_zona()
    cursor = connection.cursor(dictionary=True)
    try:
        connection.start_transaction()
        documento = _documento_empleado_guardado(connection, documento)
        cursor.execute(
            """
            SELECT e.id_empleado, e.documento, e.nombre, e.apellido, e.usuario,
                   e.id_rol, e.activo, e.password_hash, e.intentos_fallidos,
                   e.bloqueado_hasta, r.nombre_rol, r.activo AS rol_activo
            FROM empleados AS e
            JOIN roles AS r ON r.id_rol = e.id_rol
            WHERE e.documento = %s
            FOR UPDATE
            """,
            (documento.strip(),),
        )
        employee = cursor.fetchone()
        if employee is None:
            verify_password(password, dummy_password_hash())
            connection.rollback()
            return None
        if _esta_bloqueado(employee["bloqueado_hasta"], ahora):
            verify_password(password, dummy_password_hash())
            connection.rollback()
            return None
        if not bool(employee["activo"]) or not bool(employee["rol_activo"]):
            verify_password(password, dummy_password_hash())
            connection.rollback()
            return None
        if not verify_password(password, str(employee["password_hash"] or "")):
            _registrar_fallo(
                cursor, "empleados", "id_empleado", int(employee["id_empleado"]), ahora
            )
            connection.commit()
            return None

        cursor.execute(
            "UPDATE empleados SET intentos_fallidos = 0, bloqueado_hasta = NULL WHERE id_empleado = %s",
            (employee["id_empleado"],),
        )
        token, expira, id_sesion = _crear_sesion(
            cursor, "EMPLEADO", int(employee["id_empleado"]), None
        )
        connection.commit()
        return {
            key: employee[key]
            for key in (
                "id_empleado",
                "documento",
                "nombre",
                "apellido",
                "usuario",
                "id_rol",
                "nombre_rol",
            )
        } | {"token_sesion": token, "id_sesion": id_sesion, "expira_en": expira}
    except (Error, ValueError):
        connection.rollback()
        raise
    finally:
        cursor.close()


def configurar_primer_admin(
    connection: MySQLConnection, documento: str, password: str
) -> None:
    encoded_password = hash_password(password)
    connection.rollback()
    cursor = connection.cursor()
    try:
        connection.start_transaction()
        documento = _documento_empleado_guardado(connection, documento)
        cursor.execute(
            "SELECT id_rol FROM roles WHERE nombre_rol = %s FOR UPDATE",
            ("ADMIN",),
        )
        admin_role = cursor.fetchone()
        if admin_role is None:
            raise ValueError("No existe el rol ADMIN en la tabla roles.")

        id_admin = int(admin_role[0])
        cursor.execute(
            """
            SELECT id_empleado
            FROM empleados
            WHERE id_rol = %s AND password_hash <> ''
            FOR UPDATE
            """,
            (id_admin,),
        )
        if cursor.fetchone() is not None:
            raise ValueError("La contraseña inicial del administrador ya fue configurada.")

        cursor.execute(
            """
            SELECT id_empleado
            FROM empleados
            WHERE documento = %s AND id_rol = %s AND activo = TRUE
            FOR UPDATE
            """,
            (documento.strip(), id_admin),
        )
        admin_employee = cursor.fetchone()
        if admin_employee is None:
            raise ValueError("El documento no corresponde a un ADMIN activo.")

        cursor.execute(
            """
            UPDATE empleados
            SET password_hash = %s
            WHERE id_empleado = %s AND password_hash = ''
            """,
            (encoded_password, int(admin_employee[0])),
        )
        if cursor.rowcount != 1:
            raise ValueError("No se pudo inicializar la contraseña del ADMIN.")
        connection.commit()
    except (Error, ValueError):
        connection.rollback()
        raise
    finally:
        cursor.close()


def _hay_admin_configurado(connection: MySQLConnection) -> bool:
    row = _leer_acceso(
        connection,
        """
        SELECT EXISTS (
            SELECT 1
            FROM empleados AS e
            JOIN roles AS r ON r.id_rol = e.id_rol
            WHERE r.nombre_rol = 'ADMIN' AND e.password_hash <> ''
        ) AS configurado
        """,
    )
    if row is None:
        raise RuntimeError("MySQL no devolvió el estado de inicialización del ADMIN.")
    return bool(row["configurado"])


class AccessModeWindow:
    def __init__(
        self,
        root: tk.Tk,
        on_selected: Callable[[str], None],
        on_close: CloseCallback,
    ) -> None:
        self.root = root
        root.title("Acceso · Viajes Turismo")
        root.geometry("480x340")
        root.resizable(False, False)
        root.configure(background=BACKGROUND)
        root.protocol("WM_DELETE_WINDOW", on_close)
        self._configure_style(root)
        frame = ttk.Frame(root, style="Login.TFrame", padding=(42, 34))
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Viajes Turismo", style="LoginTitle.TLabel").pack(anchor="w")
        ttk.Label(
            frame,
            text="¿Cómo quieres iniciar sesión?",
            style="LoginSubtitle.TLabel",
        ).pack(anchor="w", pady=(8, 22))
        ttk.Button(
            frame,
            text="Ingresar como cliente",
            style="Login.TButton",
            command=lambda: on_selected("cliente"),
        ).pack(fill="x", pady=5)
        ttk.Button(
            frame,
            text="Ingresar como empleado",
            style="Login.TButton",
            command=lambda: on_selected("empleado"),
        ).pack(fill="x", pady=5)

    @staticmethod
    def _configure_style(root: tk.Tk) -> None:
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Login.TFrame", background=BACKGROUND)
        style.configure("LoginTitle.TLabel", background=BACKGROUND, foreground=PINE, font=("Segoe UI", 23, "bold"))
        style.configure("LoginSubtitle.TLabel", background=BACKGROUND, foreground=MUTED, font=("Segoe UI", 10))
        style.configure("Login.TButton", background=SEA, foreground="white", padding=(16, 10), font=("Segoe UI", 10, "bold"))


class LoginWindow:
    def __init__(
        self,
        root: tk.Tk,
        repository: ReservaRepositorio,
        on_authenticated: AuthenticatedCallback,
        on_close: CloseCallback,
        mode: str,
        on_back: Callable[[], None],
    ) -> None:
        self.root = root
        self.repository = repository
        self.on_authenticated = on_authenticated
        self.mode = mode
        self.on_back = on_back
        self.documento = tk.StringVar()
        self.password = tk.StringVar()

        self.root.title("Iniciar sesión · Viajes Turismo")
        self.root.geometry("480x540" if mode == "cliente" else "480x440")
        self.root.resizable(False, False)
        self.root.configure(background=BACKGROUND)
        self.root.protocol("WM_DELETE_WINDOW", on_close)
        self._configure_style()
        self._build_layout()
        if self.mode == "empleado":
            self._configure_first_admin()

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Login.TFrame", background=BACKGROUND)
        style.configure(
            "LoginCard.TFrame",
            background=PANEL,
            relief="flat",
        )
        style.configure(
            "LoginTitle.TLabel",
            background=BACKGROUND,
            foreground=PINE,
            font=("Segoe UI", 23, "bold"),
        )
        style.configure(
            "LoginSubtitle.TLabel",
            background=BACKGROUND,
            foreground=MUTED,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Login.TButton",
            background=SEA,
            foreground="white",
            padding=(16, 10),
            font=("Segoe UI", 10, "bold"),
        )
        style.map("Login.TButton", background=[("active", SEA_DARK)])
        style.configure(
            "LoginSecondary.TButton",
            background="#E8E8E8",
            foreground=TEXT,
            padding=(16, 10),
            font=("Segoe UI", 10),
        )
        style.map("LoginSecondary.TButton", background=[("active", "#D6D6D6")])

    def _build_layout(self) -> None:
        frame = ttk.Frame(self.root, style="Login.TFrame", padding=(42, 34))
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Viajes Turismo", style="LoginTitle.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            frame,
            text=(
                "Ingresa con tu usuario y contraseña de cliente."
                if self.mode == "cliente"
                else "Ingresa con tu documento y contraseña de empleado."
            ),
            style="LoginSubtitle.TLabel",
        ).pack(anchor="w", pady=(5, 24))

        card = ttk.Frame(frame, style="LoginCard.TFrame", padding=(22, 20))
        card.pack(fill="x")
        ttk.Label(
            card,
            text="Nombre de usuario" if self.mode == "cliente" else f"RUT ({FORMATO_RUT})",
        ).pack(anchor="w")
        document_entry = ttk.Entry(card, textvariable=self.documento, font=("Segoe UI", 11))
        document_entry.pack(fill="x", pady=(5, 16))
        ttk.Label(card, text="Contraseña").pack(anchor="w")
        password_entry = ttk.Entry(
            card,
            textvariable=self.password,
            show="*",
            font=("Segoe UI", 11),
        )
        password_entry.pack(fill="x", pady=(5, 18))
        show_password = tk.BooleanVar(value=False)

        def toggle_password() -> None:
            password_entry.configure(show="" if show_password.get() else "*")

        ttk.Checkbutton(
            card,
            text="Mostrar contraseña",
            variable=show_password,
            command=toggle_password,
        ).pack(anchor="w", pady=(0, 10))
        ttk.Button(
            card,
            text="Iniciar sesión",
            style="Login.TButton",
            command=self._login,
        ).pack(fill="x")
        if self.mode == "cliente":
            ttk.Button(
                card,
                text="Crear cuenta de cliente",
                style="LoginSecondary.TButton",
                command=self._open_client_registration,
            ).pack(fill="x", pady=(10, 0))
            ttk.Button(
                card,
                text="Recuperar contraseña",
                style="LoginSecondary.TButton",
                command=self._open_client_password_recovery,
            ).pack(fill="x", pady=(10, 0))
        ttk.Button(
            card,
            text="Volver",
            style="LoginSecondary.TButton",
            command=self.on_back,
        ).pack(fill="x", pady=(10, 0))
        ttk.Button(
            card,
            text="Restablecer contraseña (ADMIN)",
            style="LoginSecondary.TButton",
            command=self._open_password_recovery,
        ).pack(fill="x", pady=(10, 0))
        document_entry.bind("<Return>", lambda _event: password_entry.focus_set())
        password_entry.bind("<Return>", lambda _event: self._login())
        document_entry.focus_set()
        self.setup_button_frame = ttk.Frame(frame, style="Login.TFrame")
        if self.mode == "empleado":
            self.setup_button_frame.pack(fill="x", pady=(18, 0))

    def _open_password_recovery(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("Restablecer contraseña")
        dialog.geometry("500x560")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        frame = ttk.Frame(dialog, padding=(24, 20))
        frame.pack(fill="both", expand=True)
        ttk.Label(
            frame,
            text="Restablecimiento autorizado por ADMIN",
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor="w", pady=(0, 12))

        values: dict[str, tk.StringVar] = {}
        definitions = (
            ("admin_documento", f"RUT del administrador ({FORMATO_RUT})", False),
            ("admin_password", "Contraseña del administrador", True),
        )
        for key, label, secret in definitions:
            values[key] = tk.StringVar()
            ttk.Label(frame, text=label).pack(anchor="w", pady=(6, 2))
            ttk.Entry(frame, textvariable=values[key], show="*" if secret else "").pack(fill="x")

        ttk.Label(frame, text="Tipo de cuenta a recuperar").pack(anchor="w", pady=(12, 2))
        target_type = tk.StringVar(value="cliente")
        ttk.Combobox(
            frame,
            textvariable=target_type,
            values=("cliente", "empleado"),
            state="readonly",
        ).pack(fill="x")
        values["target"] = tk.StringVar()
        ttk.Label(frame, text="Usuario del cliente o documento del empleado").pack(anchor="w", pady=(10, 2))
        ttk.Entry(frame, textvariable=values["target"]).pack(fill="x")
        values["new_password"] = tk.StringVar()
        ttk.Label(frame, text="Nueva contraseña (mínimo 8 caracteres)").pack(anchor="w", pady=(10, 2))
        ttk.Entry(frame, textvariable=values["new_password"], show="*").pack(fill="x")
        values["confirm"] = tk.StringVar()
        ttk.Label(frame, text="Confirmar nueva contraseña").pack(anchor="w", pady=(10, 2))
        ttk.Entry(frame, textvariable=values["confirm"], show="*").pack(fill="x")

        def save() -> None:
            if values["new_password"].get() != values["confirm"].get():
                messagebox.showerror("Contraseñas distintas", "Las contraseñas no coinciden.", parent=dialog)
                return
            try:
                restablecer_password_admin(
                    self.repository.conexion,
                    values["admin_documento"].get(),
                    values["admin_password"].get(),
                    target_type.get(),
                    values["target"].get(),
                    values["new_password"].get(),
                )
            except (Error, ValueError) as exc:
                messagebox.showerror("No se pudo restablecer", str(exc), parent=dialog)
                return
            messagebox.showinfo("Contraseña restablecida", "La cuenta ya puede iniciar sesión con la nueva contraseña.", parent=dialog)
            dialog.destroy()

        ttk.Button(frame, text="Restablecer", style="Login.TButton", command=save).pack(fill="x", pady=(20, 0))

    def _configure_first_admin(self) -> None:
        try:
            configured = _hay_admin_configurado(self.repository.conexion)
        except (Error, RuntimeError) as exc:
            messagebox.showerror(
                "No se pudo comprobar el administrador",
                str(exc),
                parent=self.root,
            )
            return
        if not configured:
            ttk.Button(
                self.setup_button_frame,
                text="Configurar contraseña del primer ADMIN",
                command=self._open_first_admin_setup,
            ).pack(anchor="center")

    def _login(self) -> None:
        try:
            authenticated = (
                autenticar_cliente(
                    self.repository.conexion,
                    self.documento.get(),
                    self.password.get(),
                )
                if self.mode == "cliente"
                else autenticar_empleado(
                    self.repository.conexion,
                    self.documento.get(),
                    self.password.get(),
                )
            )
        except ValueError as exc:
            messagebox.showerror("Revisa el RUT", str(exc), parent=self.root)
            return
        except Error as exc:
            messagebox.showerror("Error de MySQL", str(exc), parent=self.root)
            return

        if authenticated is None:
            self.password.set("")
            bloqueado_hasta = obtener_bloqueo(
                self.repository.conexion,
                self.mode,
                self.documento.get(),
            )
            if bloqueado_hasta and _esta_bloqueado(bloqueado_hasta, _ahora_utc_sin_zona()):
                messagebox.showerror(
                    "Cuenta bloqueada",
                    "Se superó el límite de intentos. Intenta nuevamente cuando termine el bloqueo.",
                    parent=self.root,
                )
                return
            messagebox.showerror(
                "No se pudo iniciar sesión",
                "Documento o contraseña incorrectos, o cuenta inactiva.",
                parent=self.root,
            )
            return
        self.password.set("")
        self.on_authenticated(authenticated)

    def _open_client_password_recovery(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("Recuperar contraseña de cliente")
        dialog.geometry("500x520")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        frame = ttk.Frame(dialog, padding=(24, 20))
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Recuperar contraseña", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(frame, text="La respuesta correcta permitirá establecer una contraseña nueva.", wraplength=440).pack(anchor="w", pady=(5, 16))
        usuario = tk.StringVar()
        respuesta = tk.StringVar()
        nueva = tk.StringVar()
        confirmacion = tk.StringVar()
        ttk.Label(frame, text="Nombre de usuario").pack(anchor="w", pady=(4, 2))
        ttk.Entry(frame, textvariable=usuario).pack(fill="x")
        pregunta_label = ttk.Label(frame, text="Primero consulta tu pregunta de seguridad.", wraplength=440)
        pregunta_label.pack(anchor="w", pady=(15, 8))
        ttk.Label(frame, text="Respuesta").pack(anchor="w", pady=(4, 2))
        respuesta_entry = ttk.Entry(frame, textvariable=respuesta, state="disabled")
        respuesta_entry.pack(fill="x")
        ttk.Label(frame, text="Nueva contraseña (mínimo 8 caracteres)").pack(anchor="w", pady=(10, 2))
        nueva_entry = ttk.Entry(frame, textvariable=nueva, show="*", state="disabled")
        nueva_entry.pack(fill="x")
        ttk.Label(frame, text="Confirmar nueva contraseña").pack(anchor="w", pady=(10, 2))
        confirm_entry = ttk.Entry(frame, textvariable=confirmacion, show="*", state="disabled")
        confirm_entry.pack(fill="x")
        recover_button = ttk.Button(frame, text="Restablecer contraseña", state="disabled")

        def load_question() -> None:
            try:
                question = obtener_pregunta_seguridad(self.repository.conexion, usuario.get())
            except Error as exc:
                messagebox.showerror("No se pudo consultar", str(exc), parent=dialog)
                return
            if not question:
                messagebox.showerror("Sin pregunta de seguridad", "No existe una cuenta activa con pregunta configurada para ese usuario.", parent=dialog)
                return
            pregunta_label.configure(text=question)
            for entry in (respuesta_entry, nueva_entry, confirm_entry):
                entry.configure(state="normal")
            recover_button.configure(state="normal")
            respuesta_entry.focus_set()

        def recover() -> None:
            if nueva.get() != confirmacion.get():
                messagebox.showerror("Contraseñas distintas", "Las contraseñas no coinciden.", parent=dialog)
                return
            try:
                recuperar_password_cliente(self.repository.conexion, usuario.get(), respuesta.get(), nueva.get())
            except (Error, ValueError) as exc:
                messagebox.showerror("No se pudo recuperar", str(exc), parent=dialog)
                return
            messagebox.showinfo("Contraseña actualizada", "La contraseña fue restablecida. Ahora puedes iniciar sesión con la nueva contraseña.", parent=dialog)
            dialog.destroy()

        ttk.Button(frame, text="Mostrar pregunta", command=load_question).pack(fill="x", pady=(18, 6))
        recover_button.configure(command=recover)
        recover_button.pack(fill="x")

    def _open_client_registration(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("Registro de cliente")
        dialog.geometry("500x820")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        frame = ttk.Frame(dialog, padding=(24, 20))
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Crear cuenta de cliente", font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(0, 14))

        fields: dict[str, tk.StringVar] = {}
        password_entries: dict[str, ttk.Entry] = {}
        definitions = (
            ("usuario", "Nombre de usuario", False),
            ("documento", f"RUT ({FORMATO_RUT})", False),
            ("nombre", "Nombre", False),
            ("apellido", "Apellido", False),
            ("correo", "Correo", False),
            ("telefono", "Teléfono", True),
            ("password", "Contraseña (mínimo 8 caracteres)", False),
            ("confirmacion", "Confirmar contraseña", False),
        )
        for key, label, optional in definitions:
            fields[key] = tk.StringVar()
            ttk.Label(frame, text=f"{label}{' (opcional)' if optional else ''}").pack(anchor="w", pady=(5, 2))
            entry = ttk.Entry(
                frame,
                textvariable=fields[key],
                show="*" if key in {"password", "confirmacion"} else "",
            )
            entry.pack(fill="x", pady=(0, 4))
            if key in {"password", "confirmacion"}:
                password_entries[key] = entry

        show_registration_password = tk.BooleanVar(value=False)

        def toggle_registration_password() -> None:
            value = "" if show_registration_password.get() else "*"
            for entry in password_entries.values():
                entry.configure(show=value)

        ttk.Checkbutton(
            frame,
            text="Mostrar contraseñas",
            variable=show_registration_password,
            command=toggle_registration_password,
        ).pack(anchor="w", pady=(2, 4))

        security_questions = (
            "¿Cuál era el nombre de tu primera mascota?",
            "¿Cuál es tu ciudad de nacimiento?",
            "¿Cuál era tu apodo de infancia?",
            "¿Cuál es tu comida favorita?",
        )
        fields["pregunta_seguridad"] = tk.StringVar(value=security_questions[0])
        fields["respuesta_seguridad"] = tk.StringVar()
        ttk.Label(frame, text="Pregunta de seguridad").pack(anchor="w", pady=(8, 2))
        ttk.Combobox(
            frame,
            textvariable=fields["pregunta_seguridad"],
            values=security_questions,
            state="readonly",
        ).pack(fill="x", pady=(0, 4))
        ttk.Label(frame, text="Respuesta de seguridad").pack(anchor="w", pady=(5, 2))
        ttk.Entry(frame, textvariable=fields["respuesta_seguridad"]).pack(fill="x", pady=(0, 4))

        def save() -> None:
            try:
                registrar_cliente(
                    self.repository.conexion,
                    fields["usuario"].get(),
                    fields["documento"].get(),
                    fields["nombre"].get(),
                    fields["apellido"].get(),
                    fields["correo"].get(),
                    fields["telefono"].get(),
                    fields["password"].get(),
                    fields["confirmacion"].get(),
                    fields["pregunta_seguridad"].get(),
                    fields["respuesta_seguridad"].get(),
                )
            except (Error, ValueError) as exc:
                messagebox.showerror("No se pudo registrar", str(exc), parent=dialog)
                return
            self.documento.set(fields["usuario"].get().strip())
            self.password.set(fields["password"].get())
            dialog.destroy()
            self._login()

        ttk.Button(frame, text="Registrarme e iniciar sesión", style="Login.TButton", command=save).pack(fill="x", pady=(16, 0))

    def _open_first_admin_setup(self) -> None:
        try:
            if _hay_admin_configurado(self.repository.conexion):
                messagebox.showinfo(
                    "Administrador configurado",
                    "La contraseña del primer ADMIN ya está configurada.",
                    parent=self.root,
                )
                self.setup_button_frame.destroy()
                return
        except (Error, RuntimeError) as exc:
            messagebox.showerror(
                "No se pudo comprobar el administrador",
                str(exc),
                parent=self.root,
            )
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("Configurar primer ADMIN")
        dialog.geometry("440x350")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        frame = ttk.Frame(dialog, padding=(24, 20))
        frame.pack(fill="both", expand=True)
        document = tk.StringVar(value=self.documento.get().strip())
        password = tk.StringVar()
        confirmation = tk.StringVar()

        ttk.Label(
            frame,
            text="Inicialización única del administrador",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor="w", pady=(0, 16))
        ttk.Label(frame, text=f"RUT del administrador ({FORMATO_RUT})").pack(anchor="w")
        ttk.Entry(frame, textvariable=document).pack(fill="x", pady=(4, 12))
        ttk.Label(frame, text="Nueva contraseña (mínimo 8 caracteres)").pack(anchor="w")
        ttk.Entry(frame, textvariable=password, show="*").pack(
            fill="x", pady=(4, 12)
        )
        ttk.Label(frame, text="Repite la contraseña").pack(anchor="w")
        ttk.Entry(frame, textvariable=confirmation, show="*").pack(
            fill="x", pady=(4, 18)
        )

        def save() -> None:
            document_value = document.get().strip()
            password_value = password.get()
            if not document_value:
                messagebox.showerror(
                    "Dato obligatorio",
                    "Ingresa el documento del empleado ADMIN.",
                    parent=dialog,
                )
                return
            if password_value != confirmation.get():
                messagebox.showerror(
                    "Contraseñas distintas",
                    "Las contraseñas no coinciden.",
                    parent=dialog,
                )
                return
            try:
                configurar_primer_admin(
                    self.repository.conexion,
                    document_value,
                    password_value,
                )
            except (Error, ValueError) as exc:
                messagebox.showerror(
                    "No se pudo configurar el ADMIN",
                    str(exc),
                    parent=dialog,
                )
                return

            self.password.set(password_value)
            password.set("")
            confirmation.set("")
            dialog.destroy()
            self.documento.set(document_value)
            self._login()

        ttk.Button(frame, text="Guardar e iniciar sesión", command=save).pack(
            anchor="e"
        )


def main() -> None:
    root = tk.Tk()
    root.withdraw()
    try:
        repository = ReservaRepositorio()
    except (Error, ValueError) as exc:
        messagebox.showerror("No se pudo conectar a MySQL", str(exc), parent=root)
        root.destroy()
        return
    try:
        asegurar_esquema_credenciales(repository.conexion)
    except Error as exc:
        messagebox.showerror(
            "No se pudo preparar la seguridad de acceso",
            "No se pudieron crear las columnas de bloqueo o la tabla de sesiones. "
            f"Ejecuta schemasa/migracion_credenciales.sql. {exc}",
            parent=root,
        )
        repository.cerrar()
        root.destroy()
        return
    try:
        crud_clientes.asegurar_esquema_acceso(repository.conexion)
    except Error as exc:
        messagebox.showerror(
            "No se pudo preparar el acceso de clientes",
            "No se pudieron crear las columnas usuario/password_hash en clientes. "
            f"{exc}",
            parent=root,
        )
        repository.cerrar()
        root.destroy()
        return
    try:
        crud_reservas.asegurar_esquema_datos_pasajeros(repository.conexion)
    except Error as exc:
        messagebox.showerror(
            "No se pudo preparar los datos de pasajeros",
            f"No se pudieron crear las columnas de menores y pasajeros. {exc}",
            parent=root,
        )
        repository.cerrar()
        root.destroy()
        return

    try:
        crud_pagos.asegurar_esquema_pagos(repository.conexion)
    except Error as exc:
        messagebox.showerror(
            "No se pudo preparar el pago simulado",
            "Ejecuta schemasa/migracion_pagos_simulados.sql con un usuario autorizado. "
            f"{exc}", parent=root,
        )
        repository.cerrar()
        root.destroy()
        return

    def close() -> None:
        try:
            repository.cerrar()
        except Error as exc:
            messagebox.showerror("Error al cerrar MySQL", str(exc), parent=root)
        finally:
            root.destroy()

    def clear_window() -> None:
        for child in root.winfo_children():
            child.destroy()

    def open_login(mode: str) -> None:
        clear_window()
        LoginWindow(root, repository, show_app, close, mode, show_login)

    def show_login() -> None:
        clear_window()
        AccessModeWindow(root, open_login, close)

    def show_app(employee: Row) -> None:
        clear_window()
        from interfaz_turismo import TurismoApp

        try:
            session_active = True

            def logout() -> None:
                nonlocal session_active
                session_active = False
                try:
                    revocar_sesion(repository.conexion, employee.get("token_sesion"))
                finally:
                    show_login()

            TurismoApp(root, repository, employee, logout)

            def monitor_session() -> None:
                nonlocal session_active
                if not session_active:
                    return
                try:
                    vigente = validar_sesion(repository.conexion, employee.get("token_sesion"))
                except Error:
                    vigente = False
                if not vigente:
                    session_active = False
                    messagebox.showwarning(
                        "Sesión expirada",
                        "La sesión expiró, fue revocada o la cuenta fue desactivada.",
                        parent=root,
                    )
                    show_login()
                    return
                root.after(60_000, monitor_session)

            root.after(60_000, monitor_session)
        except ValueError as exc:
            messagebox.showerror("Rol sin permisos configurados", str(exc), parent=root)
            show_login()

    root.deiconify()
    show_login()
    root.mainloop()


if __name__ == "__main__":
    main()
