from pydantic import BaseModel
from typing import Optional


class Dispositivo(BaseModel):
    ip: str
    hostname: Optional[str] = "desconocido"
    mac: Optional[str] = "desconocida"
    tipo: Optional[str] = "desconocido"
    sistema: Optional[str] = "desconocido"
    estado: Optional[str] = "activo"
    puertos_abiertos: Optional[list] = None


class DispositivoUpdate(BaseModel):
    """Modelo para actualizar parcialmente un dispositivo (usado en PUT)."""
    hostname: Optional[str] = None
    mac: Optional[str] = None
    tipo: Optional[str] = None
    sistema: Optional[str] = None
    estado: Optional[str] = None


class ComandoRed(BaseModel):
    ip: str
    username: str
    password: str
    secret: Optional[str] = ""
    device_type: str = "cisco_ios"
    comando: str


class ComandoLinux(BaseModel):
    ip: str
    username: str
    password: str
    comando: str
