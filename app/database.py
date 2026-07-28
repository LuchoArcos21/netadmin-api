import bcrypt
import json
import os
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv("DATABASE_URL", "data/netadmin.db")
Path(os.path.dirname(DB_PATH) or ".").mkdir(parents=True, exist_ok=True)
_conn_lock = threading.RLock()


def _connect_db():
    return sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)


def _row_to_dict(row):
    if row is None:
        return None
    data = dict(row)
    if data.get("puertos_abiertos") is not None:
        try:
            data["puertos_abiertos"] = json.loads(data["puertos_abiertos"])
        except (json.JSONDecodeError, TypeError):
            data["puertos_abiertos"] = []
    else:
        data["puertos_abiertos"] = []
    return data


def _execute(query, params=None, commit=False):
    params = params or ()
    with _conn_lock, _connect_db() as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(query, params)
        if commit:
            conn.commit()
        rows = cursor.fetchall()
    return rows


def _execute_one(query, params=None, commit=False):
    params = params or ()
    with _conn_lock, _connect_db() as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(query, params)
        if commit:
            conn.commit()
        row = cursor.fetchone()
    return row


def _now_iso():
    return datetime.utcnow().isoformat(sep=" ")


def crear_tablas():
    _execute(
        """
        CREATE TABLE IF NOT EXISTS dispositivos (
            ip TEXT PRIMARY KEY,
            hostname TEXT,
            mac TEXT,
            tipo TEXT,
            sistema TEXT,
            estado TEXT,
            puertos_abiertos TEXT,
            created_at TEXT,
            updated_at TEXT
        )
        """,
        commit=True,
    )
    _execute(
        """
        CREATE TABLE IF NOT EXISTS usuarios (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            rol TEXT NOT NULL,
            created_at TEXT
        )
        """,
        commit=True,
    )
    _execute(
        """
        CREATE TABLE IF NOT EXISTS eventos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tipo TEXT,
            descripcion TEXT,
            origen TEXT,
            datos TEXT,
            created_at TEXT
        )
        """,
        commit=True,
    )
    _execute(
        """
        CREATE TABLE IF NOT EXISTS historial (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip TEXT,
            snapshot TEXT,
            cambios TEXT,
            tipo TEXT,
            created_at TEXT
        )
        """,
        commit=True,
    )


def obtener_dispositivo(ip):
    row = _execute_one("SELECT * FROM dispositivos WHERE ip = ?", (ip,))
    return _row_to_dict(row)


def listar_dispositivos():
    rows = _execute("SELECT * FROM dispositivos ORDER BY ip")
    return [_row_to_dict(row) for row in rows]


def buscar_por_tipo(tipo):
    rows = _execute("SELECT * FROM dispositivos WHERE tipo = ? ORDER BY ip", (tipo,))
    return [_row_to_dict(row) for row in rows]


def buscar_por_estado(estado):
    rows = _execute("SELECT * FROM dispositivos WHERE estado = ? ORDER BY ip", (estado,))
    return [_row_to_dict(row) for row in rows]


