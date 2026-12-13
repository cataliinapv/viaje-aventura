# Exportación de vistas y tablas a Excel/CSV.

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from tkinter import filedialog, messagebox
from tkinter.ttk import Treeview
from typing import Any

from mysql.connector import MySQLConnection


TABLAS_EXPORTABLES = frozenset(
    {
        "auditoria_reservas",
        "clientes",
        "cupos_asignados",
        "destinos",
        "empleados",
        "paquetes_turisticos",
        "paquetes_turisticos_servicios",
        "reservas",
        "reservas_cupos_fecha",
        "reservas_cupos_personas",
        "reservas_paquetes_servicios",
        "roles",
        "servicios_destinos",
        "servicios_turisticos",
        "servicios_turisticos_cupos_fecha",
        "tarifas",
    }
)

COLUMNAS_CONFIDENCIALES = frozenset({
    "password", "password_hash", "respuesta_seguridad", "respuesta_seguridad_hash",
    "token", "token_hash",
})


def _valor_csv(valor: Any) -> Any:
    if isinstance(valor, str) and valor.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + valor
    return valor


def _ruta_salida(parent: Any = None, nombre_sugerido: str = "vista.csv") -> Path | None:
    seleccion = filedialog.asksaveasfilename(
        parent=parent,
        title="Guardar vista como Excel",
        initialfile=Path(nombre_sugerido).with_suffix(".xlsx").name,
        defaultextension=".xlsx",
        filetypes=(("Archivo Excel", "*.xlsx"), ("Archivos CSV", "*.csv"), ("Todos los archivos", "*.*")),
    )
    return Path(seleccion) if seleccion else None


def exportar_filas_csv(
    columnas: Sequence[str],
    filas: Iterable[Mapping[str, Any] | Sequence[Any]],
    destino: str | Path,
) -> Path:
    """Exporta filas a CSV UTF-8 con BOM para abrirlas correctamente en Excel."""
    ruta = Path(destino)
    if ruta.suffix.lower() != ".csv":
        ruta = ruta.with_suffix(".csv")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    nombres = [str(columna) for columna in columnas]
    with ruta.open("w", newline="", encoding="utf-8-sig") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(nombres)
        for fila in filas:
            if isinstance(fila, Mapping):
                escritor.writerow([_valor_csv(fila.get(columna, "")) for columna in nombres])
            else:
                escritor.writerow([_valor_csv(valor) for valor in fila])
    return ruta


def exportar_treeview_csv(
    tree: Treeview,
    parent: Any = None,
    nombre_sugerido: str = "vista.csv",
) -> Path | None:
    """Guarda todas las filas actualmente visibles de un Treeview."""
    columnas = list(tree["columns"])
    encabezados = [str(tree.heading(columna, "text") or columna) for columna in columnas]
    filas = ([tree.set(item, columna) for columna in columnas] for item in tree.get_children())
    destino = _ruta_salida(parent or tree, nombre_sugerido)
    if destino is None:
        return None
    ruta = exportar_filas_csv(encabezados, filas, destino)
    if parent is not None:
        messagebox.showinfo("Exportación completada", f"La vista se guardó en:\n{ruta}", parent=parent)
    return ruta


def exportar_filas_excel(
    columnas: Sequence[str],
    filas: Iterable[Mapping[str, Any] | Sequence[Any]],
    destino: str | Path,
    nombre_hoja: str = "Vista",
) -> Path:
    """Exporta una vista a XLSX con encabezados, filtros y anchos legibles."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError as exc:
        raise RuntimeError(
            "Para exportar a Excel instala la dependencia openpyxl: "
            "python -m pip install openpyxl"
        ) from exc

    ruta = Path(destino)
    if ruta.suffix.lower() != ".xlsx":
        ruta = ruta.with_suffix(".xlsx")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    nombres = [str(columna) for columna in columnas]
    libro = Workbook()
    hoja = libro.active
    hoja.title = (nombre_hoja or "Vista")[:31]
    hoja.append(nombres)
    for celda in hoja[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="21877D")
    for fila in filas:
        if isinstance(fila, Mapping):
            hoja.append([fila.get(columna, "") for columna in nombres])
        else:
            hoja.append(list(fila))
        for celda in hoja[hoja.max_row]:
            if isinstance(celda.value, str):
                celda.data_type = "s"
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = hoja.dimensions
    for indice, columna in enumerate(hoja.columns, start=1):
        ancho = min(max(len(str(celda.value or "")) for celda in columna) + 2, 45)
        hoja.column_dimensions[get_column_letter(indice)].width = max(ancho, 12)
    libro.save(ruta)
    return ruta


def exportar_treeview_excel(
    tree: Treeview,
    parent: Any = None,
    nombre_sugerido: str = "vista.xlsx",
) -> Path | None:
    """Guarda en Excel todas las filas actualmente visibles del Treeview."""
    columnas = list(tree["columns"])
    encabezados = [str(tree.heading(columna, "text") or columna) for columna in columnas]
    filas = ([tree.set(item, columna) for columna in columnas] for item in tree.get_children())
    destino = _ruta_salida(parent or tree, nombre_sugerido)
    if destino is None:
        return None
    try:
        ruta = exportar_filas_excel(encabezados, filas, destino, nombre_sugerido)
    except RuntimeError as exc:
        if parent is not None:
            messagebox.showerror("Falta una dependencia", str(exc), parent=parent)
        raise
    if parent is not None:
        messagebox.showinfo("Exportación completada", f"La vista se guardó en:\n{ruta}", parent=parent)
    return ruta


def exportar_tabla_csv(
    connection: MySQLConnection,
    tabla: str,
    destino: str | Path,
    parent: Any = None,
) -> Path:
    """Exporta una tabla permitida sin aceptar nombres SQL arbitrarios."""
    if tabla not in TABLAS_EXPORTABLES:
        raise ValueError(f"La tabla «{tabla}» no está autorizada para exportación.")
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(f"SELECT * FROM `{tabla}`")
        filas = cursor.fetchall()
        columnas = [columna[0] for columna in cursor.description
                    if columna[0].lower() not in COLUMNAS_CONFIDENCIALES]
    finally:
        cursor.close()
    ruta = exportar_filas_csv(columnas, filas, destino)
    if parent is not None:
        messagebox.showinfo("Exportación completada", f"La tabla se guardó en:\n{ruta}", parent=parent)
    return ruta
