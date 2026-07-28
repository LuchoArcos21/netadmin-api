import os
import time
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main as app_main
from app import escaner as app_escaner
from app.database import DB_PATH

app = app_main.app
client = TestClient(app)


@pytest.fixture(scope="module")
def token():
    # Login using default admin credentials created by inicializar_bd()
    resp = client.post("/login", data={"username": "admin", "password": "admin123"})
    assert resp.status_code == 200, "No se pudo obtener token - revisa credenciales de admin"
    data = resp.json()
    assert "access_token" in data
    return data["access_token"]


def test_root_is_ok():
    r = client.get("/")
    assert r.status_code == 200
    assert "mensaje" in r.json()


def test_dashboard_html_contains_title_and_canvases():
    r = client.get("/dashboard")
    assert r.status_code == 200
    text = r.text
    # Title inserted in template
    assert "NetAdmin API - Dashboard" in text or "Bienvenido, admin" in text
    # Check canvas ids used by Chart.js are present
    assert "id=\"statusDonut\"" in text or "statusDonut" in text
    assert "id=\"typesBar\"" in text or "typesBar" in text


def test_get_dispositivos():
    r = client.get("/dispositivos")
    assert r.status_code == 200
    # Should be a JSON list
    assert isinstance(r.json(), list)


def test_get_eventos_requires_auth(token):
    headers = {"Authorization": f"Bearer {token}"}
    r = client.get("/eventos", headers=headers)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_get_historial_requires_auth(token):
    headers = {"Authorization": f"Bearer {token}"}
    r = client.get("/historial", headers=headers)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_scheduler_status(token):
    headers = {"Authorization": f"Bearer {token}"}
    r = client.get("/scheduler/status", headers=headers)
    assert r.status_code == 200
    assert isinstance(r.json(), dict)


def test_exportar_crea_archivos(token):
    headers = {"Authorization": f"Bearer {token}"}
    # Remove files if they exist to ensure export creates them
    paths = [Path("data/inventario.json"), Path("data/inventario.yaml"), Path("data/inventario.xml")]
    for p in paths:
        try:
            if p.exists():
                p.unlink()
        except Exception:
            pass

    r = client.get("/exportar", headers=headers)
    assert r.status_code == 200
    j = r.json()
    assert "formatos" in j
    # allow some time for files to be written
    time.sleep(0.2)
    for p in paths:
        assert p.exists(), f"Archivo esperado no creado: {p}"

    # Basic content checks
    with open("data/inventario.json", "r", encoding="utf-8") as f:
        _ = json.load(f)


def test_reporte_inventario_pdf(token):
    headers = {"Authorization": f"Bearer {token}"}
    r = client.get("/reporte/inventario", headers=headers)
    # FileResponse should return 200 and PDF content-type
    assert r.status_code == 200
    ctype = r.headers.get("content-type", "")
    assert "pdf" in ctype
    assert len(r.content) > 0


def test_post_escanear_monkeypatched(token, monkeypatch):
    headers = {"Authorization": f"Bearer {token}"}

    # Patch escanear_red to return deterministic result without using network
    def fake_escanear(red):
        return [
            {
                "ip": "192.0.2.10",
                "hostname": "test-host",
                "mac": "00:11:22:33:44:55",
                "tipo": "servidor",
                "sistema": "desconocido",
                "estado": "activo",
                "puertos_abiertos": [],
            }
        ]

    # Patch both the escaner module and the name imported in app.main
    monkeypatch.setattr(app_escaner, "escanear_red", fake_escanear)
    try:
        monkeypatch.setattr(app_main, "escanear_red", fake_escanear)
    except Exception:
        # If main doesn't expose it directly, ignore
        pass

    r = client.post("/escanear", params={"red": "192.0.2.0/30"}, headers=headers)
    # The endpoint returns JSON with counts
    assert r.status_code == 200
    data = r.json()
    assert data.get("equipos_detectados") == 1
    assert isinstance(data.get("dispositivos"), list)


def test_sqlite_db_exists():
    # DB_PATH should point to an sqlite file (it may be created by startup)
    p = Path(DB_PATH)
    assert p.exists(), f"Base de datos SQLite no encontrada en {DB_PATH}"