def guardar_dispositivo(dispositivo, origen="manual"):
    existente = obtener_dispositivo(dispositivo["ip"])
    puertos_abiertos = json.dumps(dispositivo.get("puertos_abiertos") or [])
    ahora = _now_iso()

    if existente:
        cambios = {}
        for clave, valor in dispositivo.items():
            if clave == "ip":
                continue
            antiguo = existente.get(clave)
            nuevo = valor if valor is not None else antiguo
            if antiguo != nuevo:
                cambios[clave] = {"antes": antiguo, "después": nuevo}

        _execute(
            """
            UPDATE dispositivos SET hostname = ?, mac = ?, tipo = ?, sistema = ?, estado = ?, puertos_abiertos = ?, updated_at = ? WHERE ip = ?
            """,
            (
                dispositivo.get("hostname"),
                dispositivo.get("mac"),
                dispositivo.get("tipo"),
                dispositivo.get("sistema"),
                dispositivo.get("estado"),
                puertos_abiertos,
                ahora,
                dispositivo["ip"],
            ),
            commit=True,
        )
        resultado = obtener_dispositivo(dispositivo["ip"])
        registrar_evento(
            "dispositivo_actualizado",
            f"Dispositivo {dispositivo['ip']} actualizado mediante {origen}.",
            origen=origen,
            datos=json.dumps({"dispositivo": resultado, "cambios": cambios}, ensure_ascii=False),
        )
        guardar_historial(dispositivo["ip"], resultado, cambios, tipo="actualizacion")
        return resultado

    _execute(
        """
        INSERT INTO dispositivos (ip, hostname, mac, tipo, sistema, estado, puertos_abiertos, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            dispositivo["ip"],
            dispositivo.get("hostname"),
            dispositivo.get("mac"),
            dispositivo.get("tipo"),
            dispositivo.get("sistema"),
            dispositivo.get("estado"),
            puertos_abiertos,
            ahora,
            ahora,
        ),
        commit=True,
    )
    resultado = obtener_dispositivo(dispositivo["ip"])
    registrar_evento(
        "dispositivo_agregado",
        f"Dispositivo {dispositivo['ip']} agregado mediante {origen}.",
        origen=origen,
        datos=json.dumps({"dispositivo": resultado}, ensure_ascii=False),
    )
    guardar_historial(dispositivo["ip"], resultado, {"nuevo": resultado}, tipo="creacion")
    return resultado


def actualizar_dispositivo(ip, cambios):
    dispositivo = obtener_dispositivo(ip)
    if dispositivo is None:
        return None
    dispositivo_actualizado = dispositivo.copy()
    for clave, valor in cambios.items():
        if valor is not None:
            dispositivo_actualizado[clave] = valor

    return guardar_dispositivo(dispositivo_actualizado, origen="actualizacion")


def eliminar_dispositivo(ip):
    dispositivo = obtener_dispositivo(ip)
    if not dispositivo:
        return False
    _execute("DELETE FROM dispositivos WHERE ip = ?", (ip,), commit=True)
    registrar_evento(
        "dispositivo_eliminado",
        f"Dispositivo {ip} eliminado.",
        origen="manual",
        datos=json.dumps({"dispositivo": dispositivo}, ensure_ascii=False),
    )
    guardar_historial(ip, dispositivo, {"eliminado": dispositivo}, tipo="eliminacion")
    return True


def crear_usuario(username, password, rol="admin"):
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    ahora = _now_iso()
    _execute(
        "INSERT OR REPLACE INTO usuarios (username, password_hash, rol, created_at) VALUES (?, ?, ?, ?)",
        (username, password_hash, rol, ahora),
        commit=True,
    )


def obtener_usuario(username):
    row = _execute_one("SELECT username, password_hash, rol FROM usuarios WHERE username = ?", (username,))
    return dict(row) if row else None


def obtener_eventos(tipo=None, limite=100):
    if tipo:
        rows = _execute("SELECT * FROM eventos WHERE tipo = ? ORDER BY created_at DESC LIMIT ?", (tipo, limite))
    else:
        rows = _execute("SELECT * FROM eventos ORDER BY created_at DESC LIMIT ?", (limite,))
    return [dict(row) for row in rows]


def obtener_historial(ip=None, limite=100):
    if ip:
        rows = _execute("SELECT * FROM historial WHERE ip = ? ORDER BY created_at DESC LIMIT ?", (ip, limite))
    else:
        rows = _execute("SELECT * FROM historial ORDER BY created_at DESC LIMIT ?", (limite,))
    resultados = [dict(row) for row in rows]
    for item in resultados:
        try:
            item["snapshot"] = json.loads(item["snapshot"])
        except (TypeError, json.JSONDecodeError):
            item["snapshot"] = {}
        try:
            item["cambios"] = json.loads(item["cambios"])
        except (TypeError, json.JSONDecodeError):
            item["cambios"] = item.get("cambios")
    return resultados


def comparar_registros_historial(ip, id_a=None, id_b=None):
    registros = obtener_historial(ip, limite=100)
    if len(registros) < 2:
        return {
            "mensaje": "No hay suficientes registros para comparar.",
            "registros": registros,
        }
    if id_a is None or id_b is None:
        return {
            "registro_a": registros[0],
            "registro_b": registros[1],
            "diferencias": _diferencias(registros[0]["snapshot"], registros[1]["snapshot"]),
        }
    registro_a = next((r for r in registros if r["id"] == id_a), None)
    registro_b = next((r for r in registros if r["id"] == id_b), None)
    if registro_a is None or registro_b is None:
        raise ValueError("No se encontraron ambos registros para comparar.")
    return {
        "registro_a": registro_a,
        "registro_b": registro_b,
        "diferencias": _diferencias(registro_a["snapshot"], registro_b["snapshot"]),
    }


def _diferencias(snapshot_a, snapshot_b):
    diferencias = {}
    claves = set(snapshot_a.keys()) | set(snapshot_b.keys())
    for clave in claves:
        antes = snapshot_a.get(clave)
        despues = snapshot_b.get(clave)
        if antes != despues:
            diferencias[clave] = {"antes": antes, "despues": despues}
    return diferencias


def registrar_evento(tipo, descripcion, origen=None, datos=None):
    ahora = _now_iso()
    _execute(
        "INSERT INTO eventos (tipo, descripcion, origen, datos, created_at) VALUES (?, ?, ?, ?, ?)",
        (tipo, descripcion, origen, json.dumps(datos, ensure_ascii=False) if datos is not None else None, ahora),
        commit=True,
    )
    return True


def guardar_historial(ip, snapshot, cambios, tipo="actualizacion"):
    ahora = _now_iso()
    _execute(
        "INSERT INTO historial (ip, snapshot, cambios, tipo, created_at) VALUES (?, ?, ?, ?, ?)",
        (
            ip,
            json.dumps(snapshot, ensure_ascii=False),
            json.dumps(cambios, ensure_ascii=False),
            tipo,
            ahora,
        ),
        commit=True,
    )


def inicializar_bd():
    crear_tablas()
    admin_username = os.getenv("ADMIN_USER", "admin")
    admin_password = os.getenv("ADMIN_PASSWORD", "admin123")
    if not obtener_usuario(admin_username):
        crear_usuario(admin_username, admin_password)
        registrar_evento("usuario_creado", f"Usuario administrador {admin_username} creado.")
