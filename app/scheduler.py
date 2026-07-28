import json
import os
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from app.database import registrar_evento
from app.escaner import escanear_red
from app.inventario import agregar_dispositivo

scheduler = BackgroundScheduler(timezone="UTC")


def _trabajo_escaneo():
    red = os.getenv("SCHEDULE_NETWORK", "192.168.1.0/24")
    try:
        equipos = escanear_red(red)
        for equipo in equipos:
            agregar_dispositivo(equipo)
        registrar_evento(
            "escaneo_programado",
            f"Escaneo automático completado para {red}. {len(equipos)} equipos detectados.",
            datos=json.dumps({"red": red, "detectados": len(equipos)}),
        )
    except Exception as error:
        registrar_evento(
            "escaneo_error",
            f"Error en escaneo automático para {red}: {error}",
            datos=json.dumps({"red": red, "error": str(error)}),
        )


def iniciar_programador():
    if scheduler.running:
        return
    intervalo = int(os.getenv("SCHEDULE_INTERVAL_MINUTES", "30"))
    scheduler.add_job(_trabajo_escaneo, "interval", minutes=intervalo, next_run_time=datetime.utcnow())
    scheduler.start()
    registrar_evento("programador_iniciado", f"Programador iniciado con intervalo de {intervalo} minutos.")


def detener_programador():
    if scheduler.running:
        scheduler.shutdown(wait=False)
        registrar_evento("programador_detenido", "Programador de escaneo automático detenido.")


def obtener_estado_programador():
    return {
        "activa": scheduler.running,
        "intervalo_minutos": int(os.getenv("SCHEDULE_INTERVAL_MINUTES", "30")),
        "red": os.getenv("SCHEDULE_NETWORK", "192.168.1.0/24"),
    }
