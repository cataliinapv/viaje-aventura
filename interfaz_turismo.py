from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from tkinter import messagebox, ttk
import tkinter as tk
from typing import Literal

from mysql.connector import Error, MySQLConnection

from conexion import ReservaRepositorio
from cruds import (
    crud_clientes,
    crud_reservas,
    crud_roles,
    crud_servicios,
    crud_tarifas,
    crud_usuarios,
)
from cruds._db import Row


BACKGROUND = "#F3F7F2"
PANEL = "#FFFFFF"
PINE = "#17443F"
SEA = "#21877D"
SEA_DARK = "#176D65"
SAND = "#E8D8B8"
CORAL = "#D97959"
TEXT = "#203B38"
MUTED = "#71827D"

FieldKind = Literal[
    "text",
    "integer",
    "decimal",
    "date",
    "boolean",
    "choice",
    "nonnegative_integer",
    "role",
    "client",
    "service",
    "tariff",
    "password",
]
CreateFunction = Callable[..., int]
UpdateFunction = Callable[..., Row]
DeleteFunction = Callable[[MySQLConnection, int], None]
ListFunction = Callable[[MySQLConnection], list[Row]]


@dataclass(frozen=True)
class FieldSpec:
    key: str
    label: str
    kind: FieldKind = "text"
    required: bool = True
    default: str | bool | None = None
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class ColumnSpec:
    key: str
    label: str
    width: int = 140


@dataclass(frozen=True)
class ModuleSpec:
    title: str
    description: str
    id_field: str
    columns: tuple[ColumnSpec, ...]
    fields: tuple[FieldSpec, ...]
    list_rows: ListFunction
    create_row: CreateFunction
    update_row: UpdateFunction
    delete_row: DeleteFunction


