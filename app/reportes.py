import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.database import listar_dispositivos, obtener_eventos


def generar_reporte_inventario_pdf(ruta=None):
    ruta = ruta or Path("data/reporte_inventario.pdf")
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    dispositivos = listar_dispositivos()
    eventos = obtener_eventos(limite=20)

    doc = SimpleDocTemplate(str(ruta), pagesize=letter)
    estilos = getSampleStyleSheet()
    elementos = []

    elementos.append(Paragraph("Reporte de inventario de red", estilos["Title"]))
    elementos.append(Spacer(1, 12))
    elementos.append(Paragraph(f"Total de dispositivos: {len(dispositivos)}", estilos["Normal"]))
    elementos.append(Spacer(1, 12))

    if dispositivos:
        tabla_datos = [["IP", "Hostname", "Tipo", "Estado"]]
        for dispositivo in dispositivos:
            tabla_datos.append([
                dispositivo.get("ip", ""),
                dispositivo.get("hostname", ""),
                dispositivo.get("tipo", ""),
                dispositivo.get("estado", ""),
            ])
        tabla = Table(tabla_datos, colWidths=[120, 150, 90, 90])
        tabla.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.whitesmoke),
                ]
            )
        )
        elementos.append(tabla)
        elementos.append(Spacer(1, 18))

    elementos.append(Paragraph("Eventos recientes", estilos["Heading2"]))
    elementos.append(Spacer(1, 12))

    if eventos:
        tabla_eventos = [["Fecha", "Tipo", "Descripción"]]
        for evento in eventos:
            tabla_eventos.append([
                evento.get("created_at", ""),
                evento.get("tipo", ""),
                evento.get("descripcion", ""),
            ])
        tabla2 = Table(tabla_eventos, colWidths=[120, 100, 240])
        tabla2.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ]
            )
        )
        elementos.append(tabla2)
    else:
        elementos.append(Paragraph("No hay eventos disponibles.", estilos["Normal"]))

    doc.build(elementos)
    return str(ruta)
