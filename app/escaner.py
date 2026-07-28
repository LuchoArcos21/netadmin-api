"""
Escáner básico de red.

- hacer_ping: detecta si un host está activo.
- obtener_mac: intenta leer la MAC desde la tabla ARP del sistema (solo
  funciona de forma confiable si el host está en la misma subred local).
- escanear_puertos: prueba un conjunto de puertos comunes por TCP connect.
- clasificar_dispositivo: heurística simple basada en puertos abiertos.
- escanear_red: combina todo lo anterior para producir el inventario.
"""

import ipaddress
import platform
import re
import socket
import subprocess

PUERTOS_COMUNES = [21, 22, 23, 25, 53, 80, 135, 139, 161, 443, 445, 515, 631, 3389, 8080, 9100]

PUERTO_A_PISTA = {
    22: "servidor",
    23: "router",
    80: "servidor",
    443: "servidor",
    161: "router",
    515: "impresora",
    631: "impresora",
    9100: "impresora",
    3389: "pc",
    445: "pc",
    139: "pc",
}


def hacer_ping(ip: str) -> bool:
    sistema = platform.system().lower()
    if sistema == "windows":
        comando = ["ping", "-n", "1", "-w", "1000", ip]
    else:
        comando = ["ping", "-c", "1", "-W", "1", ip]

    try:
        resultado = subprocess.run(
            comando,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3,
        )
        return resultado.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False


def obtener_mac(ip: str) -> str:
    """Intenta obtener la MAC desde la tabla ARP local. Best-effort."""
    sistema = platform.system().lower()
    try:
        if sistema == "windows":
            salida = subprocess.run(["arp", "-a", ip], capture_output=True, text=True, timeout=3).stdout
            match = re.search(r"([0-9A-Fa-f]{2}-){5}[0-9A-Fa-f]{2}", salida)
        else:
            salida = subprocess.run(["arp", "-n", ip], capture_output=True, text=True, timeout=3).stdout
            match = re.search(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", salida)
        if match:
            return match.group(0)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return "pendiente"


def escanear_puertos(ip: str, puertos=None, timeout=0.3) -> list:
    puertos = puertos or PUERTOS_COMUNES
    abiertos = []
    for puerto in puertos:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            try:
                if s.connect_ex((ip, puerto)) == 0:
                    abiertos.append(puerto)
            except socket.error:
                pass
    return abiertos


def clasificar_dispositivo(ip: str, puertos_abiertos: list) -> str:
    if not puertos_abiertos:
        return "desconocido"
    if ip.endswith(".1") or ip.endswith(".254"):
        if 23 in puertos_abiertos or 161 in puertos_abiertos:
            return "router"
    for puerto in puertos_abiertos:
        if puerto in PUERTO_A_PISTA:
            return PUERTO_A_PISTA[puerto]
    return "desconocido"


def obtener_hostname(ip: str) -> str:
    try:
        return socket.gethostbyaddr(ip)[0]
    except (socket.herror, socket.gaierror, socket.timeout):
        return "desconocido"


def escanear_red(red: str) -> list:
    dispositivos = []
    red_objeto = ipaddress.ip_network(red, strict=False)

    for ip in red_objeto.hosts():
        ip_texto = str(ip)
        if hacer_ping(ip_texto):
            puertos_abiertos = escanear_puertos(ip_texto)
            dispositivos.append({
                "ip": ip_texto,
                "hostname": obtener_hostname(ip_texto),
                "mac": obtener_mac(ip_texto),
                "tipo": clasificar_dispositivo(ip_texto, puertos_abiertos),
                "sistema": "desconocido",
                "estado": "activo",
                "puertos_abiertos": puertos_abiertos,
            })

    return dispositivos