MODULES = {
    "clientes": ModuleSpec(
        title="Clientes",
        description="Administra los datos de las personas que viajan.",
        id_field="id_cliente",
        columns=(
            ColumnSpec("id_cliente", "ID", 70),
            ColumnSpec("documento", "Documento", 130),
            ColumnSpec("nombre", "Nombre", 150),
            ColumnSpec("apellido", "Apellido", 150),
            ColumnSpec("correo", "Correo", 220),
            ColumnSpec("telefono", "Teléfono", 140),
        ),
        fields=(
            FieldSpec("documento", "Documento"),
            FieldSpec("nombre", "Nombre"),
            FieldSpec("apellido", "Apellido"),
            FieldSpec("correo", "Correo"),
            FieldSpec("telefono", "Teléfono", required=False),
        ),
        list_rows=crud_clientes.listar_clientes,
        create_row=crud_clientes.crear_cliente,
        update_row=crud_clientes.actualizar_cliente,
        delete_row=crud_clientes.eliminar_cliente,
    ),
    "servicios": ModuleSpec(
        title="Servicios turísticos",
        description="Gestiona las experiencias y su capacidad máxima.",
        id_field="id_servicio",
        columns=(
            ColumnSpec("id_servicio", "ID", 70),
            ColumnSpec("nombre", "Servicio", 300),
            ColumnSpec("descripcion", "Descripción", 360),
            ColumnSpec("tarifa", "Tarifa", 250),
            ColumnSpec("capacidad_maxima", "Capacidad", 120),
            ColumnSpec("cupos_disponibles", "Cupos disponibles", 150),
            ColumnSpec("activo", "Activo", 100),
        ),
        fields=(
            FieldSpec("nombre", "Nombre del servicio"),
            FieldSpec("descripcion", "Descripción"),
            FieldSpec("id_tarifa", "Tarifa", "tariff"),
            FieldSpec("capacidad_maxima", "Capacidad máxima", "integer"),
            FieldSpec(
                "cupos_disponibles",
                "Cupos disponibles",
                "nonnegative_integer",
            ),
            FieldSpec("activo", "Activo", "boolean", default=True),
        ),
        list_rows=crud_servicios.listar_servicios,
        create_row=crud_servicios.crear_servicio,
        update_row=crud_servicios.actualizar_servicio,
        delete_row=crud_servicios.eliminar_servicio,
    ),
    "reservas": ModuleSpec(
        title="Reservas",
        description="Consulta y administra las reservas de tus pasajeros.",
        id_field="id_reserva",
        columns=(
            ColumnSpec("id_reserva", "ID", 65),
            ColumnSpec("codigo_trazabilidad", "Código", 245),
            ColumnSpec("cliente_nombre", "Cliente", 220),
            ColumnSpec("servicio_nombre", "Servicio", 240),
            ColumnSpec("tarifa_nombre", "Tarifa", 180),
            ColumnSpec("empleado_nombre", "Empleado", 190),
            ColumnSpec("fecha_inicio", "Inicio", 110),
            ColumnSpec("fecha_fin", "Término", 110),
            ColumnSpec("cantidad_cupos", "Cupos", 75),
            ColumnSpec("total_calculado", "Total", 110),
            ColumnSpec("estado", "Estado", 125),
        ),
        fields=(
            FieldSpec("id_cliente", "Cliente (RUT)", "client"),
            FieldSpec("id_servicio", "Servicio", "service"),
            FieldSpec("id_tarifa", "Tarifa", "tariff"),
            FieldSpec("fecha_inicio", "Fecha de inicio (dd-mm-aaaa)", "date"),
            FieldSpec("fecha_fin", "Fecha de término (dd-mm-aaaa)", "date"),
            FieldSpec("cantidad_cupos", "Cantidad de cupos", "integer"),
            FieldSpec("total_calculado", "Total calculado", "decimal"),
            FieldSpec(
                "estado",
                "Estado",
                "choice",
                default="CONFIRMADA",
                choices=(
                    "CONFIRMADA",
                    "POR CONFIRMAR",
                    "MODIFICADA",
                    "CANCELADA",
                    "FINALIZADA",
                ),
            ),
        ),
        list_rows=crud_reservas.listar_reservas,
        create_row=crud_reservas.crear_reserva,
        update_row=crud_reservas.actualizar_reserva,
        delete_row=crud_reservas.eliminar_reserva,
    ),
    "tarifas": ModuleSpec(
        title="Tarifas",
        description="Define precios y periodos de vigencia por servicio.",
        id_field="id_tarifa",
        columns=(
            ColumnSpec("id_tarifa", "ID", 70),
            ColumnSpec("temporada", "Temporada", 150),
            ColumnSpec("precio_por_dia", "Precio por día", 140),
            ColumnSpec("fecha_inicio_vigencia", "Vigente desde", 140),
            ColumnSpec("fecha_fin_vigencia", "Vigente hasta", 140),
            ColumnSpec("activa", "Activa", 90),
        ),
        fields=(
            FieldSpec("temporada", "Temporada"),
            FieldSpec("precio_por_dia", "Precio por día", "decimal"),
            FieldSpec("fecha_inicio_vigencia", "Inicio de vigencia", "date"),
            FieldSpec("fecha_fin_vigencia", "Fin de vigencia", "date"),
            FieldSpec("activa", "Activa", "boolean", default=True),
        ),
        list_rows=crud_tarifas.listar_tarifas,
        create_row=crud_tarifas.crear_tarifa,
        update_row=crud_tarifas.actualizar_tarifa,
        delete_row=crud_tarifas.eliminar_tarifa,
    ),
    "roles": ModuleSpec(
        title="Roles",
        description="Define los roles disponibles para el personal.",
        id_field="id_rol",
        columns=(
            ColumnSpec("id_rol", "ID", 70),
            ColumnSpec("nombre_rol", "Rol", 180),
            ColumnSpec("descripcion", "Descripción", 360),
        ),
        fields=(
            FieldSpec("nombre_rol", "Nombre del rol"),
            FieldSpec("descripcion", "Descripción", required=False),
        ),
        list_rows=crud_roles.listar_roles,
        create_row=crud_roles.crear_rol,
        update_row=crud_roles.actualizar_rol,
        delete_row=crud_roles.eliminar_rol,
    ),
    "usuarios": ModuleSpec(
        title="Usuarios / empleados",
        description="Administra las cuentas y roles del personal.",
        id_field="id_empleado",
        columns=(
            ColumnSpec("id_empleado", "ID", 70),
            ColumnSpec("documento", "Documento", 140),
            ColumnSpec("nombre", "Nombre", 140),
            ColumnSpec("apellido", "Apellido", 140),
            ColumnSpec("usuario", "Usuario", 150),
            ColumnSpec("nombre_rol", "Rol", 130),
            ColumnSpec("activo", "Activo", 90),
        ),
        fields=(
            FieldSpec("documento", "Documento"),
            FieldSpec("nombre", "Nombre"),
            FieldSpec("apellido", "Apellido"),
            FieldSpec("usuario", "Nombre de usuario"),
            FieldSpec("id_rol", "Rol", "role"),
            FieldSpec("activo", "Activo", "boolean", default=True),
            FieldSpec("password", "Contraseña", "password", required=False),
            FieldSpec(
                "confirm_password",
                "Confirmar contraseña",
                "password",
                required=False,
            ),
        ),
        list_rows=crud_usuarios.listar_usuarios,
        create_row=crud_usuarios.crear_usuario,
        update_row=crud_usuarios.actualizar_usuario,
        delete_row=crud_usuarios.eliminar_usuario,
    ),
}

