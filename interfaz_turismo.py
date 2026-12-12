from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import re
import unicodedata
from tkinter import messagebox, simpledialog, ttk
import tkinter as tk
from typing import Literal

from mysql.connector import Error, MySQLConnection

from conexion import ReservaRepositorio
from cruds import (
    crud_clientes,
    crud_destinos,
    crud_paquetes,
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
    "discount",
    "date",
    "boolean",
    "choice",
    "nonnegative_integer",
    "role",
    "client",
    "service",
    "package",
    "tariff",
    "password",
    "person_name",
    "email",
    "phone",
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
            ColumnSpec("codigo", "Código", 230),
            ColumnSpec("documento", "Documento", 130),
            ColumnSpec("nombre", "Nombre", 150),
            ColumnSpec("apellido", "Apellido", 150),
            ColumnSpec("activo", "Activo", 90),
            ColumnSpec("correo", "Correo", 220),
            ColumnSpec("telefono", "Teléfono", 140),
            ColumnSpec("fecha_inscripcion", "Inscripción", 155),
            ColumnSpec("fecha_baja", "Fecha de baja", 155),
        ),
        fields=(
            FieldSpec("documento", "Documento"),
            FieldSpec("nombre", "Nombre", "person_name"),
            FieldSpec("apellido", "Apellido", "person_name"),
            FieldSpec("correo", "Correo", "email"),
            FieldSpec("telefono", "Teléfono", "phone", required=False),
            FieldSpec("activo", "Activo", "boolean", default=True),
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
            ColumnSpec("codigo", "Código", 230),
            ColumnSpec("nombre", "Servicio", 300),
            ColumnSpec("descripcion", "Descripción", 360),
            ColumnSpec("horario", "Horario", 180),
            ColumnSpec("destinos", "Destinos, fechas y costo", 320),
            ColumnSpec("tarifa", "Tarifa", 250),
            ColumnSpec("descuento_porcentaje", "Descuento paquete (%)", 130),
            ColumnSpec("fecha_inicio_disponibilidad", "Disponible desde", 130),
            ColumnSpec("fecha_fin_disponibilidad", "Disponible hasta", 130),
            ColumnSpec("capacidad_maxima", "Capacidad", 120),
            ColumnSpec("activo", "Activo", 100),
        ),
        fields=(
            FieldSpec("nombre", "Nombre del servicio"),
            FieldSpec("descripcion", "Descripción"),
            FieldSpec("horario", "Horario"),
            FieldSpec("fecha_inicio_disponibilidad", "Disponible desde", "date"),
            FieldSpec("fecha_fin_disponibilidad", "Disponible hasta", "date"),
            FieldSpec("id_tarifa", "Tarifa", "tariff"),
            FieldSpec("capacidad_maxima", "Capacidad máxima", "integer"),
            FieldSpec(
                "descuento_porcentaje",
                "Descuento con varios destinos (%)",
                "discount",
                required=False,
                default="0",
            ),
            FieldSpec("activo", "Activo", "boolean", default=True),
        ),
        list_rows=crud_servicios.listar_servicios,
        create_row=crud_servicios.crear_servicio,
        update_row=crud_servicios.actualizar_servicio,
        delete_row=crud_servicios.eliminar_servicio,
    ),
    "paquetes": ModuleSpec(
        title="Paquetes turísticos",
        description="Agrupa servicios y administra descuentos por servicio y por paquete.",
        id_field="id_paquete",
        columns=(
            ColumnSpec("codigo", "Código", 220),
            ColumnSpec("nombre", "Paquete", 190),
            ColumnSpec("servicios", "Servicios incluidos", 360),
            ColumnSpec("descuento_porcentaje", "Descuento paquete (%)", 145),
            ColumnSpec("subtotal_diario", "Subtotal diario", 145),
            ColumnSpec("total_diario_con_descuento", "Total diario con descuento", 190),
            ColumnSpec("activo", "Activo", 90),
        ),
        fields=(
            FieldSpec("nombre", "Nombre del paquete"),
            FieldSpec("descripcion", "Descripción", required=False),
            FieldSpec(
                "descuento_porcentaje",
                "Descuento total del paquete (%)",
                "discount",
                required=False,
                default="0",
            ),
            FieldSpec("activo", "Activo", "boolean", default=True),
        ),
        list_rows=crud_paquetes.listar_paquetes,
        create_row=crud_paquetes.crear_paquete,
        update_row=crud_paquetes.actualizar_paquete,
        delete_row=crud_paquetes.eliminar_paquete,
    ),
    "destinos": ModuleSpec(
        title="Destinos",
        description="Administra los lugares que forman parte de los paquetes turísticos.",
        id_field="id_destino",
        columns=(
            ColumnSpec("codigo", "Código", 230),
            ColumnSpec("nombre", "Destino", 220),
            ColumnSpec("descripcion", "Descripción", 420),
            ColumnSpec("activo", "Activo", 100),
        ),
        fields=(
            FieldSpec("nombre", "Nombre del destino"),
            FieldSpec("descripcion", "Descripción", required=False),
            FieldSpec("activo", "Activo", "boolean", default=True),
        ),
        list_rows=crud_destinos.listar_destinos,
        create_row=crud_destinos.crear_destino,
        update_row=crud_destinos.actualizar_destino,
        delete_row=crud_destinos.eliminar_destino,
    ),
    "reservas": ModuleSpec(
        title="Reservas",
        description="Consulta y administra las reservas de tus pasajeros.",
        id_field="id_reserva",
        columns=(
            ColumnSpec("codigo_trazabilidad", "Código", 245),
            ColumnSpec("cliente_nombre", "Cliente", 220),
            ColumnSpec("servicio_nombre", "Servicio", 240),
            ColumnSpec("tarifa_nombre", "Tarifa", 180),
            ColumnSpec("empleado_nombre", "Empleado", 190),
            ColumnSpec("fecha_inicio", "Inicio", 110),
            ColumnSpec("fecha_fin", "Término", 110),
            ColumnSpec("cupos_por_fecha", "Cupos por fecha", 220),
            ColumnSpec("total_calculado", "Total", 110),
            ColumnSpec("estado", "Estado", 125),
        ),
        fields=(
            FieldSpec("id_cliente", "Cliente (RUT)", "client"),
            FieldSpec("id_servicio", "Servicio individual", "service", required=False),
            FieldSpec("id_paquete", "Paquete turístico", "package", required=False),
            FieldSpec("id_tarifa", "Tarifa", "tariff", required=False),
            FieldSpec("fecha_inicio", "Fecha de inicio (dd-mm-aaaa)", "date"),
            FieldSpec("fecha_fin", "Fecha de término (opcional)", "date", required=False),
            FieldSpec("cantidad_cupos", "Cupos por día (base)", "integer"),
            FieldSpec("total_calculado", "Total: tarifa diaria x cupos de cada fecha", "decimal"),
            FieldSpec(
                "estado",
                "Estado",
                "choice",
                default="CONFIRMADA",
                choices=(
                    "CONFIRMADA",
                    "POR CONFIRMAR",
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
            ColumnSpec("codigo", "Código", 230),
            ColumnSpec("temporada", "Temporada", 150),
            ColumnSpec("precio_por_dia", "Precio diario (CLP/dia)", 160),
            ColumnSpec("activa", "Activa", 90),
        ),
        fields=(
            FieldSpec("temporada", "Temporada"),
            FieldSpec("precio_por_dia", "Precio diario (CLP)", "decimal"),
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
            ColumnSpec("codigo", "Código", 230),
            ColumnSpec("activo", "Activo", 90),
            ColumnSpec("nombre_rol", "Rol", 180),
            ColumnSpec("descripcion", "Descripción", 360),
        ),
        fields=(
            FieldSpec("nombre_rol", "Nombre del rol"),
            FieldSpec("descripcion", "Descripción", required=False),
            FieldSpec("activo", "Activo", "boolean", default=True),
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
            ColumnSpec("codigo", "Código", 230),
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
        "paquetes": frozenset({"view"}),
        "reservas": frozenset({"view", "create", "edit"}),
        "tarifas": frozenset({"view"}),
    },
    "SUPERVISOR": {
        module: _ALL_ACTIONS
        for module in ("clientes", "servicios", "paquetes", "destinos", "reservas", "tarifas")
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
        if field.kind == "discount":
            return Decimal("0")
        if field.required:
            raise ValueError(f"El campo «{field.label}» es obligatorio.")
        return None

    if field.kind == "text":
        return value
    if field.kind == "person_name":
        if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+(?:[ '-][A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)*", value):
            raise ValueError(f"«{field.label}» solo puede contener letras y espacios.")
        return value
    if field.kind == "email":
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("El correo debe tener un formato válido (ejemplo@dominio.cl).")
        return value
    if field.kind == "phone":
        digits = re.sub(r"[\s()-]", "", value)
        if digits.startswith("+569"):
            digits = digits[4:]
        elif digits.startswith("569"):
            digits = digits[3:]
        if not re.fullmatch(r"\d{8}", digits):
            raise ValueError("El teléfono debe tener 8 dígitos; se guardará con prefijo +569.")
        return f"+569{digits}"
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
    if field.kind == "discount":
        try:
            result = Decimal(value)
        except InvalidOperation as exc:
            raise ValueError(f"«{field.label}» debe ser un porcentaje numérico.") from exc
        if not result.is_finite() or result < 0 or result > 100:
            raise ValueError(f"«{field.label}» debe estar entre 0 y 100.")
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
    if field.kind in {"client", "service", "tariff", "package"}:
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
        self.role = str(employee["nombre_rol"]).strip().upper()
        self.permissions = ROLE_PERMISSIONS.get(self.role, {})
        if not self.permissions:
            raise ValueError(f"El rol «{self.role}» no tiene permisos configurados.")
        self.on_logout = on_logout
        self.current_module = "clientes"
        self.tree: ttk.Treeview | None = None
        self.records_by_id: dict[int, Row] = {}
        self.all_rows: list[Row] = []
        self.search_var: tk.StringVar | None = None
        self.record_filter_var: tk.StringVar | None = None
        self.registration_start_var: tk.StringVar | None = None
        self.registration_end_var: tk.StringVar | None = None
        self.capacity_min_var: tk.StringVar | None = None
        self.capacity_max_var: tk.StringVar | None = None
        self.destination_filter_var: tk.StringVar | None = None
        self.price_sort_var: tk.StringVar | None = None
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
                text="Desactivar",
                style="Danger.TButton",
                command=self._delete_record,
            ).pack(side="left", padx=(9, 0))
        ttk.Button(actions, text="Actualizar", style="Secondary.TButton", command=self._refresh).pack(side="right")

        self.table_frame = ttk.Frame(content, style="Panel.TFrame", padding=1)
        self.table_frame.pack(fill="both", expand=True)
        self.status = tk.StringVar(value="Listo")
        ttk.Label(content, textvariable=self.status, style="Status.TLabel").pack(anchor="w", pady=(9, 0))

    def _can(self, action: str, module: str | None = None) -> bool:
        module_key = module or self.current_module
        if (
            self.role == "AGENTE"
            and module_key in {"servicios", "tarifas"}
            and action in {"create", "edit", "delete"}
        ):
            return False
        return action in self.permissions.get(module_key, ())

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

        filters = ttk.Frame(self.table_frame, style="App.TFrame", padding=(10, 9))
        filters.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Label(filters, text="Buscar", background=BACKGROUND, foreground=TEXT).grid(
            row=0, column=0, sticky="w", padx=(0, 7)
        )
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(
            filters,
            textvariable=self.search_var,
            width=34,
            font=("Segoe UI", 10),
        )
        search_entry.grid(row=0, column=1, sticky="ew", padx=(0, 16))

        column_keys = {column.key for column in spec.columns}
        if "activo" in column_keys or "activa" in column_keys:
            filter_options = ("Todos", "Activos", "Inactivos")
        elif self.current_module == "reservas":
            filter_options = (
                "Todos",
                "CONFIRMADA",
                "POR CONFIRMAR",
                "CANCELADA",
                "FINALIZADA",
            )
        else:
            filter_options = ("Todos",)
        self.record_filter_var = tk.StringVar(value="Todos")
        ttk.Label(filters, text="Ver", background=BACKGROUND, foreground=TEXT).grid(
            row=0, column=2, sticky="w", padx=(0, 7)
        )
        status_filter = ttk.Combobox(
            filters,
            textvariable=self.record_filter_var,
            values=filter_options,
            state="readonly",
            width=16,
        )
        status_filter.grid(row=0, column=3, sticky="w", padx=(0, 16))
        status_filter.bind("<<ComboboxSelected>>", lambda _event: self._apply_filters())

        self.registration_start_var = None
        self.registration_end_var = None
        self.capacity_min_var = None
        self.capacity_max_var = None
        self.destination_filter_var = None
        self.price_sort_var = None
        if self.current_module == "tarifas":
            self.price_sort_var = tk.StringVar(value="Sin ordenar")
            ttk.Label(filters, text="Precio", background=BACKGROUND, foreground=TEXT).grid(
                row=0, column=4, sticky="w", padx=(0, 6)
            )
            price_sort = ttk.Combobox(
                filters,
                textvariable=self.price_sort_var,
                values=("Sin ordenar", "Mayor a menor", "Menor a mayor"),
                state="readonly",
                width=16,
            )
            price_sort.grid(row=0, column=5, sticky="w")
            price_sort.bind("<<ComboboxSelected>>", lambda _event: self._apply_filters())

        details = ttk.Frame(self.table_frame, style="App.TFrame", padding=(10, 0, 10, 8))
        details.grid(row=1, column=0, columnspan=2, sticky="ew")
        detail_column = 0
        if self.current_module == "servicios":
            self.capacity_min_var = tk.StringVar()
            self.capacity_max_var = tk.StringVar()
            ttk.Label(details, text="Cupos desde", background=BACKGROUND).grid(
                row=0, column=detail_column, sticky="w", padx=(0, 5)
            )
            detail_column += 1
            min_capacity = ttk.Entry(details, textvariable=self.capacity_min_var, width=8)
            min_capacity.grid(row=0, column=detail_column, sticky="w", padx=(0, 12))
            detail_column += 1
            ttk.Label(details, text="hasta", background=BACKGROUND).grid(
                row=0, column=detail_column, sticky="w", padx=(0, 5)
            )
            detail_column += 1
            max_capacity = ttk.Entry(details, textvariable=self.capacity_max_var, width=8)
            max_capacity.grid(row=0, column=detail_column, sticky="w", padx=(0, 14))
            detail_column += 1
            ttk.Label(details, text="Destino", background=BACKGROUND).grid(
                row=0, column=detail_column, sticky="w", padx=(0, 5)
            )
            detail_column += 1
            try:
                destination_names = tuple(
                    str(row["nombre"])
                    for row in crud_destinos.listar_destinos(self.connection)
                    if bool(row["activo"])
                )
            except Error:
                destination_names = ()
            self.destination_filter_var = tk.StringVar(value="Todos")
            destination_filter = ttk.Combobox(
                details,
                textvariable=self.destination_filter_var,
                values=("Todos", *destination_names),
                state="readonly",
                width=18,
            )
            destination_filter.grid(row=0, column=detail_column, sticky="w", padx=(0, 14))
            destination_filter.bind(
                "<<ComboboxSelected>>", lambda _event: self._apply_filters()
            )
            detail_column += 1

        if self.current_module in {"clientes", "servicios"}:
            start_label, end_label = (
                ("Fecha desde", "hasta")
                if self.current_module == "clientes"
                else ("Disponible desde", "hasta")
            )
            ttk.Label(details, text=start_label, background=BACKGROUND).grid(
                row=0, column=detail_column, sticky="w", padx=(0, 5)
            )
            detail_column += 1
            self.registration_start_var = tk.StringVar()
            start_entry = ttk.Entry(
                details, textvariable=self.registration_start_var, width=12
            )
            start_entry.grid(row=0, column=detail_column, sticky="w", padx=(0, 9))
            detail_column += 1
            ttk.Label(details, text=end_label, background=BACKGROUND).grid(
                row=0, column=detail_column, sticky="w", padx=(0, 5)
            )
            detail_column += 1
            self.registration_end_var = tk.StringVar()
            end_entry = ttk.Entry(
                details, textvariable=self.registration_end_var, width=12
            )
            end_entry.grid(row=0, column=detail_column, sticky="w", padx=(0, 8))
            detail_column += 1
            ttk.Label(
                details,
                text=(
                    "Inscripción o baja · dd-mm-aaaa / dd/mm/aaaa"
                    if self.current_module == "clientes"
                    else "dd-mm-aaaa / dd/mm/aaaa"
                ),
                background=BACKGROUND,
                foreground=MUTED,
            ).grid(row=0, column=detail_column, sticky="w")
            detail_column += 1
            ttk.Button(
                details,
                text="Aplicar",
                style="Secondary.TButton",
                command=self._apply_filters,
            ).grid(row=0, column=detail_column, padx=(10, 5))
            detail_column += 1

            def clear_date_filters() -> None:
                self.registration_start_var.set("")
                self.registration_end_var.set("")
                self._apply_filters()

            ttk.Button(
                details,
                text="Limpiar",
                style="Secondary.TButton",
                command=clear_date_filters,
            ).grid(row=0, column=detail_column)
            if self.current_module == "servicios":
                self.registration_start_var.trace_add(
                    "write", lambda *_args: self._apply_filters()
                )
                self.registration_end_var.trace_add(
                    "write", lambda *_args: self._apply_filters()
                )
        self.capacity_min_var.trace_add(
            "write", lambda *_args: self._apply_filters()
        ) if self.capacity_min_var else None
        self.capacity_max_var.trace_add(
            "write", lambda *_args: self._apply_filters()
        ) if self.capacity_max_var else None

        self.search_var.trace_add("write", lambda *_args: self._apply_filters())
        filters.columnconfigure(1, weight=1)
        search_entry.focus_set()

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
        tree.grid(row=2, column=0, sticky="nsew")
        vertical.grid(row=2, column=1, sticky="ns")
        horizontal.grid(row=3, column=0, sticky="ew")
        self.table_frame.rowconfigure(2, weight=1)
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

        self.all_rows = rows
        self._apply_filters()

    @staticmethod
    def _normalize_search(value: object) -> str:
        decomposed = unicodedata.normalize("NFKD", str(value or ""))
        return "".join(char for char in decomposed if not unicodedata.combining(char)).casefold()

    @staticmethod
    def _parse_filter_date(value: str) -> date | None:
        value = value.strip()
        if not value:
            return None
        for date_format in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(value, date_format).date()
            except ValueError:
                continue
        raise ValueError("Formato de fecha inválido")

    def _apply_filters(self) -> None:
        if self.tree is None or self.search_var is None or self.record_filter_var is None:
            return
        spec = MODULES[self.current_module]
        search = self._normalize_search(self.search_var.get().strip())
        selected_filter = self.record_filter_var.get()
        start_date: date | None = None
        end_date: date | None = None
        filter_error: str | None = None
        if self.current_module == "clientes":
            try:
                start_raw = (self.registration_start_var.get() if self.registration_start_var else "").strip()
                end_raw = (self.registration_end_var.get() if self.registration_end_var else "").strip()
                start_date = self._parse_filter_date(start_raw)
                end_date = self._parse_filter_date(end_raw)
            except ValueError:
                filter_error = "Usa dd-mm-aaaa, dd/mm/aaaa o aaaa-mm-dd para filtrar por inscripción"
                start_date = end_date = None
                invalid_date = True
            else:
                invalid_date = False
            if start_date and end_date and start_date > end_date:
                filter_error = "La fecha inicial no puede ser posterior a la fecha final"
                invalid_date = True
            if invalid_date:
                self.status.set(filter_error or "Revisa las fechas ingresadas")
                return
            else:
                filtered_rows = self._filtered_rows(
                    spec, search, selected_filter, start_date, end_date
                )
        elif self.current_module == "servicios":
            try:
                start_raw = (self.registration_start_var.get() if self.registration_start_var else "").strip()
                end_raw = (self.registration_end_var.get() if self.registration_end_var else "").strip()
                start_date = self._parse_filter_date(start_raw)
                end_date = self._parse_filter_date(end_raw)
                invalid_date = bool(start_date and end_date and start_date > end_date)
                if invalid_date:
                    filter_error = "La fecha inicial no puede ser posterior a la fecha final"
            except ValueError:
                filter_error = "Usa dd-mm-aaaa, dd/mm/aaaa o aaaa-mm-dd para filtrar por disponibilidad"
                invalid_date = True
            if invalid_date:
                filtered_rows = []
            else:
                filtered_rows = self._filtered_rows(
                    spec, search, selected_filter, start_date, end_date
                )
        else:
            filtered_rows = self._filtered_rows(spec, search, selected_filter, None, None)

        self.records_by_id.clear()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for row in filtered_rows:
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
        self.status.set(
            filter_error or f"{len(filtered_rows)} de {len(self.all_rows)} registro(s)"
        )

    def _filtered_rows(
        self,
        spec: ModuleSpec,
        search: str,
        selected_filter: str,
        start_date: date | None,
        end_date: date | None,
    ) -> list[Row]:
        filtered: list[Row] = []
        search_keys = {
            "tarifas": ("codigo", "temporada"),
            "servicios": ("codigo", "nombre"),
        }.get(self.current_module, tuple(column.key for column in spec.columns))
        for row in self.all_rows:
            if search:
                searchable = " ".join(
                    self._normalize_search(row.get(key, "")) for key in search_keys
                )
                if search not in searchable:
                    continue
            active_key = "activo" if "activo" in row else "activa" if "activa" in row else None
            if selected_filter == "Activos" and active_key and not bool(row.get(active_key)):
                continue
            if selected_filter == "Inactivos" and active_key and bool(row.get(active_key)):
                continue
            if self.current_module == "reservas" and selected_filter != "Todos":
                if str(row.get("estado", "")).upper() != selected_filter:
                    continue
            if start_date or end_date:
                if self.current_module == "servicios":
                    available_start = row.get("fecha_inicio_disponibilidad")
                    available_end = row.get("fecha_fin_disponibilidad")
                    if isinstance(available_start, datetime):
                        available_start = available_start.date()
                    if isinstance(available_end, datetime):
                        available_end = available_end.date()
                    if not isinstance(available_start, date) or not isinstance(available_end, date):
                        continue
                    if start_date and available_end < start_date:
                        continue
                    if end_date and available_start > end_date:
                        continue
                else:
                    client_dates = (
                        row.get("fecha_inscripcion"),
                        row.get("fecha_baja"),
                    )
                    comparable_dates = [
                        value.date() if isinstance(value, datetime) else value
                        for value in client_dates
                        if isinstance(value, (datetime, date))
                    ]
                    if not any(
                        (start_date is None or client_date >= start_date)
                        and (end_date is None or client_date <= end_date)
                        for client_date in comparable_dates
                    ):
                        continue
            if self.current_module == "servicios":
                try:
                    capacity = int(row.get("capacidad_maxima", 0))
                    minimum = int(self.capacity_min_var.get()) if self.capacity_min_var and self.capacity_min_var.get().strip() else None
                    maximum = int(self.capacity_max_var.get()) if self.capacity_max_var and self.capacity_max_var.get().strip() else None
                except ValueError:
                    continue
                if minimum is not None and capacity < minimum:
                    continue
                if maximum is not None and capacity > maximum:
                    continue
                destination = self.destination_filter_var.get() if self.destination_filter_var else "Todos"
                if destination != "Todos" and f"{destination} (" not in str(row.get("destinos", "")):
                    continue
            filtered.append(row)
        if self.current_module == "tarifas" and self.price_sort_var:
            direction = self.price_sort_var.get()
            if direction in {"Mayor a menor", "Menor a mayor"}:
                filtered.sort(
                    key=lambda row: Decimal(str(row.get("precio_por_dia") or 0)),
                    reverse=direction == "Mayor a menor",
                )
        return filtered

    @staticmethod
    def _display_value(value: object, is_boolean: bool = False) -> str:
        if value is None:
            return "—"
        if is_boolean:
            return "Sí" if bool(value) else "No"
        if isinstance(value, bool):
            return "Sí" if value else "No"
        if isinstance(value, datetime):
            return value.strftime("%d-%m-%Y %H:%M")
        if isinstance(value, date):
            return value.strftime("%d-%m-%Y")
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
        if self.current_module == "reservas" and record.get("estado") == "FINALIZADA":
            messagebox.showinfo(
                "Reserva finalizada",
                "Una reserva finalizada no se puede editar.",
                parent=self.root,
            )
            return
        self._open_form(record)

    def _delete_record(self) -> None:
        if not self._can("delete"):
            return
        record = self._selected_record()
        if record is None:
            messagebox.showinfo("Desactivar registro", "Selecciona un registro de la tabla.", parent=self.root)
            return
        if self.current_module == "reservas" and record.get("estado") == "FINALIZADA":
            messagebox.showinfo(
                "Reserva finalizada",
                "Una reserva finalizada no se puede anular.",
                parent=self.root,
            )
            return
        spec = MODULES[self.current_module]
        record_id = int(record[spec.id_field])
        if not messagebox.askyesno(
            "Confirmar desactivacion",
            f"Desactivar este registro de {spec.title.lower()}? Se conservaran todos sus datos.",
            parent=self.root,
        ):
            return
        try:
            spec.delete_row(self.connection, record_id)
        except (Error, LookupError, ValueError) as exc:
            messagebox.showerror("No se pudo desactivar", str(exc), parent=self.root)
            return
        self.status.set("Registro desactivado; sus datos se conservaron")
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
        service_discount_by_id: dict[int, Decimal] = {}
        service_rows_by_id: dict[int, Row] = {}
        package_rows_by_id: dict[int, Row] = {}
        package_services_by_id: dict[int, list[Row]] = {}
        destinos_por_servicio: dict[int, list[Row]] = {}
        destinos_en_servicio: dict[int, dict[str, object]] = {}
        servicios_en_paquete: dict[int, Decimal] = {}
        servicios_disponibles: list[Row] = []
        destino_ids_by_label: dict[str, int] = {}
        destino_labels_by_id: dict[int, str] = {}
        destination_rows: list[Row] = []
        cupos_por_fecha: dict[date, int] = {}
        if self.current_module == "servicios" and record is not None:
            try:
                cupos_por_fecha = crud_servicios.listar_cupos_por_fecha(
                    self.connection, int(record["id_servicio"])
                )
            except Error as exc:
                messagebox.showerror(
                    "No se pudieron cargar los cupos por fecha",
                    str(exc),
                    parent=self.root,
                )
                return
        if any(field.kind == "role" for field in spec.fields):
            try:
                roles = [
                    role
                    for role in crud_roles.listar_roles(self.connection)
                    if str(role["nombre_rol"]) in ROLE_PERMISSIONS
                    and (bool(role["activo"]) or (record is not None and int(role["id_rol"]) == int(record.get("id_rol", -1))))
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
                packages = crud_paquetes.listar_paquetes(self.connection)
                tariffs = crud_tarifas.listar_tarifas(self.connection)
                packages = [
                    package for package in packages
                    if bool(package["activo"])
                    or (
                        record is not None
                        and record.get("id_paquete") is not None
                        and int(package["id_paquete"]) == int(record["id_paquete"])
                    )
                ]
                package_rows_by_id = {
                    int(package["id_paquete"]): package for package in packages
                }
                package_services_by_id = {
                    int(package["id_paquete"]): crud_paquetes.listar_servicios_paquete(
                        self.connection, int(package["id_paquete"])
                    )
                    for package in packages
                }
                destinos_por_servicio = {
                    int(service["id_servicio"]): crud_servicios.listar_destinos_servicio(
                        self.connection, int(service["id_servicio"])
                    )
                    for service in services
                }
            except Error as exc:
                messagebox.showerror(
                    "No se pudieron cargar las reservas",
                    str(exc),
                    parent=self.root,
                )
                return

            client_ids_by_label = {
                str(row["documento"]): int(row["id_cliente"]) for row in clients
                if bool(row["activo"]) or (record is not None and int(row["id_cliente"]) == int(record.get("id_cliente", -1)))
            }
            service_ids_by_label = {
                (
                    f"{row['nombre']} - {row['horario']} "
                    f"[{', '.join('{} ({} cupos)'.format(d['nombre'], d['cupos_maximos']) for d in destinos_por_servicio.get(int(row['id_servicio']), [])) or 'Sin destinos'}] "
                    f"({row['fecha_inicio_disponibilidad']:%d-%m-%Y} a "
                    f"{row['fecha_fin_disponibilidad']:%d-%m-%Y}; "
                    f"{row['capacidad_maxima']} cupos/día)"
                ): int(
                    row["id_servicio"]
                )
                for row in services
                if bool(row["activo"])
                or (
                    record is not None
                    and int(row["id_servicio"]) == int(record.get("id_servicio", -1))
                )
            }
            service_rows_by_id = {
                int(row["id_servicio"]): row for row in services
            }
            package_ids_by_label = {
                f"{row['nombre']} · {row['total_diario_con_descuento']} CLP/día": int(
                    row["id_paquete"]
                )
                for row in packages
            }
            tariff_ids_by_label = {
                f"{row['temporada']} - {row['precio_por_dia']} por dia": int(
                    row["id_tarifa"]
                )
                for row in tariffs
                if bool(row["activa"])
            }
            option_ids_by_kind = {
                "client": client_ids_by_label,
                "service": service_ids_by_label,
                "package": package_ids_by_label,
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
                "package": {
                    option_id: label
                    for label, option_id in package_ids_by_label.items()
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
            service_discount_by_id = {
                int(row["id_servicio"]): Decimal(str(row.get("descuento_porcentaje") or 0))
                for row in services
            }

        if self.current_module == "servicios":
            try:
                tariffs = crud_tarifas.listar_tarifas(self.connection)
                tariff_rows_by_id = {int(row["id_tarifa"]): row for row in tariffs}
                destination_rows = crud_destinos.listar_destinos(self.connection)
                if record is not None:
                    destinos_en_servicio = {
                        int(row["id_destino"]): {
                            "fecha_inicio": row["fecha_inicio"],
                            "fecha_fin": row["fecha_fin"],
                            "cupos_maximos": int(row["cupos_maximos"]),
                            "costo_diario_por_persona": Decimal(
                                str(row["costo_diario_por_persona"])
                            ),
                        }
                        for row in crud_servicios.listar_destinos_servicio(
                            self.connection, int(record["id_servicio"])
                        )
                    }
            except Error as exc:
                messagebox.showerror(
                    "No se pudieron cargar las tarifas",
                    str(exc),
                    parent=self.root,
                )
                return

            for row in destination_rows:
                label = str(row["nombre"])
                if label in destino_ids_by_label:
                    label = f"{label} · {row['codigo'][:8]}"
                destino_ids_by_label[label] = int(row["id_destino"])
                destino_labels_by_id[int(row["id_destino"])] = label
            if record is not None:
                destinos_por_servicio[int(record["id_servicio"])] = crud_servicios.listar_destinos_servicio(
                    self.connection, int(record["id_servicio"])
                )
            tariff_ids_by_label = {
                f"{row['temporada']} - {row['precio_por_dia']} por dia": int(
                    row["id_tarifa"]
                )
                for row in tariffs
                if bool(row["activa"])
            }
            option_ids_by_kind["tariff"] = tariff_ids_by_label
            option_labels_by_kind["tariff"] = {
                option_id: label
                for label, option_id in tariff_ids_by_label.items()
            }

        if self.current_module == "paquetes":
            try:
                servicios_disponibles = crud_servicios.listar_servicios(self.connection)
                if record is not None:
                    servicios_en_paquete = {
                        int(row["id_servicio"]): Decimal(
                            str(row["descuento_porcentaje"] or 0)
                        )
                        for row in crud_paquetes.listar_servicios_paquete(
                            self.connection, int(record["id_paquete"])
                        )
                    }
                servicios_disponibles = [
                    row for row in servicios_disponibles
                    if bool(row["activo"])
                    or int(row["id_servicio"]) in servicios_en_paquete
                ]
            except Error as exc:
                messagebox.showerror(
                    "No se pudieron cargar los servicios del paquete",
                    str(exc),
                    parent=self.root,
                )
                return


        dialog = tk.Toplevel(self.root)
        dialog.title(f"{'Editar' if record else 'Nuevo'} · {spec.title}")
        wide_form = self.current_module in {"reservas", "servicios"}
        dialog.geometry("900x820" if wide_form else "620x760")
        dialog.minsize(840 if wide_form else 560, 620)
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
        cupos_reservados_por_fecha: dict[date, int] = {}
        cupos_por_fecha_fijados: set[date] = set()
        if self.current_module == "reservas" and record is not None:
            try:
                cupos_reservados_por_fecha = crud_reservas.obtener_cupos_reservados_por_fecha(
                    self.connection, int(record["id_reserva"])
                )
            except Error as exc:
                messagebox.showerror(
                    "No se pudieron cargar los cupos de la reserva",
                    str(exc),
                    parent=self.root,
                )
                return
            cupos_por_fecha_fijados.update(cupos_reservados_por_fecha)

        def add_reservation_day() -> None:
            try:
                end_raw = variables["fecha_fin"].get().strip()
                end_date = (
                    datetime.strptime(end_raw, "%d-%m-%Y").date()
                    if end_raw
                    else datetime.strptime(
                        variables["fecha_inicio"].get(), "%d-%m-%Y"
                    ).date()
                )
            except ValueError:
                messagebox.showerror(
                    "Fecha inválida",
                    "Ingresa primero una fecha de término válida.",
                    parent=dialog,
                )
                return
            service_label = variables["id_servicio"].get()
            service_id = option_ids_by_kind.get("service", {}).get(service_label)
            if service_id is None:
                messagebox.showinfo(
                    "Selecciona un servicio",
                    "Selecciona un servicio antes de agregar días para poder revisar sus cupos.",
                    parent=dialog,
                )
                return
            added_date = end_date + timedelta(days=1)
            capacity: int | None = None
            if service_id is not None and service_id in service_rows_by_id:
                service_end = service_rows_by_id[service_id][
                    "fecha_fin_disponibilidad"
                ]
                if added_date > service_end:
                    messagebox.showinfo(
                        "Fin del rango del servicio",
                        f"El servicio termina el {service_end:%d-%m-%Y}; "
                        "no puedes agregar un día fuera de ese rango.",
                        parent=dialog,
                    )
                    return
                capacity = int(service_rows_by_id[service_id]["capacidad_maxima"])
            if service_id is not None:
                try:
                    available = int(
                        crud_reservas.obtener_disponibilidad_por_fecha(
                            self.connection,
                            service_id,
                            added_date,
                            added_date,
                            int(record["id_reserva"]) if record is not None else None,
                            validar_paquete=False,
                        )[0]["cupos_disponibles"]
                    )
                except (Error, LookupError, ValueError) as exc:
                    messagebox.showerror("No se pudo consultar el día", str(exc), parent=dialog)
                    return
                max_cupos = (
                    available
                    if variables["estado"].get() == "CONFIRMADA"
                    else capacity
                )
                if max_cupos is None or max_cupos < 1:
                    messagebox.showinfo(
                        "Sin cupos disponibles",
                        f"No quedan cupos para el {added_date:%d-%m-%Y}.",
                        parent=dialog,
                    )
                    return
                try:
                    default_cupos = max(
                        1, min(int(variables["cantidad_cupos"].get()), max_cupos)
                    )
                except ValueError:
                    default_cupos = 1
                selected_cupos = simpledialog.askinteger(
                    "Cupos para el día",
                    f"¿Cuántos cupos reservas para el {added_date:%d-%m-%Y}?\n"
                    f"Disponibles: {available}",
                    parent=dialog,
                    minvalue=1,
                    maxvalue=max_cupos,
                    initialvalue=default_cupos,
                )
                if selected_cupos is None:
                    return
                cupos_reservados_por_fecha[added_date] = selected_cupos
                cupos_por_fecha_fijados.add(added_date)
            variables["fecha_fin"].set(
                added_date.strftime("%d-%m-%Y")
            )

        row_index = 1
        for field in spec.fields:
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
            elif field.kind in {"client", "service", "tariff", "package"}:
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
                widget = ttk.Combobox(form, textvariable=variable, values=("Sí", "No"), state="readonly", width=42)
            elif field.kind == "choice":
                choices = field.choices
                if self.current_module == "reservas" and field.key == "estado" and record is None:
                    choices = tuple(choice for choice in field.choices if choice != "FINALIZADA")
                widget = ttk.Combobox(
                    form,
                    textvariable=variable,
                    values=choices,
                    state="readonly",
                    width=42,
                )
            elif field.kind == "role":
                widget = ttk.Combobox(
                    form,
                    textvariable=variable,
                    values=tuple(role_ids_by_name),
                    state="readonly",
                    width=42,
                )
            elif field.kind == "client":
                widget = ttk.Entry(
                    form,
                    textvariable=variable,
                    width=42,
                    font=("Segoe UI", 10),
                )
            elif field.kind == "tariff":
                if self.current_module == "servicios":
                    widget = ttk.Combobox(
                        form,
                        textvariable=variable,
                        values=tuple(option_ids_by_kind[field.kind]),
                        state="readonly",
                        width=42,
                    )
                else:
                    widget = ttk.Entry(
                        form,
                        textvariable=variable,
                        state="readonly",
                        font=("Segoe UI", 10),
                    )
            elif field.kind in {"service", "package"}:
                widget = ttk.Combobox(
                    form,
                    textvariable=variable,
                    values=tuple(option_ids_by_kind[field.kind]),
                    state="readonly",
                    width=42,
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
                    width=42,
                    font=("Segoe UI", 10),
                )
            else:
                widget = ttk.Entry(
                    form,
                    textvariable=variable,
                    width=42,
                    font=("Segoe UI", 10),
                )
            widget.grid(row=row_index, column=1, sticky="ew", pady=8)
            widgets[field.key] = widget
            if self.current_module == "reservas" and field.key == "fecha_fin":
                ttk.Button(
                    form,
                    text="+ Día",
                    style="Secondary.TButton",
                    command=add_reservation_day,
                ).grid(row=row_index, column=2, sticky="w", padx=(10, 0))
            if self.current_module == "reservas" and field.key == "cantidad_cupos":
                ttk.Label(
                    form,
                    textvariable=availability_var,
                    background=BACKGROUND,
                    foreground=MUTED,
                    font=("Segoe UI", 9),
                    wraplength=540,
                    justify="left",
                ).grid(row=row_index + 1, column=1, columnspan=2, sticky="w", pady=(0, 6))
                row_index += 1
            row_index += 1

        package_total_var: tk.StringVar | None = None
        if self.current_module == "servicios":
            ttk.Label(
                form,
                text="Total del pack con descuento (CLP/persona/día)",
                background=BACKGROUND,
                foreground=TEXT,
                font=("Segoe UI", 10, "bold"),
            ).grid(row=row_index, column=0, sticky="w", padx=(0, 18), pady=(10, 8))
            package_total_var = tk.StringVar(value="Selecciona una tarifa")
            ttk.Label(
                form,
                textvariable=package_total_var,
                background=BACKGROUND,
                foreground=SEA_DARK,
                font=("Segoe UI", 10, "bold"),
            ).grid(row=row_index, column=1, sticky="w", pady=(10, 8))
            row_index += 1

            def update_package_total(*_args: object) -> None:
                tariff_id = option_ids_by_kind.get("tariff", {}).get(
                    variables["id_tarifa"].get()
                )
                if tariff_id is None or tariff_id not in tariff_rows_by_id:
                    package_total_var.set("Selecciona una tarifa")
                    return
                try:
                    discount = Decimal(
                        variables["descuento_porcentaje"].get().strip() or "0"
                    )
                    price = Decimal(
                        str(tariff_rows_by_id[tariff_id]["precio_por_dia"])
                    )
                    destination_count = len(destinos_en_servicio)
                    undiscounted_total = price * max(destination_count, 1)
                    total = crud_reservas.aplicar_descuento_paquete(
                        undiscounted_total, discount, destination_count
                    )
                    formatted_total = (
                        f"{total:,.2f}"
                        .replace(",", "_")
                        .replace(".", ",")
                        .replace("_", ".")
                    )
                    package_total_var.set(
                        f"$ {formatted_total} CLP/persona/día"
                    )
                except (InvalidOperation, ValueError):
                    package_total_var.set("Revisa el porcentaje ingresado")

            variables["id_tarifa"].trace_add("write", update_package_total)
            variables["descuento_porcentaje"].trace_add("write", update_package_total)
            update_package_total()

        def open_capacity_editor() -> None:
            try:
                start_date = datetime.strptime(
                    variables["fecha_inicio_disponibilidad"].get(), "%d-%m-%Y"
                ).date()
                end_date = datetime.strptime(
                    variables["fecha_fin_disponibilidad"].get(), "%d-%m-%Y"
                ).date()
                base_capacity = int(variables["capacidad_maxima"].get())
            except ValueError:
                messagebox.showerror(
                    "Datos incompletos",
                    "Ingresa un rango de fechas y una capacidad máxima válidos.",
                    parent=dialog,
                )
                return
            if end_date < start_date:
                messagebox.showerror(
                    "Rango inválido",
                    "La fecha final no puede ser anterior a la fecha inicial.",
                    parent=dialog,
                )
                return

            editor = tk.Toplevel(dialog)
            editor.title("Cupos por fecha")
            editor.geometry("420x600")
            editor.transient(dialog)
            editor.grab_set()
            ttk.Label(
                editor,
                text="Define la capacidad de cada día",
                style="PageTitle.TLabel",
                padding=(16, 14),
            ).pack(anchor="w")
            body = ttk.Frame(editor, padding=(16, 0, 8, 8))
            body.pack(fill="both", expand=True)
            canvas = tk.Canvas(body, highlightthickness=0, background=PANEL)
            scrollbar = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
            rows_frame = ttk.Frame(canvas, style="App.TFrame")
            canvas_window = canvas.create_window(
                (0, 0), window=rows_frame, anchor="nw"
            )
            rows_frame.bind(
                "<Configure>",
                lambda _event: canvas.configure(scrollregion=canvas.bbox("all")),
            )
            canvas.bind(
                "<Configure>",
                lambda event: canvas.itemconfigure(canvas_window, width=event.width),
            )
            canvas.configure(yscrollcommand=scrollbar.set)
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")

            capacity_variables: dict[date, tk.StringVar] = {}
            current_date = start_date
            row_index = 0
            while current_date <= end_date:
                ttk.Label(
                    rows_frame,
                    text=current_date.strftime("%d-%m-%Y"),
                    background=BACKGROUND,
                    foreground=TEXT,
                ).grid(row=row_index, column=0, sticky="w", padx=8, pady=4)
                value = cupos_por_fecha.get(current_date, base_capacity)
                variable = tk.StringVar(value=str(value))
                ttk.Spinbox(
                    rows_frame,
                    from_=0,
                    to=base_capacity,
                    textvariable=variable,
                    width=10,
                ).grid(row=row_index, column=1, sticky="e", padx=8, pady=4)
                capacity_variables[current_date] = variable
                current_date += timedelta(days=1)
                row_index += 1

            def save_capacities() -> None:
                new_values: dict[date, int] = {}
                try:
                    for capacity_date, variable in capacity_variables.items():
                        value = int(variable.get())
                        if value < 0 or value > base_capacity:
                            raise ValueError
                        new_values[capacity_date] = value
                except ValueError:
                    messagebox.showerror(
                        "Cupos inválidos",
                        f"Usa números entre 0 y {base_capacity}.",
                        parent=editor,
                    )
                    return
                cupos_por_fecha.clear()
                cupos_por_fecha.update(new_values)
                editor.destroy()

            ttk.Button(
                editor,
                text="Guardar cupos",
                style="Primary.TButton",
                command=save_capacities,
            ).pack(anchor="e", padx=16, pady=12)

        def open_destinations_editor() -> None:
            try:
                service_start = datetime.strptime(
                    variables["fecha_inicio_disponibilidad"].get(), "%d-%m-%Y"
                ).date()
                service_end = datetime.strptime(
                    variables["fecha_fin_disponibilidad"].get(), "%d-%m-%Y"
                ).date()
                service_capacity = int(variables["capacidad_maxima"].get())
            except ValueError:
                messagebox.showerror(
                    "Fechas incompletas",
                    "Define primero el rango de fechas del servicio.",
                    parent=dialog,
                )
                return

            editor = tk.Toplevel(dialog)
            editor.title("Destinos del paquete")
            editor.geometry("760x620")
            editor.transient(dialog)
            editor.grab_set()
            body = ttk.Frame(editor, padding=18, style="App.TFrame")
            body.pack(fill="both", expand=True)
            tree = ttk.Treeview(
                body,
                columns=("inicio", "termino", "cupos", "costo"),
                show="tree headings",
                height=10,
            )
            tree.heading("#0", text="Destino")
            tree.heading("inicio", text="Desde")
            tree.heading("termino", text="Hasta")
            tree.heading("cupos", text="Cupos/día")
            tree.heading("costo", text="Tarifa/persona/día")
            tree.column("#0", width=240)
            tree.column("inicio", width=115, anchor="center")
            tree.column("termino", width=115, anchor="center")
            tree.column("cupos", width=100, anchor="center")
            tree.column("costo", width=170, anchor="e")
            tree.pack(fill="both", expand=True, pady=(0, 14))

            controls = ttk.Frame(body, style="App.TFrame")
            controls.pack(fill="x")
            ttk.Label(controls, text="Destino", background=BACKGROUND).grid(row=0, column=0, sticky="w")
            destino_var = tk.StringVar()
            active_destination_labels = [
                destino_labels_by_id[int(row["id_destino"])]
                for row in destination_rows
                if bool(row["activo"])
            ]
            destino_combo = ttk.Combobox(
                controls,
                textvariable=destino_var,
                values=active_destination_labels,
                state="readonly",
                width=38,
            )
            destino_combo.grid(row=0, column=1, columnspan=2, sticky="ew", pady=4)
            reload_button = ttk.Button(
                controls, text="Recargar destinos", style="Secondary.TButton"
            )
            reload_button.grid(row=0, column=3, sticky="e", padx=(8, 0))
            cupos_var = tk.StringVar(value=str(service_capacity))
            inicio_var = tk.StringVar(value=service_start.strftime("%d-%m-%Y"))
            termino_var = tk.StringVar(value=service_end.strftime("%d-%m-%Y"))
            def selected_tariff_price() -> Decimal:
                tariff_id = option_ids_by_kind.get("tariff", {}).get(
                    variables["id_tarifa"].get()
                )
                if tariff_id is None:
                    raise ValueError("Selecciona una tarifa para mostrar el costo por persona.")
                return Decimal(str(tariff_rows_by_id[tariff_id]["precio_por_dia"]))

            costo_var = tk.StringVar(value=f"{selected_tariff_price():.2f}")
            for col, (label, variable) in enumerate(
                (("Desde", inicio_var), ("Hasta", termino_var), ("Cupos por día", cupos_var), ("Tarifa por persona/día", costo_var))
            ):
                ttk.Label(controls, text=label, background=BACKGROUND).grid(
                    row=1, column=col, sticky="w", padx=(0, 8), pady=(10, 2)
                )
                if variable is cupos_var:
                    ttk.Spinbox(
                        controls,
                        from_=1,
                        to=service_capacity,
                        textvariable=variable,
                        width=12,
                    ).grid(row=2, column=col, sticky="ew", padx=(0, 8))
                elif variable is costo_var:
                    ttk.Entry(
                        controls,
                        textvariable=variable,
                        width=20,
                        state="readonly",
                    ).grid(row=2, column=col, sticky="ew", padx=(0, 8))
                else:
                    ttk.Entry(controls, textvariable=variable, width=20).grid(
                        row=2, column=col, sticky="ew", padx=(0, 8)
                    )
            for col in range(4):
                controls.columnconfigure(col, weight=1)

            def refresh_tree() -> None:
                tree.delete(*tree.get_children())
                for destination_id, details in destinos_en_servicio.items():
                    if destination_id not in destino_labels_by_id:
                        continue
                    tree.insert(
                        "",
                        "end",
                        iid=str(destination_id),
                        text=destino_labels_by_id[destination_id],
                        values=(
                            details["fecha_inicio"].strftime("%d-%m-%Y"),
                            details["fecha_fin"].strftime("%d-%m-%Y"),
                            details["cupos_maximos"],
                            f"{selected_tariff_price():.2f}",
                        ),
                    )

            def load_selected(_event: object = None) -> None:
                selected = tree.selection()
                if not selected:
                    return
                destination_id = int(selected[0])
                details = destinos_en_servicio[destination_id]
                destino_var.set(destino_labels_by_id[destination_id])
                inicio_var.set(details["fecha_inicio"].strftime("%d-%m-%Y"))
                termino_var.set(details["fecha_fin"].strftime("%d-%m-%Y"))
                cupos_var.set(str(details["cupos_maximos"]))
                costo_var.set(f"{selected_tariff_price():.2f}")

            tree.bind("<<TreeviewSelect>>", load_selected)

            def reload_destinations() -> None:
                try:
                    fresh_rows = crud_destinos.listar_destinos(self.connection)
                except Error as exc:
                    messagebox.showerror(
                        "No se pudieron recargar los destinos", str(exc), parent=editor
                    )
                    return
                destination_rows[:] = fresh_rows
                destino_ids_by_label.clear()
                destino_labels_by_id.clear()
                active_labels: list[str] = []
                for row in destination_rows:
                    label = str(row["nombre"])
                    if label in destino_ids_by_label:
                        label = f"{label} · {row['codigo'][:8]}"
                    destino_ids_by_label[label] = int(row["id_destino"])
                    destino_labels_by_id[int(row["id_destino"])] = label
                    if bool(row["activo"]):
                        active_labels.append(label)
                destino_combo.configure(values=active_labels)
                if destino_var.get() not in active_labels:
                    destino_var.set(active_labels[0] if active_labels else "")
                refresh_tree()

            reload_button.configure(command=reload_destinations)
            reload_destinations()

            def save_destination() -> None:
                destination_id = destino_ids_by_label.get(destino_var.get())
                if destination_id is None:
                    messagebox.showerror("Selecciona un destino", "Elige un destino habilitado.", parent=editor)
                    return
                try:
                    start = datetime.strptime(inicio_var.get().strip(), "%d-%m-%Y").date()
                    end = datetime.strptime(termino_var.get().strip(), "%d-%m-%Y").date()
                    cupos = int(cupos_var.get())
                    cost = selected_tariff_price()
                    if start < service_start or end > service_end or end < start:
                        raise ValueError("Las fechas deben estar dentro del rango del servicio.")
                    if cupos < 1 or cupos > service_capacity:
                        raise ValueError(
                            f"Los cupos por destino deben ser de 1 a {service_capacity}."
                        )
                except (ValueError, InvalidOperation) as exc:
                    messagebox.showerror("Datos del destino inválidos", str(exc), parent=editor)
                    return
                destinos_en_servicio[destination_id] = {
                    "fecha_inicio": start,
                    "fecha_fin": end,
                    "cupos_maximos": cupos,
                    "costo_diario_por_persona": cost,
                }
                update_package_total()
                refresh_tree()

            def remove_destination() -> None:
                selected = tree.selection()
                if not selected:
                    return
                destinos_en_servicio.pop(int(selected[0]), None)
                update_package_total()
                refresh_tree()

            buttons = ttk.Frame(body, style="App.TFrame")
            buttons.pack(fill="x", pady=(14, 0))
            ttk.Button(buttons, text="Agregar / actualizar", style="Primary.TButton", command=save_destination).pack(side="left")
            ttk.Button(buttons, text="Quitar del paquete", style="Secondary.TButton", command=remove_destination).pack(side="left", padx=8)
            ttk.Button(buttons, text="Listo", style="Secondary.TButton", command=editor.destroy).pack(side="right")
            refresh_tree()

        def open_package_services_editor() -> None:
            editor = tk.Toplevel(dialog)
            editor.title("Servicios del paquete")
            editor.geometry("760x560")
            editor.transient(dialog)
            editor.grab_set()
            body = ttk.Frame(editor, padding=16)
            body.pack(fill="both", expand=True)
            tree = ttk.Treeview(
                body,
                columns=("tarifa", "descuento"),
                show="tree headings",
                height=11,
            )
            tree.heading("#0", text="Servicio")
            tree.heading("tarifa", text="Tarifa diaria")
            tree.heading("descuento", text="Descuento del servicio (%)")
            tree.column("#0", width=330)
            tree.column("tarifa", width=150, anchor="e")
            tree.column("descuento", width=180, anchor="e")
            tree.pack(fill="both", expand=True, pady=(0, 14))

            labels_by_service: dict[int, str] = {}
            ids_by_label: dict[str, int] = {}
            for service in servicios_disponibles:
                service_id = int(service["id_servicio"])
                label = f"{service['nombre']} · {service['horario']}"
                if label in ids_by_label:
                    label = f"{label} · {service['codigo'][:8]}"
                labels_by_service[service_id] = label
                ids_by_label[label] = service_id

            controls = ttk.Frame(body)
            controls.pack(fill="x")
            ttk.Label(controls, text="Servicio").grid(row=0, column=0, sticky="w")
            service_var = tk.StringVar()
            service_combo = ttk.Combobox(
                controls,
                textvariable=service_var,
                values=tuple(
                    labels_by_service[service_id]
                    for service_id, row in (
                        (int(item["id_servicio"]), item)
                        for item in servicios_disponibles
                    )
                    if bool(row["activo"])
                ),
                state="readonly",
                width=54,
            )
            service_combo.grid(row=0, column=1, sticky="ew", padx=(8, 18))
            ttk.Label(controls, text="Descuento (%)").grid(row=0, column=2, sticky="w")
            item_discount_var = tk.StringVar(value="0")
            ttk.Spinbox(
                controls,
                from_=0,
                to=100,
                increment=0.5,
                textvariable=item_discount_var,
                width=10,
            ).grid(row=0, column=3, sticky="w", padx=(8, 0))
            controls.columnconfigure(1, weight=1)

            def refresh_package_services() -> None:
                tree.delete(*tree.get_children())
                for service_id, discount in servicios_en_paquete.items():
                    service = next(
                        (item for item in servicios_disponibles
                         if int(item["id_servicio"]) == service_id),
                        None,
                    )
                    if service is None:
                        continue
                    tree.insert(
                        "", "end", iid=str(service_id),
                        text=labels_by_service[service_id],
                        values=(service.get("tarifa", ""), f"{discount:.2f}"),
                    )

            def load_package_service(_event: object = None) -> None:
                selected = tree.selection()
                if selected:
                    service_id = int(selected[0])
                    service_var.set(labels_by_service[service_id])
                    item_discount_var.set(str(servicios_en_paquete[service_id]))

            tree.bind("<<TreeviewSelect>>", load_package_service)

            def add_package_service() -> None:
                service_id = ids_by_label.get(service_var.get())
                if service_id is None:
                    messagebox.showerror(
                        "Selecciona un servicio", "Elige un servicio activo.", parent=editor
                    )
                    return
                try:
                    discount = Decimal(item_discount_var.get().strip() or "0")
                    if not discount.is_finite() or not 0 <= discount <= 100:
                        raise ValueError
                except (InvalidOperation, ValueError):
                    messagebox.showerror(
                        "Descuento inválido", "Usa un porcentaje entre 0 y 100.", parent=editor
                    )
                    return
                servicios_en_paquete[service_id] = discount
                refresh_package_services()

            def remove_package_service() -> None:
                selected = tree.selection()
                if selected:
                    servicios_en_paquete.pop(int(selected[0]), None)
                    refresh_package_services()

            actions = ttk.Frame(body)
            actions.pack(fill="x", pady=(14, 0))
            ttk.Button(
                actions, text="Agregar / actualizar", style="Primary.TButton",
                command=add_package_service,
            ).pack(side="left")
            ttk.Button(
                actions, text="Quitar del paquete", style="Secondary.TButton",
                command=remove_package_service,
            ).pack(side="left", padx=8)
            ttk.Button(
                actions, text="Listo", style="Secondary.TButton", command=editor.destroy
            ).pack(side="right")
            refresh_package_services()

        form.columnconfigure(1, weight=1)
        form.columnconfigure(2, weight=0)
        footer = ttk.Frame(form, style="App.TFrame")
        footer.grid(
            row=row_index + (1 if self.current_module == "servicios" else 0),
            column=0,
            columnspan=3,
            sticky="e",
            pady=(20, 0),
        )
        ttk.Button(footer, text="Cancelar", style="Secondary.TButton", command=dialog.destroy).pack(side="right")
        if self.current_module == "servicios":
            ttk.Button(
                footer,
                text="Editar cupos por fecha",
                style="Secondary.TButton",
                command=open_capacity_editor,
            ).pack(side="left")
            ttk.Button(
                footer,
                text="Configurar destinos del paquete",
                style="Secondary.TButton",
                command=open_destinations_editor,
            ).pack(side="left", padx=8)
        if self.current_module == "paquetes":
            ttk.Button(
                footer,
                text="Configurar servicios del paquete",
                style="Secondary.TButton",
                command=open_package_services_editor,
            ).pack(side="left")

        if self.current_module == "reservas":
            tariff_values_by_label = option_ids_by_kind["tariff"]

            def parse_date(raw_value: str) -> date:
                return datetime.strptime(raw_value, "%d-%m-%Y").date()

            def selected_option_id(kind: str) -> int | None:
                field_key = {
                    "client": "id_cliente",
                    "service": "id_servicio",
                    "package": "id_paquete",
                    "tariff": "id_tarifa",
                }[kind]
                label = variables[field_key].get()
                return option_ids_by_kind[kind].get(label)

            def tarifa_paquete_fecha(
                service_id: int | None, fecha: date, tarifa_base: Decimal
            ) -> Decimal:
                destinos = destinos_por_servicio.get(service_id or -1, [])
                costo_destinos = sum(
                    (
                        Decimal(str(destino["costo_diario_por_persona"]))
                        for destino in destinos
                        if destino["fecha_inicio"] <= fecha <= destino["fecha_fin"]
                    ),
                    Decimal("0"),
                )
                costo_base = costo_destinos if costo_destinos > 0 else tarifa_base
                return crud_reservas.aplicar_descuento_paquete(
                    costo_base,
                    service_discount_by_id.get(service_id or -1, Decimal("0")),
                    len(destinos),
                )

            def update_tariff_details() -> None:
                package_id = selected_option_id("package")
                tariff_id = selected_option_id("tariff")
                if package_id is None and tariff_id is None:
                    variables["total_calculado"].set("")
                    return
                try:
                    cupos_base = int(variables["cantidad_cupos"].get())
                    if cupos_base <= 0:
                        raise ValueError
                    start = parse_date(variables["fecha_inicio"].get())
                    end_raw = variables["fecha_fin"].get().strip()
                    end = parse_date(end_raw) if end_raw else start
                    if end < start:
                        raise ValueError
                    fechas = [start + timedelta(days=offset) for offset in range((end - start).days + 1)]
                    service_id = selected_option_id("service")
                    if package_id is not None:
                        package = package_rows_by_id[package_id]
                        package_services = package_services_by_id[package_id]
                        daily_prices: dict[date, Decimal] = {}
                        for fecha in fechas:
                            subtotal = Decimal("0")
                            for item in package_services:
                                item_service_id = int(item["id_servicio"])
                                service = service_rows_by_id[item_service_id]
                                service_tariff_id = int(service["id_tarifa"])
                                service_price = Decimal(
                                    str(tariff_rows_by_id[service_tariff_id]["precio_por_dia"])
                                )
                                subtotal += crud_reservas.aplicar_descuento_paquete(
                                    tarifa_paquete_fecha(item_service_id, fecha, service_price),
                                    Decimal(str(item["descuento_porcentaje"] or 0)),
                                    2,
                                )
                            daily_prices[fecha] = crud_reservas.aplicar_descuento_paquete(
                                subtotal,
                                Decimal(str(package["descuento_porcentaje"] or 0)),
                                2,
                            )
                    else:
                        price = Decimal(str(tariff_rows_by_id[tariff_id]["precio_por_dia"]))
                        daily_prices = {
                            fecha: tarifa_paquete_fecha(service_id, fecha, price)
                            for fecha in fechas
                        }
                    cupos_totales = sum(
                        daily_prices[fecha]
                        * cupos_reservados_por_fecha.get(fecha, cupos_base)
                        for fecha in fechas
                    )
                    variables["total_calculado"].set(str(cupos_totales))
                except (ValueError, InvalidOperation):
                    variables["total_calculado"].set("")

            def update_availability() -> None:
                nonlocal available_cupos
                service_id = selected_option_id("service")
                package_id = selected_option_id("package")
                if package_id is not None:
                    selected_service_ids = [
                        int(item["id_servicio"])
                        for item in package_services_by_id.get(package_id, [])
                    ]
                else:
                    selected_service_ids = [service_id] if service_id is not None else []
                if not selected_service_ids:
                    available_cupos = None
                    availability_var.set("Cupos disponibles: selecciona un servicio o paquete")
                    return
                try:
                    start = parse_date(variables["fecha_inicio"].get())
                    end_raw = variables["fecha_fin"].get().strip()
                    end = parse_date(end_raw) if end_raw else start
                    disponibilidades = [
                        crud_reservas.obtener_disponibilidad_por_fecha(
                            self.connection,
                            item_service_id,
                            start,
                            end,
                            int(record["id_reserva"]) if record is not None else None,
                        )
                        for item_service_id in selected_service_ids
                    ]
                    disponibilidad = [
                        {
                            "fecha": first["fecha"],
                            "cupos_disponibles": min(
                                int(entries[index][day]["cupos_disponibles"])
                                for index, entries in enumerate(disponibilidades)
                            ),
                        }
                        for day, first in enumerate(disponibilidades[0])
                    ]
                    available_cupos = min(int(item["cupos_disponibles"]) for item in disponibilidad)
                    cantidad_base = max(1, int(variables["cantidad_cupos"].get() or 1))
                    fechas_seleccionadas = {item["fecha"] for item in disponibilidad}
                    for fecha in fechas_seleccionadas:
                        if fecha in cupos_por_fecha_fijados:
                            cupos_reservados_por_fecha.setdefault(fecha, cantidad_base)
                        else:
                            cupos_reservados_por_fecha[fecha] = cantidad_base
                    for fecha in tuple(cupos_reservados_por_fecha):
                        if fecha not in fechas_seleccionadas:
                            cupos_reservados_por_fecha.pop(fecha)
                            cupos_por_fecha_fijados.discard(fecha)
                    detalle = "\n".join(
                        f"{item['fecha']:%d-%m-%Y}: {item['cupos_disponibles']} disponibles; "
                        f"reservar {cupos_reservados_por_fecha[item['fecha']]}"
                        for item in disponibilidad
                    )
                    destinos_del_servicio = [
                        destino
                        for item_service_id in selected_service_ids
                        for destino in destinos_por_servicio.get(item_service_id, [])
                    ]
                    if destinos_del_servicio:
                        costos_destinos = "; ".join(
                            f"{destino['nombre']}: "
                            f"${Decimal(str(destino['costo_diario_por_persona'])):.2f}/persona/día"
                            for destino in destinos_del_servicio
                        )
                        detalle += f"\nDestinos y costos: {costos_destinos}"
                    availability_var.set(f"Cupos por fecha:\n{detalle}")
                    update_tariff_details()
                except (Error, LookupError):
                    available_cupos = None
                    availability_var.set("Cupos disponibles: no se pudo consultar")
                except ValueError as exc:
                    available_cupos = None
                    availability_var.set(str(exc))

            def validate_cupos(raw_value: str) -> bool:
                if raw_value == "":
                    return True
                try:
                    cupos = int(raw_value)
                except ValueError:
                    return False
                if cupos < 1:
                    return False
                if variables["estado"].get() != "CONFIRMADA":
                    return True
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

                if variables["id_paquete"].get():
                    variables["id_paquete"].set("")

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

            def refresh_package() -> None:
                package_id = selected_option_id("package")
                if package_id is not None:
                    if variables["id_servicio"].get():
                        variables["id_servicio"].set("")
                    variables["id_tarifa"].set("")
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
            variables["id_paquete"].trace_add(
                "write", lambda *_args: refresh_package()
            )
            widgets["id_paquete"].bind(
                "<<ComboboxSelected>>", lambda _event: refresh_package()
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
                lambda *_args: update_availability(),
            )
            variables["id_tarifa"].trace_add(
                "write",
                lambda *_args: update_tariff_details(),
            )
            if selected_option_id("package") is not None:
                refresh_package()
            else:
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
                    if values["fecha_fin"] is None:
                        values["fecha_fin"] = values["fecha_inicio"]
                    if values["fecha_fin"] < values["fecha_inicio"]:
                        raise ValueError(
                            "La fecha final no puede ser anterior a la fecha inicial."
                        )
                    service_id = values["id_servicio"]
                    package_id = values["id_paquete"]
                    if (service_id is None) == (package_id is None):
                        raise ValueError("Selecciona un servicio individual o un paquete turístico.")
                    fechas = [
                        values["fecha_inicio"] + timedelta(days=offset)
                        for offset in range(
                            (values["fecha_fin"] - values["fecha_inicio"]).days + 1
                        )
                    ]
                    valores_diarios = {
                        fecha: cupos_reservados_por_fecha.get(
                            fecha, int(values["cantidad_cupos"])
                        )
                        for fecha in fechas
                    }
                    if package_id is None:
                        if values["id_tarifa"] is None:
                            raise ValueError("Selecciona una tarifa para el servicio.")
                        price = Decimal(
                            str(tariff_rows_by_id[int(values["id_tarifa"])]["precio_por_dia"])
                        )
                        values["tarifa_congelada"] = price
                        daily_prices = {
                            fecha: tarifa_paquete_fecha(int(service_id), fecha, price)
                            for fecha in fechas
                        }
                    else:
                        package = package_rows_by_id[int(package_id)]
                        package_services = package_services_by_id[int(package_id)]
                        daily_prices = {}
                        for fecha in fechas:
                            subtotal = Decimal("0")
                            for item in package_services:
                                item_service_id = int(item["id_servicio"])
                                item_service = service_rows_by_id[item_service_id]
                                item_tariff_id = int(item_service["id_tarifa"])
                                item_price = Decimal(
                                    str(tariff_rows_by_id[item_tariff_id]["precio_por_dia"])
                                )
                                subtotal += crud_reservas.aplicar_descuento_paquete(
                                    tarifa_paquete_fecha(item_service_id, fecha, item_price),
                                    Decimal(str(item["descuento_porcentaje"] or 0)),
                                    2,
                                )
                            daily_prices[fecha] = crud_reservas.aplicar_descuento_paquete(
                                subtotal,
                                Decimal(str(package["descuento_porcentaje"] or 0)),
                                2,
                            )
                        values["id_servicio"] = None
                        values["id_tarifa"] = None
                        values["tarifa_congelada"] = daily_prices[fechas[0]]
                    values["total_calculado"] = sum(
                        daily_prices[fecha] * valores_diarios[fecha]
                        for fecha in fechas
                    )
                    values["cupos_por_fecha"] = valores_diarios
                    values["id_empleado"] = (
                        int(record["id_empleado"])
                        if record is not None
                        else int(self.employee["id_empleado"])
                    )
                if self.current_module == "servicios":
                    if record is None and not destinos_en_servicio:
                        raise ValueError(
                            "Agrega al menos un destino al paquete antes de crear el servicio."
                        )
                    values["cupos_por_fecha"] = cupos_por_fecha
                    values["destinos"] = destinos_en_servicio
                if self.current_module == "paquetes":
                    values["servicios"] = servicios_en_paquete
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
