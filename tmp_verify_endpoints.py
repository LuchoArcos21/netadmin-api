import json
import os
import sqlite3
import time

import httpx

base = 'http://127.0.0.1:8000'
client = httpx.Client(timeout=20.0)

results = {}

# Swagger
r = client.get(f'{base}/docs')
results['docs'] = {'status_code': r.status_code, 'content_type': r.headers.get('content-type')}

# Login
login_data = {'username': 'admin', 'password': 'admin123'}
r = client.post(f'{base}/login', data=login_data)
results['login'] = {'status_code': r.status_code, 'body': r.text}
if r.status_code == 200:
    token = r.json().get('access_token')
else:
    token = None
headers = {'Authorization': f'Bearer {token}'} if token else {}

# GET dispositivos inicial
r = client.get(f'{base}/dispositivos', headers=headers)
results['get_dispositivos'] = {'status_code': r.status_code, 'body': r.text[:200]}

# POST dispositivo
new_device = {
    'ip': '192.168.100.50',
    'hostname': 'testdevice',
    'mac': 'AA:BB:CC:DD:EE:FF',
    'tipo': 'pc',
    'sistema': 'linux',
    'estado': 'activo',
    'puertos_abiertos': [22, 80],
}
r = client.post(f'{base}/dispositivos', json=new_device, headers=headers)
results['post_dispositivo'] = {'status_code': r.status_code, 'body': r.text[:300]}

r = client.get(f"{base}/dispositivos/{new_device['ip']}", headers=headers)
results['get_dispositivo'] = {'status_code': r.status_code, 'body': r.text[:300]}

r = client.delete(f"{base}/dispositivos/{new_device['ip']}", headers=headers)
results['delete_dispositivo'] = {'status_code': r.status_code, 'body': r.text[:300]}

# POST escanear
r = client.post(f'{base}/escanear', params={'red': '127.0.0.1/32'}, headers=headers)
results['post_escanear'] = {'status_code': r.status_code, 'body': r.text[:300]}

# POST red/comando
cmd_red = {'ip': '127.0.0.1', 'username': 'user', 'password': 'pass', 'secret': '', 'device_type': 'cisco_ios', 'comando': 'show ip interface brief'}
r = client.post(f'{base}/red/comando', json=cmd_red, headers=headers)
results['post_red_comando'] = {'status_code': r.status_code, 'body': r.text[:300]}

# POST linux/comando
cmd_linux = {'ip': '127.0.0.1', 'username': 'user', 'password': 'pass', 'comando': 'echo hello'}
r = client.post(f'{base}/linux/comando', json=cmd_linux, headers=headers)
results['post_linux_comando'] = {'status_code': r.status_code, 'body': r.text[:300]}

# GET exportar
r = client.get(f'{base}/exportar', headers=headers)
results['exportar'] = {'status_code': r.status_code, 'body': r.text[:300]}

# GET dashboard
r = client.get(f'{base}/dashboard', headers=headers)
results['dashboard'] = {'status_code': r.status_code, 'content_type': r.headers.get('content-type', '')}

# GET historial eventos scheduler status reporte
r = client.get(f'{base}/historial', headers=headers)
results['historial'] = {'status_code': r.status_code, 'body': r.text[:300]}
r = client.get(f'{base}/eventos', headers=headers)
results['eventos'] = {'status_code': r.status_code, 'body': r.text[:300]}
r = client.get(f'{base}/scheduler/status', headers=headers)
results['scheduler_status'] = {'status_code': r.status_code, 'body': r.text[:300]}
r = client.get(f'{base}/reporte/inventario', headers=headers)
results['reporte_inventario'] = {
    'status_code': r.status_code,
    'content_type': r.headers.get('content-type', ''),
    'length': len(r.content) if r.status_code == 200 else None,
    'body': r.text[:300] if r.status_code != 200 else None,
}

# DB checks
path = 'data/netadmin.db'
results['db_exists'] = os.path.exists(path)
if os.path.exists(path):
    conn = sqlite3.connect(path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    results['db_tables'] = sorted([row[0] for row in cur.fetchall()])
    try:
        cur.execute("SELECT count(*) FROM dispositivos")
        results['db_count_dispositivos'] = cur.fetchone()[0]
    except Exception as exc:
        results['db_count_dispositivos'] = str(exc)
    conn.close()

files = ['data/inventario.json', 'data/inventario.yaml', 'data/inventario.xml', 'data/reporte_inventario.pdf']
results['files'] = {f: os.path.exists(f) for f in files}

print(json.dumps(results, indent=2))
