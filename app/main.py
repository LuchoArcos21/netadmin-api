from datetime import datetime, timedelta
from typing import Any, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.security import OAuth2PasswordRequestForm

from app.auth import Token, authenticate_user, create_access_token, get_current_active_user
from app.database import (
    comparar_registros_historial,
    inicializar_bd,
    obtener_eventos,
    obtener_historial,
    registrar_evento,
)
from app.exportador import exportar_json, exportar_yaml, exportar_xml
from app.escaner import escanear_red
from app.inventario import (
    agregar_dispositivo,
    buscar_dispositivo,
    buscar_por_estado,
    buscar_por_tipo,
    listar_dispositivos,
    actualizar_dispositivo,
    eliminar_dispositivo,
)
from app.modelos import ComandoLinux, ComandoRed, Dispositivo, DispositivoUpdate
from app.netmiko_admin import ejecutar_comando_red
from app.paramiko_admin import ejecutar_comando_linux
from app.notifications import enviar_alertas
from app.reportes import generar_reporte_inventario_pdf
from app.scheduler import iniciar_programador, obtener_estado_programador

app = FastAPI(
    title="NetAdmin API",
    description="Sistema automatizado de inventario y administración de red",
    version="1.0",
)

app_start_time = datetime.utcnow()

templates = Jinja2Templates(directory="app/templates")


@app.on_event("startup")
def startup_event():
    inicializar_bd()
    iniciar_programador()


@app.exception_handler(Exception)
async def manejador_errores_generales(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": f"Error interno del servidor: {exc}"},
    )


@app.get("/")
def inicio():
    return {"mensaje": "NetAdmin API funcionando correctamente"}


@app.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    usuario = authenticate_user(form_data.username, form_data.password)
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña inválida",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token({"sub": usuario.username})
    return {"access_token": access_token, "token_type": "bearer"}


@app.get("/dispositivos")
def obtener_dispositivos(
    tipo: Optional[str] = Query(None, description="Filtrar por tipo de dispositivo"),
    estado: Optional[str] = Query(None, description="Filtrar por estado (activo/inactivo)"),
):
    if tipo:
        return buscar_por_tipo(tipo)
    if estado:
        return buscar_por_estado(estado)
    return listar_dispositivos()


@app.get("/dispositivos/{ip}")
def obtener_dispositivo(ip: str):
    dispositivo = buscar_dispositivo(ip)
    if dispositivo is None:
        raise HTTPException(status_code=404, detail="Dispositivo no encontrado")
    return dispositivo


@app.post("/dispositivos", status_code=201)
def crear_dispositivo(dispositivo: Dispositivo, current_user: Any = Depends(get_current_active_user)):
    resultado = agregar_dispositivo(dispositivo.dict(), origen="manual")
    registrar_evento("dispositivo_creado", f"Dispositivo {resultado['ip']} creado por {current_user.username}.")
    enviar_alertas(f"Se creó el dispositivo {resultado['ip']} por {current_user.username}.")
    return {"mensaje": "Dispositivo agregado correctamente", "dispositivo": resultado}


@app.put("/dispositivos/{ip}")
def modificar_dispositivo(
    ip: str,
    cambios: DispositivoUpdate,
    current_user: Any = Depends(get_current_active_user),
):
    actualizado = actualizar_dispositivo(ip, cambios.dict())
    if actualizado is None:
        raise HTTPException(status_code=404, detail="Dispositivo no encontrado")
    registrar_evento("dispositivo_actualizado", f"Dispositivo {ip} actualizado por {current_user.username}.")
    enviar_alertas(f"Dispositivo {ip} actualizado por {current_user.username}.")
    return {"mensaje": "Dispositivo actualizado correctamente", "dispositivo": actualizado}


@app.delete("/dispositivos/{ip}")
def borrar_dispositivo(ip: str, current_user: Any = Depends(get_current_active_user)):
    eliminado = eliminar_dispositivo(ip)
    if not eliminado:
        raise HTTPException(status_code=404, detail="Dispositivo no encontrado")
    registrar_evento("dispositivo_eliminado", f"Dispositivo {ip} eliminado por {current_user.username}.")
    enviar_alertas(f"Dispositivo {ip} eliminado por {current_user.username}.")
    return {"mensaje": "Dispositivo eliminado correctamente"}


@app.post("/escanear")
def escanear(red: str, current_user: Any = Depends(get_current_active_user)):
    try:
        resultado = escanear_red(red)
    except ValueError:
        raise HTTPException(status_code=400, detail="Formato de red inválido. Usa notación CIDR, ej. 192.168.1.0/24")

    for dispositivo in resultado:
        agregar_dispositivo(dispositivo, origen="escanear")
    registrar_evento("red_escanada", f"Red {red} escaneada por {current_user.username}.", datos=str(resultado))
    enviar_alertas(f"Escaneo automático solicitado por {current_user.username} detectó {len(resultado)} dispositivos en {red}.")
    return {
        "red": red,
        "equipos_detectados": len(resultado),
        "dispositivos": resultado,
    }


