"""
Módulo de inventario persistente en SQLite.
Mantiene compatibilidad con los mismos endpoints existentes.
"""

from app import database


def agregar_dispositivo(dispositivo: dict, origen: str = "manual") -> dict:
    """Agrega o actualiza un dispositivo mediante la base de datos."""
    return database.guardar_dispositivo(dispositivo, origen=origen)


def listar_dispositivos() -> list:
    return database.listar_dispositivos()


def buscar_dispositivo(ip: str):
    return database.obtener_dispositivo(ip)


def buscar_por_tipo(tipo: str) -> list:
    return database.buscar_por_tipo(tipo)


def buscar_por_estado(estado: str) -> list:
    return database.buscar_por_estado(estado)


def actualizar_dispositivo(ip: str, cambios: dict):
    return database.actualizar_dispositivo(ip, cambios)


def eliminar_dispositivo(ip: str) -> bool:
    return database.eliminar_dispositivo(ip)
