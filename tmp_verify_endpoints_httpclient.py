import http.client
import json
import urllib.parse

base_host = "127.0.0.1"
base_port = 8000

conn = http.client.HTTPConnection(base_host, base_port, timeout=30)
conn.request("GET", "/")
r = conn.getresponse()
print("GET /", r.status, r.reason)
print(r.read().decode(errors="ignore")[:300])
conn.close()

conn = http.client.HTTPConnection(base_host, base_port, timeout=30)
conn.request("GET", "/docs")
r = conn.getresponse()
print("GET /docs", r.status, r.getheader("content-type"))
conn.close()

body = urllib.parse.urlencode({"username": "admin", "password": "admin123"})
headers = {"Content-Type": "application/x-www-form-urlencoded"}
conn = http.client.HTTPConnection(base_host, base_port, timeout=30)
conn.request("POST", "/login", body, headers)
r = conn.getresponse()
login_text = r.read().decode()
print("POST /login", r.status)
print(login_text)
conn.close()

if r.status != 200:
    raise SystemExit(1)
access_token = json.loads(login_text)["access_token"]
headers = {"Authorization": f"Bearer {access_token}"}

paths = [
    "/dispositivos",
    "/eventos",
    "/historial",
    "/scheduler/status",
    "/exportar",
    "/reporte/inventario",
    "/dashboard",
]

for path in paths:
    conn = http.client.HTTPConnection(base_host, base_port, timeout=60)
    conn.request("GET", path, headers=headers)
    r = conn.getresponse()
    data = r.read()
    print(path, r.status, r.getheader("content-type"))
    if r.status != 200:
        print(data.decode(errors="ignore")[:500])
    else:
        if path == "/reporte/inventario":
            print("report length", len(data))
        else:
            print(data.decode(errors="ignore")[:500])
    conn.close()