@app.post("/red/comando")
def comando_equipo_red(
    datos: ComandoRed, current_user: Any = Depends(get_current_active_user)
):
    salida = ejecutar_comando_red(
        datos.ip, datos.username, datos.password, datos.secret, datos.device_type, datos.comando
    )
    registrar_evento("comando_red", f"Comando ejecutado en {datos.ip} por {current_user.username}.")
    return {"ip": datos.ip, "comando": datos.comando, "salida": salida}


@app.post("/linux/comando")
def comando_linux(
    datos: ComandoLinux, current_user: Any = Depends(get_current_active_user)
):
    salida = ejecutar_comando_linux(datos.ip, datos.username, datos.password, datos.comando)
    registrar_evento("comando_linux", f"Comando Linux ejecutado en {datos.ip} por {current_user.username}.")
    return {"ip": datos.ip, "comando": datos.comando, "salida": salida}


@app.get("/exportar")
def exportar(current_user: Any = Depends(get_current_active_user)):
    datos = listar_dispositivos()

    exportar_json(datos)
    exportar_yaml(datos)
    exportar_xml({"dispositivos": datos})

    registrar_evento("exportacion_inventario", f"Exportación de inventario solicitada por {current_user.username}.")
    enviar_alertas(f"Exportación de inventario realizada por {current_user.username}.")
    return {"mensaje": "Inventario exportado correctamente", "formatos": ["JSON", "YAML", "XML"]}


def _parse_fecha(texto: Optional[str]):
    try:
        return datetime.fromisoformat(texto)
    except Exception:
        return None


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    dispositivos = listar_dispositivos()
    eventos = obtener_eventos(limite=50)
    historial = obtener_historial(limite=10)

    tipos = {}
    for dispositivo in dispositivos:
        tipo = dispositivo.get("tipo") or "desconocido"
        if not isinstance(tipo, (str, int, float, bool)):
            tipo = str(tipo)
        tipos[tipo] = tipos.get(tipo, 0) + 1

    total_dispositivos = len(dispositivos)
    dispositivos_activos = sum(1 for d in dispositivos if str(d.get("estado")).lower() == "activo")
    eventos_hoy = sum(
        1
        for e in eventos
        if _parse_fecha(e.get("created_at")) and _parse_fecha(e.get("created_at")).date() == datetime.utcnow().date()
    )
    escaneos_24h = sum(
        1
        for e in eventos
        if e.get("tipo") in {"escaneo_programado", "programador_iniciado", "escaneo_error"}
        and _parse_fecha(e.get("created_at"))
        and _parse_fecha(e.get("created_at")).timestamp() >= (datetime.utcnow() - timedelta(hours=24)).timestamp()
    )

    dispositivos_recientes = sorted(
        dispositivos,
        key=lambda d: _parse_fecha(d.get("created_at")) or datetime.min,
        reverse=True,
    )[:5]

    system_info = {
        "version": "1.0.0",
        "base_datos": "SQLite",
        "scheduler_activo": obtener_estado_programador().get("activa", False),
        "ultimo_inicio": app_start_time.strftime("%d/%m/%Y %H:%M:%S"),
    }

    barras_tipos = [
        {"tipo": tipo, "cantidad": cantidad}
        for tipo, cantidad in sorted(tipos.items(), key=lambda item: item[1], reverse=True)
    ]

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "request": request,
            "total_dispositivos": total_dispositivos,
            "dispositivos_activos": dispositivos_activos,
            "eventos_hoy": eventos_hoy,
            "escaneos_24h": escaneos_24h,
            "dispositivos_recientes": dispositivos_recientes,
            "actividad_reciente": eventos[:6],
            "tipos": barras_tipos,
            "system_info": system_info,
            "eventos": eventos[:5],
            "historial": historial,
        },
    )


@app.get("/eventos")
def eventos(
    tipo: Optional[str] = None,
    limite: int = 100,
    current_user: Any = Depends(get_current_active_user),
):
    return obtener_eventos(tipo=tipo, limite=limite)


@app.get("/historial")
def historial(
    ip: Optional[str] = None,
    limite: int = 100,
    current_user: Any = Depends(get_current_active_user),
):
    return obtener_historial(ip=ip, limite=limite)


@app.get("/historial/comparar")
def comparar_historial(
    ip: str,
    id_a: Optional[int] = None,
    id_b: Optional[int] = None,
    current_user: Any = Depends(get_current_active_user),
):
    try:
        return comparar_registros_historial(ip, id_a=id_a, id_b=id_b)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.get("/reporte/inventario")
def reporte_inventario(current_user: Any = Depends(get_current_active_user)):
    ruta = generar_reporte_inventario_pdf()
    registrar_evento("reporte_generado", f"Reporte PDF generado por {current_user.username}.")
    return FileResponse(ruta, media_type="application/pdf", filename="reporte_inventario.pdf")


@app.get("/scheduler/status")
def scheduler_status(current_user: Any = Depends(get_current_active_user)):
    return obtener_estado_programador()
