"""Formato de los RUT ingresados y presentación de documentos históricos."""

import re


FORMATO_RUT = "XX.XXX.XXX-X o X.XXX.XXX-X"
_RUT = re.compile(r"[0-9]{1,2}\.[0-9]{3}\.[0-9]{3}-[0-9Kk]")
_RUT_HISTORICO = re.compile(r"([0-9]{1,2})\.?([0-9]{3})\.?([0-9]{3})-?([0-9Kk])")


def validar_rut(valor: str) -> str:
    if not isinstance(valor, str) or not _RUT.fullmatch(valor.strip()):
        raise ValueError(f"Ingresa el RUT con puntos y guion ({FORMATO_RUT}).")
    return valor.strip().upper()


def mostrar_rut_guardado(valor: str) -> str:
    partes = _RUT_HISTORICO.fullmatch(valor.strip())
    if not partes:
        return valor
    inicio, medio, fin, dv = partes.groups()
    return f"{inicio}.{medio}.{fin}-{dv.upper()}"


def rut_de_pasajero(valor: str, numero_cupo: int) -> str | None:
    if not valor.strip():
        return None
    try:
        return validar_rut(valor)
    except ValueError as exc:
        raise ValueError(f"Cupo {numero_cupo}: {exc}") from exc
