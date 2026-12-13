"""Validación común para porcentajes de descuento."""

from decimal import Decimal, InvalidOperation


def validar_porcentaje(valor: object, etiqueta: str = "El descuento") -> Decimal:
    try:
        porcentaje = Decimal(str(valor))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"{etiqueta} debe ser un porcentaje entre 0 y 100.") from exc
    if not porcentaje.is_finite() or not Decimal("0") <= porcentaje <= Decimal("100"):
        raise ValueError(f"{etiqueta} debe ser un porcentaje entre 0 y 100.")
    return porcentaje
