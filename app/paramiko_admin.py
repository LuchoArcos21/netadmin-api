"""
Administración de equipos Linux vía Paramiko (SSH).

Comandos Linux de ejemplo:
    hostname
    uptime
    df -h
    free -m
    ip a
    cat /etc/os-release
    systemctl status ssh
"""

import paramiko


def ejecutar_comando_linux(ip, username, password, comando):
    cliente = paramiko.SSHClient()
    cliente.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    try:
        cliente.connect(
            hostname=ip,
            username=username,
            password=password,
            timeout=10,
        )
    except paramiko.AuthenticationException:
        return "ERROR: credenciales inválidas."
    except (paramiko.SSHException, OSError) as error:
        return f"ERROR: no fue posible conectar - {error}"

    try:
        stdin, stdout, stderr = cliente.exec_command(comando)
        salida = stdout.read().decode()
        error = stderr.read().decode()
    finally:
        cliente.close()

    if error:
        return error
    return salida