_ALL_ACTIONS = frozenset({"view", "create", "edit", "delete"})
ROLE_PERMISSIONS: dict[str, dict[str, frozenset[str]]] = {
    "ADMIN": {module: _ALL_ACTIONS for module in MODULES},
    "AGENTE": {
        "clientes": frozenset({"view", "create", "edit"}),
        "servicios": frozenset({"view"}),
        "reservas": frozenset({"view", "create", "edit"}),
        "tarifas": frozenset({"view"}),
    },
    "SUPERVISOR": {
        module: _ALL_ACTIONS
        for module in ("clientes", "servicios", "reservas", "tarifas")
    },
}


def _parse_field(
    field: FieldSpec,
    raw_value: str,
    role_ids_by_name: Mapping[str, int] | None = None,
    option_ids_by_label: Mapping[str, int] | None = None,
) -> object:
    value = raw_value.strip()
    if not value:
        if field.required:
            raise ValueError(f"El campo «{field.label}» es obligatorio.")
        return None

    if field.kind == "text":
        return value
    if field.kind == "integer":
        try:
            result = int(value)
        except ValueError as exc:
            raise ValueError(f"«{field.label}» debe ser un número entero.") from exc
        if result <= 0:
            raise ValueError(f"«{field.label}» debe ser mayor que cero.")
        return result
    if field.kind == "nonnegative_integer":
        try:
            result = int(value)
        except ValueError as exc:
            raise ValueError(f"«{field.label}» debe ser un número entero.") from exc
        if result < 0:
            raise ValueError(f"«{field.label}» no puede ser negativo.")
        return result
    if field.kind == "decimal":
        try:
            result = Decimal(value)
        except InvalidOperation as exc:
            raise ValueError(f"«{field.label}» debe ser un monto decimal.") from exc
        if not result.is_finite() or result <= 0:
            raise ValueError(f"«{field.label}» debe ser mayor que cero.")
        return result
    if field.kind == "date":
        try:
            return datetime.strptime(value, "%d-%m-%Y").date()
        except ValueError as exc:
            raise ValueError(
                f"«{field.label}» debe usar el formato dd-mm-aaaa."
            ) from exc
    if field.kind == "boolean":
        if value == "Sí":
            return True
        if value == "No":
            return False
        raise ValueError(f"Selecciona Sí o No para «{field.label}».")
    if field.kind == "choice":
        if value not in field.choices:
            raise ValueError(f"Selecciona una opción válida para «{field.label}».")
        return value
    if field.kind == "role":
        if role_ids_by_name is None or value not in role_ids_by_name:
            raise ValueError(f"Selecciona un rol existente para «{field.label}».")
        return role_ids_by_name[value]
    if field.kind in {"client", "service", "tariff"}:
        if option_ids_by_label is None or value not in option_ids_by_label:
            if field.kind == "client":
                raise ValueError("No se encontró un cliente con ese RUT.")
            raise ValueError(f"Selecciona una opción válida para «{field.label}».")
        return option_ids_by_label[value]
    if field.kind == "password":
        return value
    raise ValueError(f"Tipo de campo desconocido: {field.kind}.")


def _field_display_value(field: FieldSpec, value: object) -> str:
    if value is None:
        return ""
    if field.kind == "boolean":
        return "Sí" if bool(value) else "No"
    if field.kind == "date" and isinstance(value, date):
        return value.strftime("%d-%m-%Y")
    return str(value)


