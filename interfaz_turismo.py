from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import re
import unicodedata
from tkinter import filedialog, messagebox, ttk
import tkinter as tk
from typing import Literal

from mysql.connector import Error, MySQLConnection

from conexion import ReservaRepositorio
from modelos import Cliente, Destino, Empleado, PaqueteTuristico, Reserva, Rol, ServicioTuristico, Tarifa
from cruds import (
    abstracciones,
    auditoria,
    crud_clientes,
    crud_destinos,
    crud_paquetes,
    crud_pagos,
    crud_reservas,
    crud_roles,
    crud_servicios,
    crud_tarifas,
    crud_usuarios,
)
from cruds._db import Row
from cruds.descuentos import validar_porcentaje
from rut import FORMATO_RUT, mostrar_rut_guardado, rut_de_pasajero, validar_rut


BACKGROUND = "#F3F7F2"
PANEL = "#FFFFFF"
PINE = "#17443F"
SEA = "#21877D"
SEA_DARK = "#176D65"
SAND = "#E8D8B8"
CORAL = "#D97959"
TEXT = "#203B38"
MUTED = "#71827D"


def _formato_peso_simulado(monto: Decimal) -> str:
    return f"{monto:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")

FieldKind = Literal[
    "text",
    "rut",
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
            ColumnSpec("usuario", "Usuario", 150),
            ColumnSpec("nombre", "Nombre", 150),
            ColumnSpec("apellido", "Apellido", 150),
            ColumnSpec("activo", "Activo", 90),
            ColumnSpec("intentos_fallidos", "Intentos", 90),
            ColumnSpec("bloqueado_hasta", "Bloqueado hasta", 155),
            ColumnSpec("correo", "Correo", 220),
            ColumnSpec("telefono", "Teléfono", 140),
            ColumnSpec("fecha_inscripcion", "Inscripción", 155),
            ColumnSpec("fecha_baja", "Fecha de baja", 155),
        ),
        fields=(
            FieldSpec("documento", f"RUT ({FORMATO_RUT})", "rut"),
            FieldSpec("usuario", "Nombre de usuario", required=False),
            FieldSpec("nombre", "Nombre", "person_name"),
            FieldSpec("apellido", "Apellido", "person_name"),
            FieldSpec("correo", "Correo", "email"),
            FieldSpec("telefono", "Teléfono", "phone", required=False),
            FieldSpec("password", "Contraseña", "password", required=False),
            FieldSpec("confirm_password", "Confirmar contraseña", "password", required=False),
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
            ColumnSpec("cantidad_menores", "Menores", 90),
            ColumnSpec("total_calculado", "Total", 110),
            ColumnSpec("estado_pago", "Pago", 110),
            ColumnSpec("estado", "Estado", 125),
        ),
        fields=(
            FieldSpec("id_cliente", f"RUT del cliente ({FORMATO_RUT})", "client"),
            FieldSpec("id_servicio", "Servicio individual", "service", required=False),
            FieldSpec("id_paquete", "Paquete turístico", "package", required=False),
            FieldSpec("id_tarifa", "Tarifa", "tariff", required=False),
            FieldSpec("fecha_inicio", "Fecha de inicio (dd-mm-aaaa)", "date"),
            FieldSpec("fecha_fin", "Fecha de término (opcional)", "date", required=False),
            FieldSpec("cantidad_cupos", "Cupos por día (base)", "integer"),
            FieldSpec("cantidad_menores", "Cantidad de menores", "nonnegative_integer"),
            FieldSpec(
                "detalles_pasajeros",
                "Datos de pasajeros (opcional, uno por línea)",
                required=False,
            ),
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
            ColumnSpec("intentos_fallidos", "Intentos", 90),
            ColumnSpec("bloqueado_hasta", "Bloqueado hasta", 155),
        ),
        fields=(
            FieldSpec("documento", f"RUT ({FORMATO_RUT})", "rut"),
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


def _crear_operaciones_modulos() -> dict[str, abstracciones.ModuloCRUD]:
    """Construye implementaciones polimórficas para cada módulo."""
    operaciones: dict[str, abstracciones.ModuloCRUD] = {}
    modelos = {
        "clientes": Cliente,
        "usuarios": Empleado,
        "roles": Rol,
        "servicios": ServicioTuristico,
        "tarifas": Tarifa,
        "destinos": Destino,
        "paquetes": PaqueteTuristico,
        "reservas": Reserva,
    }
    for key, spec in MODULES.items():
        clase = {
            "reservas": abstracciones.ModuloCRUDReservas,
            "paquetes": abstracciones.ModuloCRUDPaquetes,
        }.get(key, abstracciones.ModuloCRUDFunciones)
        operaciones[key] = clase(
            spec.list_rows,
            spec.create_row,
            spec.update_row,
            spec.delete_row,
            modelo=modelos[key],
        )
    return operaciones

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
        "clientes": frozenset({"view"}),
        "servicios": _ALL_ACTIONS,
        "paquetes": _ALL_ACTIONS,
        "reservas": _ALL_ACTIONS,
        "destinos": frozenset({"view"}),
        "tarifas": frozenset({"view"}),
        "usuarios": frozenset({"view"}),
    },
    "CLIENTE": {
        "reservas": frozenset({"view", "create"}),
        "servicios": frozenset({"view"}),
        "paquetes": frozenset({"view"}),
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
    if field.kind == "rut":
        return validar_rut(value)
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
        return validar_porcentaje(value, f"«{field.label}»")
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
        if field.kind == "client":
            value = validar_rut(value)
            if option_ids_by_label and option_ids_by_label.get(value) == 0:
                raise ValueError("Hay varias fichas con ese RUT. Revisa el módulo de clientes.")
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


def _servicio_utilizable(service: Row) -> bool:
    start = service.get("fecha_inicio_disponibilidad")
    end = service.get("fecha_fin_disponibilidad")
    return bool(
        service.get("activo")
        and service.get("id_tarifa") is not None
        and bool(service.get("tarifa_activa"))
        and service.get("destinos")
        and isinstance(start, date)
        and isinstance(end, date)
        and start <= end
    )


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
        self.operaciones_modulos = _crear_operaciones_modulos()
        if not self.permissions:
            raise ValueError(f"El rol «{self.role}» no tiene permisos configurados.")
        self.on_logout = on_logout
        self.current_module = "reservas" if self.role == "CLIENTE" else "clientes"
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
        self.actions_frame = actions
        self._build_actions()

        self.table_frame = ttk.Frame(content, style="Panel.TFrame", padding=1)
        self.table_frame.pack(fill="both", expand=True)
        self.status = tk.StringVar(value="Listo")
        ttk.Label(content, textvariable=self.status, style="Status.TLabel").pack(anchor="w", pady=(9, 0))

    def _build_actions(self) -> None:
        actions = self.actions_frame
        for child in actions.winfo_children():
            child.destroy()

        # Se separan las acciones en dos filas para que los botones no queden
        # ocultos cuando la ventana tiene poco ancho.
        main_actions = ttk.Frame(actions, style="App.TFrame")
        main_actions.pack(fill="x")
        if self._can("create"):
            ttk.Button(
                main_actions,
                text="+ Nuevo",
                style="Primary.TButton",
                command=self._new_record,
            ).pack(side="left")
        ttk.Button(
            main_actions,
            text="Ver detalle",
            style="Secondary.TButton",
            command=self._view_record,
        ).pack(side="left", padx=(9, 0))
        if self._can("edit"):
            ttk.Button(
                main_actions,
                text="Editar",
                style="Secondary.TButton",
                command=self._edit_record,
            ).pack(side="left", padx=(9, 0))
        if self.current_module == "reservas":
            ttk.Button(
                main_actions, text="Pagar", style="Secondary.TButton",
                command=self._pagar_reserva,
            ).pack(side="left", padx=(9, 0))
            ttk.Button(
                main_actions, text="Ver boleta", style="Secondary.TButton",
                command=self._ver_boleta,
            ).pack(side="left", padx=(9, 0))
            if self.role == "CLIENTE":
                ttk.Button(
                    main_actions,
                    text="Cancelar reserva",
                    style="Danger.TButton",
                    command=self._cancelar_reserva,
                ).pack(side="left", padx=(9, 0))
        if self.role == "ADMIN" and self.current_module in {"clientes", "usuarios"}:
            ttk.Button(
                main_actions,
                text="Desbloquear cuenta",
                style="Secondary.TButton",
                command=self._unlock_account,
            ).pack(side="left", padx=(9, 0))
        if self._can("delete"):
            ttk.Button(
                main_actions,
                text="Desactivar",
                style="Danger.TButton",
                command=self._delete_record,
            ).pack(side="left", padx=(9, 0))

        utility_actions = ttk.Frame(actions, style="App.TFrame")
        utility_actions.pack(fill="x", pady=(8, 0))
        if self.role != "SUPERVISOR":
            ttk.Button(
                utility_actions,
                text="Exportar Excel",
                style="Secondary.TButton",
                command=self._export_current_view,
            ).pack(side="left")
        ttk.Button(
            utility_actions,
            text="Actualizar",
            style="Secondary.TButton",
            command=self._refresh,
        ).pack(side="left", padx=(9, 0))

    def _can(self, action: str, module: str | None = None) -> bool:
        module_key = module or self.current_module
        if (
            self.role == "AGENTE"
            and module_key in {"servicios", "tarifas"}
            and action in {"create", "edit", "delete"}
        ):
            return False
        return action in self.permissions.get(module_key, ())

    def _columnas_visibles(self, spec: ModuleSpec) -> tuple[ColumnSpec, ...]:
        """Oculta columnas internas cuando la vista pertenece a un cliente."""
        if self.role != "CLIENTE":
            return spec.columns
        ocultas = {
            "reservas": {"codigo_trazabilidad", "empleado_nombre"},
            "servicios": {"codigo", "activo"},
            "paquetes": {"codigo", "activo"},
        }.get(self.current_module, set())
        return tuple(column for column in spec.columns if column.key not in ocultas)

    def _export_current_view(self) -> None:
        if self.tree is None:
            return
        auditoria.exportar_treeview_excel(
            self.tree,
            parent=self.root,
            nombre_sugerido=f"{self.current_module}.csv",
        )

    def _select_module(self, key: str) -> None:
        if not self._can("view", key):
            return
        self.current_module = key
        self._build_actions()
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

        columnas_visibles = self._columnas_visibles(spec)
        columns = tuple(column.key for column in columnas_visibles)
        tree = ttk.Treeview(
            self.table_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        for column in columnas_visibles:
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
            if self.current_module in {"servicios", "reservas", "paquetes"}:
                crud_servicios.desactivar_servicios_incompletos(self.connection)
            rows = self.operaciones_modulos[self.current_module].listar(self.connection)
        except Error as exc:
            messagebox.showerror("Error de MySQL", str(exc), parent=self.root)
            return

        if self.role == "CLIENTE" and self.current_module == "reservas":
            rows = [
                row
                for row in rows
                if int(row.get("id_cliente", -1)) == int(self.employee["id_cliente"])
            ]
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
                for column in self._columnas_visibles(spec)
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

    def _seleccionar_medio_pago(self, parent: tk.Misc, total: Decimal) -> str | None:
        """Solicita un medio de pago ficticio; no recibe datos bancarios."""
        dialog = tk.Toplevel(parent)
        dialog.title("Pago simulado")
        dialog.geometry("500x380")
        dialog.transient(parent)
        dialog.grab_set()
        frame = ttk.Frame(dialog, padding=24)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Pago simulado", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(frame, text=f"Total: $ {_formato_peso_simulado(total)} CLP", font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(12, 8))
        ttk.Label(frame, text="Simulación: no se cobra dinero ni se solicitan datos de tarjeta.", wraplength=420).pack(anchor="w", pady=(0, 10))
        opciones = {"Tarjeta de débito": "DEBITO", "Tarjeta de crédito": "CREDITO"}
        if self.role != "CLIENTE":
            opciones["Efectivo"] = "EFECTIVO"
        medio = tk.StringVar(value="Tarjeta de débito")
        ttk.Label(frame, text="Medio de pago").pack(anchor="w")
        ttk.Combobox(frame, textvariable=medio, values=tuple(opciones), state="readonly").pack(fill="x", pady=(4, 14))
        resultado: list[str] = []

        def aceptar() -> None:
            resultado.append(opciones[medio.get()])
            dialog.destroy()

        ttk.Button(frame, text="Simular pago", style="Primary.TButton", command=aceptar).pack(fill="x")
        ttk.Button(frame, text="Pagar después", command=dialog.destroy).pack(fill="x", pady=(7, 0))
        self.root.wait_window(dialog)
        if isinstance(parent, tk.Toplevel) and parent.winfo_exists():
            parent.grab_set()
        return resultado[0] if resultado else None

    def _mostrar_boleta_simulada(self, pago: Row, parent: tk.Misc | None = None) -> None:
        dialog = tk.Toplevel(parent or self.root)
        dialog.title("Boleta simulada · Sin validez tributaria")
        dialog.geometry("560x510")
        dialog.transient(parent or self.root)
        frame = ttk.Frame(dialog, padding=24)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="BOLETA SIMULADA", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(frame, text="SIN VALIDEZ TRIBUTARIA · NO EMITIDA POR EL SII", foreground="#a23e22", wraplength=460).pack(anchor="w", pady=(4, 16))
        medios = {"DEBITO": "Tarjeta de débito", "CREDITO": "Tarjeta de crédito", "EFECTIVO": "Efectivo"}
        texto = (
            f"Folio de simulación: {pago['folio_simulado']}\n"
            f"Fecha: {pago['fecha_pago']}\n"
            f"Reserva: {pago['codigo_trazabilidad']}\n"
            f"Cliente: {pago['nombre']} {pago['apellido']}\n"
            f"RUT: {mostrar_rut_guardado(pago['documento'])}\n"
            f"Medio: {medios.get(pago['medio_pago'], pago['medio_pago'])}\n"
            f"Total simulado: $ {_formato_peso_simulado(Decimal(str(pago['monto'])))} CLP\n\n"
            "No se realizó un cobro real ni se envió información al SII."
        )
        caja = tk.Text(frame, height=11, wrap="word", font=("Segoe UI", 10))
        caja.insert("1.0", texto)
        caja.configure(state="disabled")
        caja.pack(fill="both", expand=True)
        def guardar() -> None:
            ruta = filedialog.asksaveasfilename(
                parent=dialog, title="Guardar boleta simulada",
                initialfile=f"boleta_simulada_{pago['folio_simulado']}.txt",
                defaultextension=".txt", filetypes=(("Texto", "*.txt"),),
            )
            if not ruta:
                return
            try:
                with open(ruta, "w", encoding="utf-8") as archivo:
                    archivo.write("BOLETA SIMULADA - SIN VALIDEZ TRIBUTARIA\n\n" + texto)
            except OSError as exc:
                messagebox.showerror("No se pudo guardar", str(exc), parent=dialog)
                return
            messagebox.showinfo("Boleta guardada", "Se guardó la boleta simulada.", parent=dialog)

        ttk.Button(frame, text="Guardar boleta simulada", command=guardar).pack(anchor="w", pady=(8, 0))
        ttk.Button(frame, text="Cerrar", command=dialog.destroy).pack(anchor="e", pady=(12, 0))

    def _reserva_seleccionada_para_pago(self) -> Row | None:
        if self.current_module != "reservas" or not self._can("view"):
            return None
        record = self._selected_record()
        if record is None:
            messagebox.showinfo("Reservas", "Selecciona una reserva.", parent=self.root)
            return None
        if self.role == "CLIENTE" and int(record["id_cliente"]) != int(self.employee["id_cliente"]):
            messagebox.showerror("Acceso denegado", "Solo puedes acceder a tus propias reservas.", parent=self.root)
            return None
        return record

    def _recargar_reserva_seleccionada(self, id_reserva: int) -> None:
        self._refresh()
        if self.tree is not None and self.tree.exists(str(id_reserva)):
            self.tree.selection_set(str(id_reserva))
            self.tree.see(str(id_reserva))

    def _pagar_reserva(self) -> None:
        record = self._reserva_seleccionada_para_pago()
        if record is None:
            return
        try:
            if record["estado"] != "POR CONFIRMAR":
                raise ValueError("Solo se pueden pagar reservas por confirmar.")
            id_reserva = int(record["id_reserva"])
            pago = crud_pagos.obtener_pago(self.connection, id_reserva)
            es_cliente = self.role == "CLIENTE"
            if pago:
                if not messagebox.askyesno(
                    "Pago ya registrado",
                    "Esta reserva ya tiene un pago simulado. ¿Confirmar esta reserva usando ese pago, sin pagar nuevamente?",
                    parent=self.root,
                ):
                    return
                crud_pagos.confirmar_reserva_pagada(
                    self.connection, id_reserva,
                    id_cliente=int(self.employee["id_cliente"]) if es_cliente else None,
                )
                self._recargar_reserva_seleccionada(id_reserva)
                messagebox.showinfo("Reserva confirmada", "Se confirmó solo la reserva seleccionada, utilizando el pago existente.", parent=self.root)
                return
            total = Decimal(str(record["total_calculado"]))
            medio = self._seleccionar_medio_pago(self.root, total)
            if medio is None:
                return
            crud_pagos.registrar_pago(
                self.connection, id_reserva, medio,
                "CLIENTE" if es_cliente else "EMPLEADO",
                id_cliente=int(self.employee["id_cliente"]) if es_cliente else None,
                id_empleado=None if es_cliente else int(self.employee["id_empleado"]),
                monto_esperado=total,
            )
            self._recargar_reserva_seleccionada(id_reserva)
            messagebox.showinfo("Pago simulado registrado", "Se confirmó solo la reserva seleccionada. Usa «Ver boleta» para consultar el comprobante.", parent=self.root)
        except (Error, ValueError, LookupError, InvalidOperation) as exc:
            messagebox.showerror("No se pudo procesar el pago", str(exc), parent=self.root)

    def _ver_boleta(self) -> None:
        record = self._reserva_seleccionada_para_pago()
        if record is None:
            return
        if record["estado"] != "CONFIRMADA":
            messagebox.showinfo("Ver boleta", "Selecciona una reserva confirmada para ver su boleta.", parent=self.root)
            return
        try:
            pago = crud_pagos.obtener_pago(self.connection, int(record["id_reserva"]))
        except Error as exc:
            messagebox.showerror("No se pudo consultar la boleta", str(exc), parent=self.root)
            return
        if pago is None:
            messagebox.showinfo("Sin boleta", "Esta reserva no tiene una boleta simulada registrada.", parent=self.root)
            return
        self._mostrar_boleta_simulada(pago)

    def _unlock_account(self) -> None:
        if self.role != "ADMIN" or self.current_module not in {"clientes", "usuarios"}:
            return
        record = self._selected_record()
        if record is None:
            messagebox.showinfo(
                "Desbloquear cuenta",
                "Selecciona un cliente o empleado.",
                parent=self.root,
            )
            return
        if not messagebox.askyesno(
            "Desbloquear cuenta",
            "Se reiniciarán los intentos fallidos, se quitará el bloqueo y se activará la cuenta. ¿Continuar?",
            parent=self.root,
        ):
            return
        if self.current_module == "clientes":
            table, key, record_id = "clientes", "id_cliente", int(record["id_cliente"])
        else:
            table, key, record_id = "empleados", "id_empleado", int(record["id_empleado"])
        cursor = self.connection.cursor()
        try:
            extra = ", fecha_baja = NULL" if table == "clientes" else ""
            cursor.execute(
                f"UPDATE {table} SET intentos_fallidos = 0, bloqueado_hasta = NULL, activo = TRUE{extra} WHERE {key} = %s",
                (record_id,),
            )
            self.connection.commit()
        except Error as exc:
            self.connection.rollback()
            messagebox.showerror("No se pudo desbloquear", str(exc), parent=self.root)
            return
        finally:
            cursor.close()
        self._refresh()
        messagebox.showinfo("Cuenta desbloqueada", "La cuenta ya puede iniciar sesión.", parent=self.root)

    def _view_record(self) -> None:
        record = self._selected_record()
        if record is None:
            messagebox.showinfo(
                "Ver detalle",
                "Selecciona un registro de la tabla.",
                parent=self.root,
            )
            return

        spec = MODULES[self.current_module]
        detail = tk.Toplevel(self.root)
        detail.title(f"Detalle de {spec.title.lower()}")
        detail.geometry("760x560")
        detail.minsize(600, 420)
        detail.configure(background=BACKGROUND)
        detail.transient(self.root)
        detail.grab_set()

        container = ttk.Frame(detail, style="App.TFrame", padding=(24, 20))
        container.pack(fill="both", expand=True)
        ttk.Label(
            container,
            text=f"Detalle de {spec.title.lower()}",
            style="PageTitle.TLabel",
        ).pack(anchor="w", pady=(0, 16))

        text_frame = ttk.Frame(container, style="App.TFrame")
        text_frame.pack(fill="both", expand=True)
        detail_text = tk.Text(
            text_frame,
            wrap="word",
            background=PANEL,
            foreground=TEXT,
            relief="flat",
            font=("Segoe UI", 10),
        )
        detail_scroll = ttk.Scrollbar(
            text_frame, orient="vertical", command=detail_text.yview
        )
        detail_text.pack(side="left", fill="both", expand=True)
        detail_scroll.pack(side="right", fill="y")
        detail_text.configure(yscrollcommand=detail_scroll.set)

        values_by_key = {
            column.key: (column.label, record.get(column.key))
            for column in self._columnas_visibles(spec)
        }
        if self.current_module == "reservas":
            passenger_details = record.get("detalles_pasajeros") or "Sin datos adicionales"
            try:
                pago_detalle = crud_pagos.obtener_pago(self.connection, int(record["id_reserva"]))
                estado_pago = (
                    f"Pago simulado registrado: {pago_detalle['medio_pago']} · folio {pago_detalle['folio_simulado']}"
                    if pago_detalle else "Sin pago registrado"
                )
            except Error:
                estado_pago = "No se pudo consultar el pago simulado"
            try:
                passenger_rows = crud_reservas.obtener_info_cupos(
                    self.connection, int(record["id_reserva"])
                )
                if passenger_rows:
                    passenger_details = "\n".join(
                        f"Cupo {row['numero_cupo']}: "
                        f"{row.get('nombre') or '(sin nombre)'} "
                        f"{row.get('apellido') or '(sin apellido)'} · "
                        f"RUT: {row.get('documento') or '(sin RUT)'}"
                        for row in passenger_rows
                    )
            except Error as exc:
                passenger_details = f"No se pudo cargar la información: {exc}"
            values_by_key.update(
                {
                    "cantidad_cupos": ("Cupos base por día", record.get("cantidad_cupos")),
                    "detalles_pasajeros": (
                        "Datos de pasajeros",
                        passenger_details,
                    ),
                    "tarifa_congelada": ("Tarifa congelada", record.get("tarifa_congelada")),
                    "pago_simulado": ("Pago", estado_pago),
                }
            )
        for key, (label, value) in values_by_key.items():
            display = self._display_value(value)
            if key == "cupos_por_fecha" and display != "—":
                display = display.replace(", ", "\n")
            detail_text.insert("end", f"{label}\n", ("label",))
            detail_text.insert("end", f"{display}\n\n")
        detail_text.tag_configure("label", font=("Segoe UI", 10, "bold"), foreground=PINE)
        detail_text.configure(state="disabled")

        ttk.Button(
            container,
            text="Cerrar",
            style="Secondary.TButton",
            command=detail.destroy,
        ).pack(anchor="e", pady=(16, 0))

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
            self.operaciones_modulos[self.current_module].eliminar(self.connection, record_id)
        except (Error, LookupError, ValueError) as exc:
            messagebox.showerror("No se pudo desactivar", str(exc), parent=self.root)
            return
        self.status.set("Registro desactivado; sus datos se conservaron")
        self._refresh()

    def _cancelar_reserva(self) -> None:
        """Permite al cliente cancelar su reserva y liberar sus cupos."""
        if self.role != "CLIENTE" or self.current_module != "reservas":
            return
        record = self._selected_record()
        if record is None:
            messagebox.showinfo(
                "Cancelar reserva",
                "Selecciona una reserva de la tabla.",
                parent=self.root,
            )
            return
        if str(record.get("estado")) == "FINALIZADA":
            messagebox.showinfo(
                "Reserva finalizada",
                "Una reserva finalizada no se puede cancelar.",
                parent=self.root,
            )
            return
        if str(record.get("estado")) == "CANCELADA":
            messagebox.showinfo(
                "Reserva cancelada",
                "La reserva ya se encuentra cancelada.",
                parent=self.root,
            )
            return
        if not messagebox.askyesno(
            "Confirmar cancelacion",
            "¿Quieres cancelar esta reserva? Los cupos se liberaran para otros clientes.",
            parent=self.root,
        ):
            return
        try:
            crud_reservas.anular_reserva(
                self.connection,
                int(record["id_reserva"]),
                id_cliente=int(self.employee["id_cliente"]),
            )
        except (Error, LookupError, ValueError) as exc:
            messagebox.showerror("No se pudo cancelar", str(exc), parent=self.root)
            return
        self.status.set("Reserva cancelada; los cupos fueron liberados")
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

            client_ids_by_label: dict[str, int] = {}
            for row in clients:
                client_id = int(row["id_cliente"])
                if self.role == "CLIENTE" and client_id != int(self.employee["id_cliente"]):
                    continue
                if not row["activo"] and (record is None or client_id != record.get("id_cliente")):
                    continue
                rut = row["documento"]
                # Dos fichas antiguas pueden contener el mismo RUT con separadores distintos.
                client_ids_by_label[rut] = 0 if rut in client_ids_by_label else client_id
            service_rows_by_id = {
                int(row["id_servicio"]): row for row in services
            }
            usable_service_ids = {
                int(row["id_servicio"])
                for row in services
                if _servicio_utilizable(row)
            }
            packages = [
                package
                for package in packages
                if package_services_by_id.get(int(package["id_paquete"]))
                and all(
                    int(item["id_servicio"]) in usable_service_ids
                    for item in package_services_by_id[int(package["id_paquete"])]
                )
            ]
            package_rows_by_id = {
                int(package["id_paquete"]): package for package in packages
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
                if int(row["id_servicio"]) in usable_service_ids
            }
            package_ids_by_label = {
                f"{row['nombre']} · $ {Decimal(str(row['total_diario_con_descuento'])):,.0f} CLP/día".replace(",", "."): int(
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
                    if _servicio_utilizable(row)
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

        footer = ttk.Frame(dialog, style="App.TFrame", padding=(24, 10))
        footer.pack(side="bottom", fill="x")

        form_area = ttk.Frame(dialog, style="App.TFrame")
        form_area.pack(fill="both", expand=True)
        canvas = tk.Canvas(form_area, background=BACKGROUND, highlightthickness=0)
        scrollbar = ttk.Scrollbar(form_area, orient="vertical", command=canvas.yview)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        canvas.configure(yscrollcommand=scrollbar.set)

        form = ttk.Frame(canvas, style="App.TFrame", padding=(24, 20))
        form_window = canvas.create_window(0, 0, window=form, anchor="nw")
        form.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(form_window, width=event.width))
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
        cupos_personalizados_por_fecha: set[date] = set()
        pasajeros_por_cupo: list[dict[str, str]] = []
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
            cupos_personalizados_por_fecha.update(cupos_reservados_por_fecha)
            try:
                pasajeros_por_cupo = [
                    {
                        "nombre": str(row.get("nombre") or ""),
                        "apellido": str(row.get("apellido") or ""),
                        "documento": str(row.get("documento") or ""),
                    }
                    for row in crud_reservas.obtener_info_cupos(
                        self.connection, int(record["id_reserva"])
                    )
                ]
            except Error as exc:
                messagebox.showerror("No se pudo cargar la información de cupos", str(exc), parent=self.root)
                return

        def add_reservation_day() -> None:
            try:
                start_date = datetime.strptime(
                    variables["fecha_inicio"].get().strip(), "%d-%m-%Y"
                ).date()
                end_raw = variables["fecha_fin"].get().strip()
                end_date = (
                    datetime.strptime(end_raw, "%d-%m-%Y").date()
                    if end_raw
                    else start_date
                )
                if end_date < start_date:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    "Fecha inválida",
                    "Ingresa un rango válido de fechas de inicio y término.",
                    parent=dialog,
                )
                return
            try:
                service_ids = selected_reservation_services()
                availability = reservation_availability(service_ids, start_date, end_date)
            except (Error, LookupError, ValueError) as exc:
                messagebox.showerror("No se pudieron consultar los cupos", str(exc), parent=dialog)
                return

            common_dates = set.intersection(*(set(days) for days in availability.values()))
            dates = sorted(common_dates)
            if not dates:
                messagebox.showinfo(
                    "Sin fechas disponibles",
                    "Los servicios seleccionados no tienen fechas disponibles en común.",
                    parent=dialog,
                )
                return
            selector = tk.Toplevel(dialog)
            selector.title("Seleccionar días y cupos")
            selector.geometry("760x620")
            selector.minsize(620, 420)
            selector.configure(background=BACKGROUND)
            selector.transient(dialog)
            selector.grab_set()
            outer = ttk.Frame(selector, style="App.TFrame", padding=(20, 16))
            outer.pack(fill="both", expand=True)
            ttk.Label(
                outer,
                text="Selecciona los días de la reserva",
                style="PageTitle.TLabel",
            ).pack(anchor="w")
            ttk.Label(
                outer,
                text=(
                    f"Rango disponible: {start_date:%d-%m-%Y} a {end_date:%d-%m-%Y}. "
                    "El cupo del paquete corresponde al menor cupo de sus servicios."
                ),
                style="PageSubtitle.TLabel",
                wraplength=680,
                justify="left",
            ).pack(anchor="w", pady=(4, 12))

            list_area = ttk.Frame(outer, style="App.TFrame")
            list_area.pack(fill="both", expand=True)
            list_canvas = tk.Canvas(list_area, background=BACKGROUND, highlightthickness=0)
            list_scroll = ttk.Scrollbar(list_area, orient="vertical", command=list_canvas.yview)
            rows_frame = ttk.Frame(list_canvas, style="App.TFrame")
            rows_window = list_canvas.create_window(0, 0, window=rows_frame, anchor="nw")
            rows_frame.bind(
                "<Configure>",
                lambda _event: list_canvas.configure(scrollregion=list_canvas.bbox("all")),
            )
            list_canvas.bind(
                "<Configure>",
                lambda event: list_canvas.itemconfigure(rows_window, width=event.width),
            )
            list_canvas.configure(yscrollcommand=list_scroll.set)
            list_canvas.pack(side="left", fill="both", expand=True)
            list_scroll.pack(side="right", fill="y")

            selected_vars: dict[date, tk.BooleanVar] = {}
            amount_vars: dict[date, tk.StringVar] = {}
            max_by_date: dict[date, int] = {}
            try:
                base_amount = int(variables["cantidad_cupos"].get() or 1)
            except ValueError:
                base_amount = 1
            has_existing_selection = bool(cupos_reservados_por_fecha)
            for row_index, current_date in enumerate(dates):
                available = min(days[current_date] for days in availability.values())
                max_cupos = available
                max_by_date[current_date] = max_cupos
                is_selected = (
                    current_date in cupos_reservados_por_fecha
                    if has_existing_selection
                    else max_cupos > 0
                )
                selected_var = tk.BooleanVar(value=is_selected)
                amount_var = tk.StringVar(
                    value=str(
                        max(
                            1,
                            min(
                                int(cupos_reservados_por_fecha.get(current_date, base_amount)),
                                max_cupos,
                            ),
                        )
                        if max_cupos > 0
                        else 0
                    )
                )
                selected_vars[current_date] = selected_var
                amount_vars[current_date] = amount_var
                ttk.Checkbutton(
                    rows_frame,
                    text=current_date.strftime("%d-%m-%Y"),
                    variable=selected_var,
                ).grid(row=row_index, column=0, sticky="w", padx=(4, 12), pady=5)
                ttk.Label(
                    rows_frame,
                    text=(
                        f"{available} cupos disponibles ("
                        + ", ".join(
                            f"{service_rows_by_id[service_id]['nombre']}: "
                            f"{days[current_date]}"
                            for service_id, days in availability.items()
                        )
                        + ")"
                    ),
                    background=BACKGROUND,
                    foreground=MUTED,
                    wraplength=340,
                    justify="left",
                ).grid(row=row_index, column=1, sticky="w", padx=(0, 16), pady=5)
                ttk.Label(
                    rows_frame,
                    text="Cupos a reservar",
                    background=BACKGROUND,
                    foreground=TEXT,
                ).grid(row=row_index, column=2, sticky="e", padx=(0, 6), pady=5)
                amount_spinbox = ttk.Spinbox(
                    rows_frame,
                    from_=1,
                    to=max(max_cupos, 1),
                    textvariable=amount_var,
                    width=8,
                    state="normal" if max_cupos > 0 else "disabled",
                )
                amount_spinbox.configure(
                    validate="key",
                    validatecommand=(
                        self.root.register(
                            lambda proposed, maximum=max_cupos: (
                                proposed == ""
                                or (proposed.isdigit() and int(proposed) <= maximum)
                            )
                        ),
                        "%P",
                    ),
                )
                amount_spinbox.grid(row=row_index, column=3, sticky="w", pady=5)

            def apply_selection() -> None:
                selected: dict[date, int] = {}
                for current_date in dates:
                    if not selected_vars[current_date].get():
                        continue
                    try:
                        amount = int(amount_vars[current_date].get())
                    except ValueError:
                        messagebox.showerror(
                            "Cupos inválidos",
                            f"Ingresa una cantidad válida para {current_date:%d-%m-%Y}.",
                            parent=selector,
                        )
                        return
                    if amount < 1 or amount > max_by_date[current_date]:
                        messagebox.showerror(
                            "Cupos inválidos",
                            f"Para {current_date:%d-%m-%Y} puedes reservar entre 1 y "
                            f"{max_by_date[current_date]} cupos.",
                            parent=selector,
                        )
                        return
                    selected[current_date] = amount
                if not selected:
                    messagebox.showinfo(
                        "Selecciona al menos un día",
                        "Marca al menos una fecha para guardar la reserva.",
                        parent=selector,
                    )
                    return
                cupos_reservados_por_fecha.clear()
                cupos_reservados_por_fecha.update(selected)
                cupos_por_fecha_fijados.clear()
                cupos_por_fecha_fijados.update(selected)
                cupos_personalizados_por_fecha.clear()
                cupos_personalizados_por_fecha.update(selected)
                selector.destroy()
                update_availability()

            buttons = ttk.Frame(outer, style="App.TFrame")
            buttons.pack(fill="x", pady=(14, 0))
            ttk.Button(
                buttons,
                text="Aplicar selección",
                style="Primary.TButton",
                command=apply_selection,
            ).pack(side="right")
            ttk.Button(
                buttons,
                text="Cancelar",
                style="Secondary.TButton",
                command=selector.destroy,
            ).pack(side="right", padx=(0, 8))

        def edit_passenger_info() -> None:
            nonlocal pasajeros_por_cupo
            try:
                cupos = min(cupos_reservados_por_fecha.values())
            except ValueError:
                try:
                    cupos = int(variables["cantidad_cupos"].get() or 0)
                except ValueError:
                    cupos = 0
            if cupos < 1:
                messagebox.showinfo(
                    "Primero indica los cupos",
                    "Selecciona al menos un cupo antes de editar su información.",
                    parent=dialog,
                )
                return

            editor = tk.Toplevel(dialog)
            editor.title("Información de cupos")
            editor.geometry("760x560")
            editor.transient(dialog)
            editor.grab_set()
            outer = ttk.Frame(editor, padding=(20, 16))
            outer.pack(fill="both", expand=True)
            ttk.Label(
                outer,
                text=f"Información opcional para {cupos} cupos",
                font=("Segoe UI", 15, "bold"),
            ).pack(anchor="w")
            ttk.Label(
                outer,
                text=f"Todos los campos son opcionales. Formato del RUT: {FORMATO_RUT}.",
            ).pack(anchor="w", pady=(4, 12))
            canvas = tk.Canvas(outer, highlightthickness=0)
            scroll = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
            rows = ttk.Frame(canvas)
            window_id = canvas.create_window(0, 0, window=rows, anchor="nw")
            rows.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window_id, width=event.width))
            canvas.configure(yscrollcommand=scroll.set)
            canvas.pack(side="left", fill="both", expand=True)
            scroll.pack(side="right", fill="y")
            entries: list[tuple[tk.StringVar, tk.StringVar, tk.StringVar]] = []
            for index in range(cupos):
                previous = pasajeros_por_cupo[index] if index < len(pasajeros_por_cupo) else {}
                name_var = tk.StringVar(value=previous.get("nombre", ""))
                surname_var = tk.StringVar(value=previous.get("apellido", ""))
                document_var = tk.StringVar(value=previous.get("documento", ""))
                entries.append((name_var, surname_var, document_var))
                row_number = index + 1
                ttk.Label(rows, text=f"Cupo {index + 1}").grid(row=row_number, column=0, sticky="w", padx=(4, 10), pady=5)
                ttk.Entry(rows, textvariable=name_var, width=22).grid(row=row_number, column=1, padx=4, pady=5)
                ttk.Entry(rows, textvariable=surname_var, width=22).grid(row=row_number, column=2, padx=4, pady=5)
                ttk.Entry(rows, textvariable=document_var, width=18).grid(row=row_number, column=3, padx=4, pady=5)
            ttk.Label(rows, text="Nombre").grid(row=0, column=1, sticky="s")
            ttk.Label(rows, text="Apellido").grid(row=0, column=2, sticky="s")
            ttk.Label(rows, text="RUT").grid(row=0, column=3, sticky="s")

            def save_passengers() -> None:
                nonlocal pasajeros_por_cupo
                try:
                    pasajeros_por_cupo = [
                        {
                            "nombre": name.get(),
                            "apellido": surname.get(),
                            "documento": rut_de_pasajero(document.get(), numero) or "",
                        }
                        for numero, (name, surname, document) in enumerate(entries, start=1)
                    ]
                except ValueError as exc:
                    messagebox.showerror("Revisa el RUT", str(exc), parent=editor)
                    return
                if "detalles_pasajeros" in variables:
                    variables["detalles_pasajeros"].set(
                        f"{len(pasajeros_por_cupo)} cupos con información opcional"
                    )
                editor.destroy()

            ttk.Button(
                outer,
                text="Guardar información",
                style="Primary.TButton",
                command=save_passengers,
            ).pack(anchor="e", pady=(14, 0))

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
            if self.role == "CLIENTE" and self.current_module == "reservas":
                if field.key == "id_cliente":
                    existing_value = int(self.employee["id_cliente"])
                elif field.key == "estado" and record is None:
                    existing_value = "POR CONFIRMAR"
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
                if self.role == "CLIENTE" and self.current_module == "reservas" and field.key == "estado":
                    choices = ("POR CONFIRMAR",)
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
                    state="readonly" if self.role == "CLIENTE" else "normal",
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
            elif self.current_module == "reservas" and field.key == "detalles_pasajeros":
                widget = ttk.Button(
                    form,
                    text="Editar info de cupos",
                    style="Secondary.TButton",
                    command=edit_passenger_info,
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

        paquete_total_var: tk.StringVar | None = None
        if self.current_module == "paquetes":
            ttk.Label(
                form,
                text="Total del paquete (CLP/día)",
                background=BACKGROUND,
                foreground=TEXT,
                font=("Segoe UI", 10, "bold"),
            ).grid(row=row_index, column=0, sticky="w", padx=(0, 18), pady=(10, 8))
            paquete_total_var = tk.StringVar(
                value="Configura los servicios del paquete"
            )
            ttk.Label(
                form,
                textvariable=paquete_total_var,
                background=BACKGROUND,
                foreground=SEA_DARK,
                font=("Segoe UI", 10, "bold"),
            ).grid(row=row_index, column=1, sticky="w", pady=(10, 8))
            row_index += 1

            def calcular_total_paquete() -> None:
                if not servicios_en_paquete:
                    paquete_total_var.set(
                        "Configura los servicios del paquete"
                    )
                    return
                try:
                    tariffs = crud_tarifas.listar_tarifas(self.connection)
                    tariff_rows_by_id_local = {
                        int(row["id_tarifa"]): row for row in tariffs
                    }
                    descuento_paquete = Decimal(
                        variables["descuento_porcentaje"].get().strip() or "0"
                    )
                    subtotal = Decimal("0")
                    for service_id, descuento_servicio in (
                        servicios_en_paquete.items()
                    ):
                        service = next(
                            (
                                s
                                for s in servicios_disponibles
                                if int(s["id_servicio"]) == int(service_id)
                            ),
                            None,
                        )
                        if service is None:
                            continue
                        tariff_id = int(service["id_tarifa"])
                        price = Decimal(
                            str(
                                tariff_rows_by_id_local[tariff_id][
                                    "precio_por_dia"
                                ]
                            )
                        )
                        subtotal += crud_reservas.aplicar_descuento_paquete(
                            price,
                            Decimal(str(descuento_servicio or 0)),
                            2,
                        )
                    total_con_descuento = crud_reservas.aplicar_descuento_paquete(
                        subtotal, descuento_paquete, 2
                    )
                    formatted_total = (
                        f"{total_con_descuento:,.2f}"
                        .replace(",", "_")
                        .replace(".", ",")
                        .replace("_", ".")
                    )
                    paquete_total_var.set(
                        f"$ {formatted_total} CLP/día"
                    )
                except (InvalidOperation, ValueError, KeyError):
                    paquete_total_var.set("Revisa los datos ingresados")

            variables["descuento_porcentaje"].trace_add(
                "write", lambda *_args: calcular_total_paquete()
            )
            calcular_total_paquete()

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
                    if _servicio_utilizable(row)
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
                    discount = validar_porcentaje(item_discount_var.get().strip() or "0")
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
            def done_package_services() -> None:
                editor.destroy()
                if self.current_module == "paquetes":
                    calcular_total_paquete()

            ttk.Button(
                actions,
                text="Listo",
                style="Secondary.TButton",
                command=done_package_services,
            ).pack(side="right")
            refresh_package_services()

        form.columnconfigure(1, weight=1)
        form.columnconfigure(2, weight=0)
        left_actions = ttk.Frame(footer, style="App.TFrame")
        left_actions.pack(side="left", fill="x")

        if self.current_module == "servicios":
            ttk.Button(
                left_actions,
                text="Editar cupos por fecha",
                style="Secondary.TButton",
                command=open_capacity_editor,
            ).pack(side="left", padx=(0, 8))
            ttk.Button(
                left_actions,
                text="Configurar destinos",
                style="Secondary.TButton",
                command=open_destinations_editor,
            ).pack(side="left")
        if self.current_module == "paquetes":
            ttk.Button(
                left_actions,
                text="Configurar servicios del paquete",
                style="Secondary.TButton",
                command=open_package_services_editor,
            ).pack(side="left")

        right_actions = ttk.Frame(footer, style="App.TFrame")
        right_actions.pack(side="right")

        ttk.Button(
            right_actions,
            text="Cancelar",
            style="Secondary.TButton",
            command=dialog.destroy,
        ).pack(side="right", padx=(8, 0))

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

            def _format_clp(value: Decimal) -> str:
                """Formatea un monto como moneda chilena: $ 1.234.567,89"""
                try:
                    formatted = f"{value:,.2f}"
                    return formatted.replace(",", "_").replace(".", ",").replace("_", ".")
                except (InvalidOperation, ValueError):
                    return str(value)

            def update_tariff_details() -> None:
                package_id = selected_option_id("package")
                tariff_id = selected_option_id("tariff")
                if package_id is None and tariff_id is None:
                    variables["total_calculado"].set("")
                    return
                try:
                    cupos_raw = variables["cantidad_cupos"].get().strip()
                    cupos_base = int(cupos_raw) if cupos_raw else 1
                    if cupos_base <= 0:
                        cupos_base = 1
                    fecha_inicio_raw = variables["fecha_inicio"].get().strip()
                    start = parse_date(fecha_inicio_raw) if fecha_inicio_raw else date.today()
                    end_raw = variables["fecha_fin"].get().strip()
                    end = parse_date(end_raw) if end_raw else start
                    if end < start:
                        raise ValueError
                    range_dates = [
                        start + timedelta(days=offset)
                        for offset in range((end - start).days + 1)
                    ]
                    fechas = [
                        fecha
                        for fecha in sorted(cupos_reservados_por_fecha)
                        if start <= fecha <= end
                    ] or range_dates
                    service_id = selected_option_id("service")
                    if package_id is not None:
                        package = package_rows_by_id[package_id]
                        package_services = package_services_by_id[package_id]
                        daily_prices: dict[date, Decimal] = {}
                        for fecha in fechas:
                            subtotal = Decimal("0")
                            for item in package_services:
                                item_service_id = int(item["id_servicio"])
                                service_price = Decimal(str(item["tarifa_diaria"]))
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
                    if package_id is not None:
                        package_tariff = (
                            f"$ {daily_prices[fechas[0]]:,.0f} CLP/día"
                            .replace(",", ".")
                        )
                        if variables["id_tarifa"].get() != package_tariff:
                            variables["id_tarifa"].set(package_tariff)
                    cupos_totales = sum(
                        daily_prices[fecha]
                        * cupos_reservados_por_fecha.get(fecha, cupos_base)
                        for fecha in fechas
                    )
                    variables["total_calculado"].set(
                        f"$ {_format_clp(cupos_totales)} CLP"
                    )
                except (ValueError, InvalidOperation):
                    variables["total_calculado"].set("")

            def selected_reservation_services() -> list[int]:
                package_id = selected_option_id("package")
                if package_id is not None:
                    services = package_services_by_id.get(package_id, [])
                    if not services:
                        raise ValueError("El paquete no tiene servicios configurados.")
                    service_ids = [int(service["id_servicio"]) for service in services]
                    for service_id in service_ids:
                        service = service_rows_by_id[service_id]
                        if not service["activo"] or service["id_tarifa"] not in tariff_rows_by_id:
                            raise ValueError(f"{service['nombre']} está inactivo o no tiene una tarifa activa.")
                    return service_ids
                service_id = selected_option_id("service")
                if service_id is None:
                    raise ValueError("Selecciona un servicio o paquete para ver sus cupos.")
                return [service_id]

            def reservation_availability(
                service_ids: list[int], start: date, end: date
            ) -> dict[int, dict[date, int]]:
                reservation_id = int(record["id_reserva"]) if record is not None else None
                result: dict[int, dict[date, int]] = {}
                for service_id in service_ids:
                    name = service_rows_by_id[service_id]["nombre"]
                    try:
                        days = crud_reservas.obtener_disponibilidad_por_fecha(
                            self.connection, service_id, start, end, reservation_id
                        )
                    except (LookupError, ValueError) as exc:
                        raise ValueError(f"{name}: {exc}") from exc
                    result[service_id] = {
                        day["fecha"]: int(day["cupos_disponibles"]) for day in days
                    }
                return result

            def update_availability() -> None:
                nonlocal available_cupos
                available_cupos = None
                try:
                    selected_service_ids = selected_reservation_services()
                    start_raw = variables["fecha_inicio"].get().strip()
                    end_raw = variables["fecha_fin"].get().strip()
                    try:
                        start = parse_date(start_raw)
                        end = parse_date(end_raw) if end_raw else start
                    except ValueError:
                        available_starts = [
                            service_rows_by_id[service_id]["fecha_inicio_disponibilidad"]
                            for service_id in selected_service_ids
                        ]
                        available_ends = [
                            service_rows_by_id[service_id]["fecha_fin_disponibilidad"]
                            for service_id in selected_service_ids
                        ]
                        availability_var.set(
                            "Disponibilidad del servicio/paquete: "
                            f"{max(available_starts):%d-%m-%Y} a "
                            f"{min(available_ends):%d-%m-%Y}\n"
                            "Ingresa las fechas con formato DD-MM-AAAA para ver los cupos."
                        )
                        return

                    by_service = reservation_availability(selected_service_ids, start, end)
                    common_dates = set.intersection(
                        *(set(days) for days in by_service.values())
                    )
                    by_date = {
                        day: min(days[day] for days in by_service.values())
                        for day in sorted(common_dates)
                    }
                    if not by_date:
                        raise ValueError(
                            "Los servicios del paquete no tienen fechas disponibles en común."
                        )
                    available_cupos = min(by_date.values())
                    cantidad_base = max(1, int(variables["cantidad_cupos"].get() or 1))

                    if not cupos_reservados_por_fecha:
                        for fecha in by_date:
                            cupos_reservados_por_fecha[fecha] = cantidad_base
                            cupos_por_fecha_fijados.add(fecha)
                    else:
                        for fecha in by_date:
                            if fecha in cupos_personalizados_por_fecha:
                                continue
                            if fecha in cupos_por_fecha_fijados:
                                cupos_reservados_por_fecha[fecha] = cantidad_base
                    for fecha in tuple(cupos_reservados_por_fecha):
                        if fecha not in by_date:
                            cupos_reservados_por_fecha.pop(fecha)
                            cupos_por_fecha_fijados.discard(fecha)
                            cupos_personalizados_por_fecha.discard(fecha)

                    detalle_lineas = []
                    is_package = selected_option_id("package") is not None
                    for day, available in by_date.items():
                        requested = cupos_reservados_por_fecha.get(day)
                        requested_text = (
                            f"{requested} solicitados"
                            if requested is not None
                            else "no seleccionado"
                        )
                        line = f"{day:%d-%m-%Y}: {available} disponibles · {requested_text}"
                        if is_package:
                            service_counts = ", ".join(
                                f"{service_rows_by_id[service_id]['nombre']}: {days[day]}"
                                for service_id, days in by_service.items()
                            )
                            line += f" ({service_counts})"
                        detalle_lineas.append(line)

                    detalle = "\n".join(detalle_lineas)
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
                    availability_var.set(
                        f"Disponibilidad del servicio/paquete: "
                        f"{start:%d-%m-%Y} a {end:%d-%m-%Y}\n"
                        f"Cupos disponibles por fecha\n{detalle}"
                    )
                    update_tariff_details()
                except (Error, LookupError) as e:
                    available_cupos = None
                    availability_var.set(f"Cupos disponibles: no se pudo consultar ({e})")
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
                lambda *_args: update_availability(),
            )
            variables["fecha_fin"].trace_add(
                "write",
                lambda *_args: update_availability(),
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
            pago_simulado = False
            boleta_reserva_id = None
            try:
                values = {}
                for field in spec.fields:
                    if field.kind == "password":
                        continue
                    if field.key == "total_calculado":
                        continue
                    if field.key == "cantidad_cupos" and cupos_reservados_por_fecha:
                        values[field.key] = max(cupos_reservados_por_fecha.values())
                        continue
                    if (
                        self.current_module == "reservas"
                        and field.key == "id_tarifa"
                        and variables["id_paquete"].get().strip()
                    ):
                        values[field.key] = None
                        continue
                    values[field.key] = _parse_field(
                        field,
                        variables[field.key].get(),
                        role_ids_by_name,
                        option_ids_by_kind.get(field.kind),
                    )
                if self.current_module == "reservas":
                    if values["fecha_fin"] is None:
                        values["fecha_fin"] = values["fecha_inicio"]
                    if values["fecha_fin"] < values["fecha_inicio"]:
                        raise ValueError(
                            "La fecha final no puede ser anterior a la fecha inicial."
                        )
                    service_id = values["id_servicio"]
                    package_id = values["id_paquete"]
                    if self.role == "CLIENTE":
                        if values["id_cliente"] != int(self.employee["id_cliente"]):
                            raise ValueError("Solo puedes crear reservas para tu propio RUT.")
                        values["estado"] = "POR CONFIRMAR"
                    if (service_id is None) == (package_id is None):
                        raise ValueError("Selecciona un servicio individual o un paquete turístico.")
                    fechas = sorted(cupos_reservados_por_fecha)
                    if not fechas:
                        raise ValueError("Selecciona al menos un día para la reserva.")
                    valores_diarios = {
                        fecha: cupos_reservados_por_fecha.get(
                            fecha, int(values["cantidad_cupos"])
                        )
                        if fecha in cupos_por_fecha_fijados
                        else int(values["cantidad_cupos"])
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
                                item_price = Decimal(str(item["tarifa_diaria"]))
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
                    values["pasajeros"] = pasajeros_por_cupo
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
                if self.current_module == "clientes":
                    password = variables["password"].get()
                    confirmation = variables["confirm_password"].get()
                    if values.get("usuario") and record is None and not password:
                        raise ValueError("Ingresa una contraseña para el cliente.")
                    if password != confirmation and (password or confirmation):
                        raise ValueError("Las contraseñas no coinciden.")
                    values["password"] = password or None

                if record is None:
                    if self.current_module == "reservas" and values["estado"] in {"POR CONFIRMAR", "CONFIRMADA"}:
                        pendientes = crud_reservas.obtener_reservas_sin_pagar(
                            self.connection, int(values["id_cliente"])
                        )
                        if pendientes:
                            raise ValueError(
                                "El cliente tiene una reserva POR CONFIRMAR sin pagar. "
                                "Debe pagarla antes de realizar otra reserva. "
                                "Seleccione la reserva pendiente y use «Pagar»."
                            )
                        medio = self._seleccionar_medio_pago(dialog, values["total_calculado"])
                        if medio:
                            es_cliente = self.role == "CLIENTE"
                            values["medio_pago"] = medio
                            values["tipo_pagador"] = "CLIENTE" if es_cliente else "EMPLEADO"
                            values["id_empleado_pago"] = None if es_cliente else int(self.employee["id_empleado"])
                            values["monto_esperado_pago"] = values["total_calculado"]
                            pago_simulado = True
                        elif values["estado"] == "CONFIRMADA":
                            values["estado"] = "POR CONFIRMAR"
                            messagebox.showinfo("Reserva pendiente", "Sin un pago, la reserva quedará POR CONFIRMAR.", parent=dialog)
                    new_id = self.operaciones_modulos[self.current_module].crear(
                        self.connection, **values
                    )
                    if pago_simulado:
                        boleta_reserva_id = new_id
                    result_message = f"Registro creado con ID {new_id}."
                else:
                    record_id = int(record[spec.id_field])
                    self.operaciones_modulos[self.current_module].actualizar(
                        self.connection, record_id, **values
                    )
                    result_message = "Cambios guardados."
            except (Error, LookupError, ValueError, InvalidOperation) as exc:
                messagebox.showerror("No se pudo guardar", str(exc), parent=dialog)
                return

            if self.current_module == "usuarios":
                variables["password"].set("")
                variables["confirm_password"].set("")
            if self.current_module == "clientes":
                variables["password"].set("")
                variables["confirm_password"].set("")
            dialog.destroy()
            self._refresh()
            self.status.set(result_message)
            if boleta_reserva_id is not None:
                try:
                    pago = crud_pagos.obtener_pago(self.connection, boleta_reserva_id)
                    if pago:
                        self._mostrar_boleta_simulada(pago)
                except Error as exc:
                    messagebox.showwarning("Reserva guardada", f"El pago se registró, pero no se pudo abrir la boleta: {exc}", parent=self.root)

        ttk.Button(
            right_actions,
            text="Guardar",
            style="Primary.TButton",
            command=save,
        ).pack(side="right", padx=(0, 8))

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
