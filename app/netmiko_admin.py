"""
Administración de equipos de red (Cisco y similares) vía Netmiko (SSH).

Comandos Cisco de ejemplo:
    show ip interface brief
    show version
    show running-config
    show vlan brief
    show interfaces status
    show cdp neighbors
"""

from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoAuthenticationException, NetmikoTimeoutException


def ejecutar_comando_red(ip, username, password, secret, device_type, comando):
    dispositivo = {
        "device_type": device_type,
        "host": ip,
        "username": username,
        "password": password,
        "secret": secret,
    }

    try:
        conexion = ConnectHandler(**dispositivo)
    except NetmikoAuthenticationException:
        return "ERROR: credenciales inválidas para el equipo de red."
    except NetmikoTimeoutException:
        return "ERROR: tiempo de espera agotado al conectar con el equipo."
    except Exception as error:
        return f"ERROR: {error}"

    try:
        if secret:
            conexion.enable()
        salida = conexion.send_command(comando)
    finally:
        conexion.disconnect()

    return salida