class TurismoApp:
    def __init__(
        self,
        root: tk.Tk,
        repository: ReservaRepositorio,
        employee: Row,
        on_logout: Callable[[], None],
    ) -> None:
        self.root = root
        self.repository = repository
        self.connection = repository.conexion
        self.employee = employee
        self.role = str(employee["nombre_rol"])
        self.permissions = ROLE_PERMISSIONS.get(self.role, {})
        if not self.permissions:
            raise ValueError(f"El rol «{self.role}» no tiene permisos configurados.")
        self.on_logout = on_logout
        self.current_module = "clientes"
        self.tree: ttk.Treeview | None = None
        self.records_by_id: dict[int, Row] = {}
        self.nav_buttons: dict[str, ttk.Button] = {}

        self._configure_window()
        self._build_layout()
        self._select_module(self.current_module)
        self.root.protocol("WM_DELETE_WINDOW", self._close)

    def _configure_window(self) -> None:
        self.root.title("Viajes Turismo")
        self.root.geometry("1280x760")
        self.root.minsize(1000, 620)
        self.root.configure(background=BACKGROUND)

        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("App.TFrame", background=BACKGROUND)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("Sidebar.TFrame", background=PINE)
        style.configure("Header.TFrame", background=PINE)
        style.configure("HeaderTitle.TLabel", background=PINE, foreground="white", font=("Segoe UI", 22, "bold"))
        style.configure("HeaderSubtitle.TLabel", background=PINE, foreground="#D7E8DE", font=("Segoe UI", 10))
        style.configure("PageTitle.TLabel", background=BACKGROUND, foreground=TEXT, font=("Segoe UI", 19, "bold"))
        style.configure("PageSubtitle.TLabel", background=BACKGROUND, foreground=MUTED, font=("Segoe UI", 10))
        style.configure("Nav.TButton", background=PINE, foreground="#E9F1EC", anchor="w", padding=(16, 12), font=("Segoe UI", 10))
        style.map("Nav.TButton", background=[("active", SEA_DARK)])
        style.configure("NavSelected.TButton", background=SEA, foreground="white", anchor="w", padding=(16, 12), font=("Segoe UI", 10, "bold"))
        style.map("NavSelected.TButton", background=[("active", SEA_DARK)])
        style.configure("Primary.TButton", background=SEA, foreground="white", padding=(16, 9), font=("Segoe UI", 10, "bold"))
        style.map("Primary.TButton", background=[("active", SEA_DARK)])
        style.configure("Secondary.TButton", background=SAND, foreground=TEXT, padding=(14, 9), font=("Segoe UI", 10))
        style.map("Secondary.TButton", background=[("active", "#DCC69C")])
        style.configure("Danger.TButton", background=CORAL, foreground="white", padding=(14, 9), font=("Segoe UI", 10, "bold"))
        style.map("Danger.TButton", background=[("active", "#BC6349")])
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT, rowheight=34, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background="#E7EFE8", foreground=PINE, font=("Segoe UI", 10, "bold"), padding=(8, 9))
        style.map("Treeview", background=[("selected", "#D4EAE4")], foreground=[("selected", TEXT)])
        style.configure("Status.TLabel", background=BACKGROUND, foreground=MUTED, font=("Segoe UI", 9))

    def _build_layout(self) -> None:
        shell = ttk.Frame(self.root, style="App.TFrame")
        shell.pack(fill="both", expand=True)

        header = ttk.Frame(shell, style="Header.TFrame", padding=(28, 18))
        header.pack(fill="x")
        header_top = ttk.Frame(header, style="Header.TFrame")
        header_top.pack(fill="x")
        ttk.Label(
            header_top, text="Viajes Turismo", style="HeaderTitle.TLabel"
        ).pack(side="left")
        employee_name = f"{self.employee['nombre']} {self.employee['apellido']}"
        ttk.Button(
            header_top,
            text=f"Cerrar sesión · {employee_name}",
            style="Secondary.TButton",
            command=self._logout,
        ).pack(side="right", padx=(12, 0), pady=(4, 0))
        ttk.Label(
            header,
            text=f"Sesión: {employee_name} · {self.role}",
            style="HeaderSubtitle.TLabel",
        ).pack(anchor="w", pady=(3, 0))

        body = ttk.Frame(shell, style="App.TFrame")
        body.pack(fill="both", expand=True)
        sidebar = ttk.Frame(body, style="Sidebar.TFrame", width=230, padding=(12, 20))
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        ttk.Label(
            sidebar,
            text="GESTIÓN",
            background=PINE,
            foreground="#B9D2C6",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", padx=12, pady=(2, 12))

        for key, spec in MODULES.items():
            if not self._can("view", key):
                continue
            button = ttk.Button(
                sidebar,
                text=spec.title,
                style="Nav.TButton",
                command=lambda selected=key: self._select_module(selected),
            )
            button.pack(fill="x", pady=3)
            self.nav_buttons[key] = button

        content = ttk.Frame(body, style="App.TFrame", padding=(30, 25, 30, 18))
        content.pack(side="left", fill="both", expand=True)
        heading = ttk.Frame(content, style="App.TFrame")
        heading.pack(fill="x")
        self.page_title = ttk.Label(heading, style="PageTitle.TLabel")
        self.page_title.pack(anchor="w")
        self.page_description = ttk.Label(heading, style="PageSubtitle.TLabel")
        self.page_description.pack(anchor="w", pady=(4, 17))

        actions = ttk.Frame(content, style="App.TFrame")
        actions.pack(fill="x", pady=(0, 14))
        if self._can("create"):
            ttk.Button(
                actions,
                text="+ Nuevo",
                style="Primary.TButton",
                command=self._new_record,
            ).pack(side="left")
        if self._can("edit"):
            ttk.Button(
                actions,
                text="Editar",
                style="Secondary.TButton",
                command=self._edit_record,
            ).pack(side="left", padx=(9, 0))
        if self._can("delete"):
            ttk.Button(
                actions,
                text="Eliminar",
                style="Danger.TButton",
                command=self._delete_record,
            ).pack(side="left", padx=(9, 0))
        ttk.Button(actions, text="Actualizar", style="Secondary.TButton", command=self._refresh).pack(side="right")

        self.table_frame = ttk.Frame(content, style="Panel.TFrame", padding=1)
        self.table_frame.pack(fill="both", expand=True)
        self.status = tk.StringVar(value="Listo")
        ttk.Label(content, textvariable=self.status, style="Status.TLabel").pack(anchor="w", pady=(9, 0))

    def _can(self, action: str, module: str | None = None) -> bool:
        return action in self.permissions.get(module or self.current_module, ())

    def _select_module(self, key: str) -> None:
        if not self._can("view", key):
            return
        self.current_module = key
        spec = MODULES[key]
        self.page_title.configure(text=spec.title)
        self.page_description.configure(text=spec.description)
        for button_key, button in self.nav_buttons.items():
            button.configure(style="NavSelected.TButton" if button_key == key else "Nav.TButton")
        self._build_table(spec)
        self._refresh()

    def _build_table(self, spec: ModuleSpec) -> None:
        for child in self.table_frame.winfo_children():
            child.destroy()

        columns = tuple(column.key for column in spec.columns)
        tree = ttk.Treeview(
            self.table_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        for column in spec.columns:
            tree.heading(column.key, text=column.label)
            tree.column(column.key, width=column.width, minwidth=65, anchor="w")
        vertical = ttk.Scrollbar(self.table_frame, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(self.table_frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        self.table_frame.rowconfigure(0, weight=1)
        self.table_frame.columnconfigure(0, weight=1)
        tree.bind("<Double-1>", lambda _event: self._edit_record())
        self.tree = tree

    def _refresh(self) -> None:
        if self.tree is None:
            return
        spec = MODULES[self.current_module]
        try:
            rows = spec.list_rows(self.connection)
        except Error as exc:
            messagebox.showerror("Error de MySQL", str(exc), parent=self.root)
            return

        self.records_by_id.clear()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for row in rows:
            record_id = int(row[spec.id_field])
            self.records_by_id[record_id] = row
            values = tuple(
                self._display_value(
                    row.get(column.key),
                    is_boolean=column.key in {"activo", "activa"},
                )
                for column in spec.columns
            )
            self.tree.insert("", "end", iid=str(record_id), values=values)
        self.status.set(f"{len(rows)} registro(s)")

    @staticmethod
    def _display_value(value: object, is_boolean: bool = False) -> str:
        if value is None:
            return "—"
        if is_boolean:
            return "Sí" if bool(value) else "No"
        if isinstance(value, bool):
            return "Sí" if value else "No"
        return str(value)

    def _selected_record(self) -> Row | None:
        if self.tree is None:
            return None
        selection = self.tree.selection()
        if not selection:
            return None
        return self.records_by_id.get(int(selection[0]))

    def _new_record(self) -> None:
        if not self._can("create"):
            return
        self._open_form()

    def _edit_record(self) -> None:
        if not self._can("edit"):
            return
        record = self._selected_record()
        if record is None:
            messagebox.showinfo("Editar registro", "Selecciona un registro de la tabla.", parent=self.root)
            return
        self._open_form(record)

    def _delete_record(self) -> None:
        if not self._can("delete"):
            return
        record = self._selected_record()
        if record is None:
            messagebox.showinfo("Eliminar registro", "Selecciona un registro de la tabla.", parent=self.root)
            return
        spec = MODULES[self.current_module]
        record_id = int(record[spec.id_field])
        if not messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Eliminar este registro de {spec.title.lower()}?",
            parent=self.root,
        ):
            return
        try:
            spec.delete_row(self.connection, record_id)
        except (Error, LookupError) as exc:
            messagebox.showerror("No se pudo eliminar", str(exc), parent=self.root)
            return
        self.status.set("Registro eliminado")
        self._refresh()

    def _open_form(self, record: Row | None = None) -> None:
        action = "edit" if record is not None else "create"
        if not self._can(action):
            return

        spec = MODULES[self.current_module]
        role_ids_by_name: dict[str, int] = {}
        role_names_by_id: dict[int, str] = {}
        option_ids_by_kind: dict[str, dict[str, int]] = {}
        option_labels_by_kind: dict[str, dict[int, str]] = {}
        tariff_rows_by_id: dict[int, Row] = {}
        service_tariff_by_id: dict[int, int | None] = {}
        if any(field.kind == "role" for field in spec.fields):
            try:
                roles = [
                    role
                    for role in crud_roles.listar_roles(self.connection)
                    if str(role["nombre_rol"]) in ROLE_PERMISSIONS
                ]
            except Error as exc:
                messagebox.showerror("No se pudieron cargar los roles", str(exc), parent=self.root)
                return
            role_ids_by_name = {
                str(role["nombre_rol"]): int(role["id_rol"]) for role in roles
            }
            role_names_by_id = {
                role_id: role_name for role_name, role_id in role_ids_by_name.items()
            }
            if not role_ids_by_name:
                messagebox.showinfo(
                    "No hay roles disponibles",
                    "Crea al menos un rol antes de registrar un empleado.",
                    parent=self.root,
                )
                return

        if self.current_module == "reservas":
            try:
                clients = crud_clientes.listar_clientes(self.connection)
                services = crud_servicios.listar_servicios(self.connection)
                tariffs = crud_tarifas.listar_tarifas(self.connection)
            except Error as exc:
                messagebox.showerror(
                    "No se pudieron cargar las reservas",
                    str(exc),
                    parent=self.root,
                )
                return

            client_ids_by_label = {
                str(row["documento"]): int(row["id_cliente"]) for row in clients
            }
            service_ids_by_label = {
                f"{row['nombre']} ({row['capacidad_maxima']} cupos)": int(
                    row["id_servicio"]
                )
                for row in services
                if bool(row["activo"])
            }
            tariff_ids_by_label = {
                (
                    f"{row['temporada']} — "
                    f"{row['precio_por_dia']}/día "
                    f"({row['fecha_inicio_vigencia']} a "
                    f"{row['fecha_fin_vigencia']})"
                ): int(row["id_tarifa"])
                for row in tariffs
                if bool(row["activa"])
            }
            option_ids_by_kind = {
                "client": client_ids_by_label,
                "service": service_ids_by_label,
                "tariff": tariff_ids_by_label,
            }
            option_labels_by_kind = {
                "client": {
                    option_id: label
                    for label, option_id in client_ids_by_label.items()
                },
                "service": {
                    option_id: label
                    for label, option_id in service_ids_by_label.items()
                },
                "tariff": {
                    option_id: label
                    for label, option_id in tariff_ids_by_label.items()
                },
            }
            tariff_rows_by_id = {
                int(row["id_tarifa"]): row for row in tariffs
            }
            service_tariff_by_id = {
                int(row["id_servicio"]): (
                    int(row["id_tarifa"]) if row["id_tarifa"] is not None else None
                )
                for row in services
            }

        if self.current_module == "servicios":
            try:
                tariffs = crud_tarifas.listar_tarifas(self.connection)
            except Error as exc:
                messagebox.showerror(
                    "No se pudieron cargar las tarifas",
                    str(exc),
                    parent=self.root,
                )
                return

            tariff_ids_by_label = {
                (
                    f"{row['temporada']} — "
                    f"{row['precio_por_dia']}/día "
                    f"({row['fecha_inicio_vigencia']} a "
                    f"{row['fecha_fin_vigencia']})"
                ): int(row["id_tarifa"])
                for row in tariffs
                if bool(row["activa"])
            }
            option_ids_by_kind["tariff"] = tariff_ids_by_label
            option_labels_by_kind["tariff"] = {
                option_id: label
                for label, option_id in tariff_ids_by_label.items()
            }

        dialog = tk.Toplevel(self.root)
        dialog.title(f"{'Editar' if record else 'Nuevo'} · {spec.title}")
        dialog.geometry("560x760")
        dialog.minsize(500, 500)
        dialog.configure(background=BACKGROUND)
        dialog.transient(self.root)
        dialog.grab_set()

        form = ttk.Frame(dialog, style="App.TFrame", padding=(24, 20))
        form.pack(fill="both", expand=True)
        ttk.Label(
            form,
            text=f"{'Editar' if record else 'Nuevo'} {spec.title.lower()}",
            style="PageTitle.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 18))
        variables: dict[str, tk.StringVar] = {}
        widgets: dict[str, ttk.Widget] = {}
        availability_var = tk.StringVar(value="Cupos disponibles: —")
        available_cupos: int | None = None

        for row_index, field in enumerate(spec.fields, start=1):
            ttk.Label(
                form,
                text=field.label,
                background=BACKGROUND,
                foreground=TEXT,
                font=("Segoe UI", 10, "bold"),
            ).grid(row=row_index, column=0, sticky="w", padx=(0, 18), pady=8)
            existing_value = record.get(field.key) if record is not None else field.default
            if field.kind == "role":
                initial = (
                    role_names_by_id.get(int(existing_value), "")
                    if existing_value is not None
                    else ""
                )
            elif field.kind in {"client", "service", "tariff"}:
                initial = (
                    option_labels_by_kind[field.kind].get(int(existing_value), "")
                    if existing_value is not None
                    else ""
                )
            else:
                initial = _field_display_value(field, existing_value)
            variable = tk.StringVar(value=initial)
            variables[field.key] = variable

            if field.kind == "boolean":
                widget = ttk.Combobox(form, textvariable=variable, values=("Sí", "No"), state="readonly")
            elif field.kind == "choice":
                choices = field.choices
                if (
                    self.current_module == "reservas"
                    and field.key == "estado"
                    and record is None
                ):
                    choices = ("CONFIRMADA", "POR CONFIRMAR")
                widget = ttk.Combobox(
                    form,
                    textvariable=variable,
                    values=choices,
                    state="readonly",
                )
            elif field.kind == "role":
                widget = ttk.Combobox(
                    form,
                    textvariable=variable,
                    values=tuple(role_ids_by_name),
                    state="readonly",
                )
            elif field.kind == "client":
                widget = ttk.Entry(
                    form,
                    textvariable=variable,
                    font=("Segoe UI", 10),
                )
            elif field.kind == "tariff":
                if self.current_module == "servicios":
                    widget = ttk.Combobox(
                        form,
                        textvariable=variable,
                        values=tuple(option_ids_by_kind[field.kind]),
                        state="readonly",
                    )
                else:
                    widget = ttk.Entry(
                        form,
                        textvariable=variable,
                        state="readonly",
                        font=("Segoe UI", 10),
                    )
            elif field.kind == "service":
                widget = ttk.Combobox(
                    form,
                    textvariable=variable,
                    values=tuple(option_ids_by_kind[field.kind]),
                    state="readonly",
                )
            elif field.kind == "password":
                widget = ttk.Entry(
                    form,
                    textvariable=variable,
                    show="*",
                    font=("Segoe UI", 10),
                )
            elif field.key in {"tarifa_congelada", "total_calculado"}:
                widget = ttk.Entry(
                    form,
                    textvariable=variable,
                    state="readonly",
                    font=("Segoe UI", 10),
                )
            else:
                widget = ttk.Entry(form, textvariable=variable, font=("Segoe UI", 10))
            widget.grid(row=row_index, column=1, sticky="ew", pady=8)
            widgets[field.key] = widget
            if field.key == "cantidad_cupos":
                ttk.Label(
                    form,
                    textvariable=availability_var,
                    background=BACKGROUND,
                    foreground=MUTED,
                    font=("Segoe UI", 9),
                ).grid(row=row_index, column=2, sticky="w", padx=(10, 0))

        form.columnconfigure(1, weight=1)
        form.columnconfigure(2, weight=0)
        footer = ttk.Frame(form, style="App.TFrame")
        footer.grid(row=len(spec.fields) + 1, column=0, columnspan=3, sticky="e", pady=(20, 0))
        ttk.Button(footer, text="Cancelar", style="Secondary.TButton", command=dialog.destroy).pack(side="right")

        if self.current_module == "reservas":
            tariff_values_by_label = option_ids_by_kind["tariff"]

            def parse_date(raw_value: str) -> date:
                return datetime.strptime(raw_value, "%d-%m-%Y").date()

            def selected_option_id(kind: str) -> int | None:
                field_key = {
                    "client": "id_cliente",
                    "service": "id_servicio",
                    "tariff": "id_tarifa",
                }[kind]
                label = variables[field_key].get()
                return option_ids_by_kind[kind].get(label)

            def update_tariff_details() -> None:
                tariff_id = selected_option_id("tariff")
                if tariff_id is None:
                    variables["total_calculado"].set("")
                    return
                tariff = tariff_rows_by_id[tariff_id]
                price = Decimal(str(tariff["precio_por_dia"]))
                try:
                    cupos = int(variables["cantidad_cupos"].get())
                    if cupos <= 0:
                        raise ValueError
                    variables["total_calculado"].set(str(price * cupos))
                except (ValueError, InvalidOperation):
                    variables["total_calculado"].set("")

            def update_availability() -> None:
                nonlocal available_cupos
                service_id = selected_option_id("service")
                if service_id is None:
                    available_cupos = None
                    availability_var.set("Cupos disponibles: selecciona un servicio")
                    return
                try:
                    start = parse_date(variables["fecha_inicio"].get())
                    end = parse_date(variables["fecha_fin"].get())
                    available = crud_reservas.obtener_cupos_disponibles(
                        self.connection,
                        service_id,
                        start,
                        end,
                        int(record["id_reserva"]) if record is not None else None,
                    )
                    available_cupos = available
                    availability_var.set(f"Cupos disponibles: {available}")
                except (Error, LookupError):
                    available_cupos = None
                    availability_var.set("Cupos disponibles: no se pudo consultar")
                except ValueError:
                    available_cupos = None
                    availability_var.set("Cupos disponibles: fechas inválidas")

            def validate_cupos(raw_value: str) -> bool:
                if raw_value == "":
                    return True
                try:
                    cupos = int(raw_value)
                except ValueError:
                    return False
                if cupos < 1:
                    return False
                return available_cupos is None or cupos <= available_cupos

            cupos_widget = widgets["cantidad_cupos"]
            cupos_widget.configure(
                validate="key",
                validatecommand=(self.root.register(validate_cupos), "%P"),
            )

            def refresh_tariff() -> None:
                service_id = selected_option_id("service")
                if service_id is None:
                    variables["id_tarifa"].set("")
                    update_tariff_details()
                    update_availability()
                    return

                assigned_tariff_id = service_tariff_by_id.get(service_id)
                selected_label = ""
                if assigned_tariff_id is not None:
                    selected_label = next(
                        (
                            label
                            for label, tariff_id in tariff_values_by_label.items()
                            if tariff_id == assigned_tariff_id
                        ),
                        "",
                    )

                variables["id_tarifa"].set(selected_label)
                update_tariff_details()
                update_availability()

            variables["id_servicio"].trace_add(
                "write",
                lambda *_args: refresh_tariff(),
            )
            widgets["id_servicio"].bind(
                "<<ComboboxSelected>>",
                lambda _event: refresh_tariff(),
            )
            variables["fecha_inicio"].trace_add(
                "write",
                lambda *_args: refresh_tariff(),
            )
            variables["fecha_fin"].trace_add(
                "write",
                lambda *_args: refresh_tariff(),
            )
            variables["cantidad_cupos"].trace_add(
                "write",
                lambda *_args: update_tariff_details(),
            )
            variables["id_tarifa"].trace_add(
                "write",
                lambda *_args: update_tariff_details(),
            )
            refresh_tariff()

        def save() -> None:
            try:
                values = {
                    field.key: _parse_field(
                        field,
                        variables[field.key].get(),
                        role_ids_by_name,
                        option_ids_by_kind.get(field.kind),
                    )
                    for field in spec.fields
                    if field.kind != "password"
                }
                if self.current_module == "reservas":
                    if values["fecha_fin"] < values["fecha_inicio"]:
                        raise ValueError(
                            "La fecha final no puede ser anterior a la fecha inicial."
                        )
                    available = crud_reservas.obtener_cupos_disponibles(
                        self.connection,
                        int(values["id_servicio"]),
                        values["fecha_inicio"],
                        values["fecha_fin"],
                        int(record["id_reserva"]) if record is not None else None,
                    )
                    if int(values["cantidad_cupos"]) > available:
                        raise ValueError(
                            f"Solo quedan {available} cupos disponibles."
                        )
                    selected_tariff = tariff_rows_by_id[int(values["id_tarifa"])]
                    price = Decimal(str(selected_tariff["precio_por_dia"]))
                    values["tarifa_congelada"] = price
                    values["total_calculado"] = (
                        price * int(values["cantidad_cupos"])
                    )
                    values["id_empleado"] = (
                        int(record["id_empleado"])
                        if record is not None
                        else int(self.employee["id_empleado"])
                    )
                if self.current_module == "servicios":
                    if values["cupos_disponibles"] > values["capacidad_maxima"]:
                        raise ValueError(
                            "Los cupos disponibles no pueden superar la capacidad máxima."
                        )
                if self.current_module == "usuarios":
                    password = variables["password"].get()
                    confirmation = variables["confirm_password"].get()
                    if record is None and not password:
                        raise ValueError("Ingresa una contraseña para el nuevo empleado.")
                    if password != confirmation and (password or confirmation):
                        raise ValueError("Las contraseñas no coinciden.")
                    values["password"] = password or None

                if record is None:
                    new_id = spec.create_row(self.connection, **values)
                    result_message = f"Registro creado con ID {new_id}."
                else:
                    record_id = int(record[spec.id_field])
                    spec.update_row(self.connection, record_id, **values)
                    result_message = "Cambios guardados."
            except (Error, LookupError, ValueError, InvalidOperation) as exc:
                messagebox.showerror("No se pudo guardar", str(exc), parent=dialog)
                return

            if self.current_module == "usuarios":
                variables["password"].set("")
                variables["confirm_password"].set("")
            dialog.destroy()
            self._refresh()
            self.status.set(result_message)

        ttk.Button(footer, text="Guardar", style="Primary.TButton", command=save).pack(side="right", padx=(0, 8))

    def _logout(self) -> None:
        if messagebox.askyesno(
            "Cerrar sesión",
            "¿Quieres cerrar la sesión actual?",
            parent=self.root,
        ):
            self.on_logout()

    def _close(self) -> None:
        try:
            self.repository.cerrar()
        except Error as exc:
            messagebox.showerror("Error al cerrar MySQL", str(exc), parent=self.root)
        finally:
            self.root.destroy()


def main() -> None:
    from login import main as login_main

    login_main()


if __name__ == "__main__":
    main()
