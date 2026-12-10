from collections.abc import Callable
from tkinter import messagebox, ttk
import tkinter as tk

from mysql.connector import Error, MySQLConnection

from conexion import ReservaRepositorio
from cruds._db import Row, fetch_one
from cruds._passwords import hash_password, verify_password


BACKGROUND = "#F3F7F2"
PANEL = "#FFFFFF"
PINE = "#17443F"
SEA = "#21877D"
TEXT = "#203B38"
MUTED = "#71827D"

AuthenticatedCallback = Callable[[Row], None]
CloseCallback = Callable[[], None]


def autenticar_empleado(
    connection: MySQLConnection, documento: str, password: str
) -> Row | None:
    employee = fetch_one(
        connection,
        """
        SELECT e.id_empleado, e.documento, e.nombre, e.apellido, e.usuario,
               e.id_rol, e.activo, e.password_hash, r.nombre_rol
        FROM empleados AS e
        JOIN roles AS r ON r.id_rol = e.id_rol
        WHERE e.documento = %s
        """,
        (documento.strip(),),
    )
    if (
        employee is None
        or not bool(employee["activo"])
        or not verify_password(password, str(employee["password_hash"]))
    ):
        return None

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
    }


def configurar_primer_admin(
    connection: MySQLConnection, documento: str, password: str
) -> None:
    encoded_password = hash_password(password)
    connection.rollback()
    cursor = connection.cursor()
    try:
        connection.start_transaction()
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
    row = fetch_one(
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


class LoginWindow:
    def __init__(
        self,
        root: tk.Tk,
        repository: ReservaRepositorio,
        on_authenticated: AuthenticatedCallback,
        on_close: CloseCallback,
    ) -> None:
        self.root = root
        self.repository = repository
        self.on_authenticated = on_authenticated
        self.documento = tk.StringVar()
        self.password = tk.StringVar()

        self.root.title("Iniciar sesión · Viajes Turismo")
        self.root.geometry("480x440")
        self.root.resizable(False, False)
        self.root.configure(background=BACKGROUND)
        self.root.protocol("WM_DELETE_WINDOW", on_close)
        self._configure_style()
        self._build_layout()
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

    def _build_layout(self) -> None:
        frame = ttk.Frame(self.root, style="Login.TFrame", padding=(42, 34))
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Viajes Turismo", style="LoginTitle.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            frame,
            text="Ingresa con tu documento y contraseña de empleado.",
            style="LoginSubtitle.TLabel",
        ).pack(anchor="w", pady=(5, 24))

        card = ttk.Frame(frame, style="LoginCard.TFrame", padding=(22, 20))
        card.pack(fill="x")
        ttk.Label(card, text="RUT / Documento").pack(anchor="w")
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
        ttk.Button(
            card,
            text="Iniciar sesión",
            style="Login.TButton",
            command=self._login,
        ).pack(fill="x")
        document_entry.bind("<Return>", lambda _event: password_entry.focus_set())
        password_entry.bind("<Return>", lambda _event: self._login())
        document_entry.focus_set()
        self.setup_button_frame = ttk.Frame(frame, style="Login.TFrame")
        self.setup_button_frame.pack(fill="x", pady=(18, 0))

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
            employee = autenticar_empleado(
                self.repository.conexion,
                self.documento.get(),
                self.password.get(),
            )
        except Error as exc:
            messagebox.showerror("Error de MySQL", str(exc), parent=self.root)
            return

        if employee is None:
            self.password.set("")
            messagebox.showerror(
                "No se pudo iniciar sesión",
                "Documento o contraseña incorrectos, o cuenta inactiva.",
                parent=self.root,
            )
            return
        self.password.set("")
        self.on_authenticated(employee)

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
        ttk.Label(frame, text="Documento del empleado con rol ADMIN").pack(anchor="w")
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

    def show_login() -> None:
        clear_window()
        LoginWindow(root, repository, show_app, close)

    def show_app(employee: Row) -> None:
        clear_window()
        from interfaz_turismo import TurismoApp

        try:
            TurismoApp(root, repository, employee, show_login)
        except ValueError as exc:
            messagebox.showerror("Rol sin permisos configurados", str(exc), parent=root)
            show_login()

    root.deiconify()
    show_login()
    root.mainloop()


if __name__ == "__main__":
    main()