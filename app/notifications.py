import json
import os
import smtplib
import urllib.request
from email.message import EmailMessage


def enviar_alerta_telegram(mensaje: str):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": mensaje}).encode("utf-8")
    request = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            response.read()
    except Exception:
        pass


def enviar_alerta_correo(asunto: str, mensaje: str):
    host = os.getenv("SMTP_HOST")
    if not host:
        return
    port = int(os.getenv("SMTP_PORT", "587"))
    usuario = os.getenv("SMTP_USER")
    contrasena = os.getenv("SMTP_PASSWORD")
    remitente = os.getenv("ALERT_EMAIL_FROM", "noreply@example.com")
    destinatario = os.getenv("ALERT_EMAIL_TO")
    if not destinatario:
        return

    correo = EmailMessage()
    correo["Subject"] = asunto
    correo["From"] = remitente
    correo["To"] = destinatario
    correo.set_content(mensaje)

    try:
        if port == 465:
            servidor = smtplib.SMTP_SSL(host, port, timeout=10)
        else:
            servidor = smtplib.SMTP(host, port, timeout=10)
            if port == 587:
                servidor.starttls()
        if usuario and contrasena:
            servidor.login(usuario, contrasena)
        servidor.send_message(correo)
        servidor.quit()
    except Exception:
        pass


def enviar_alertas(mensaje: str):
    enviar_alerta_telegram(mensaje)
    enviar_alerta_correo("NetAdmin API – Alerta", mensaje)
