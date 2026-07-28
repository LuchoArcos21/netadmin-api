import socket

HOST = '127.0.0.1'
PORT = 8000

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
    s.settimeout(5)
    try:
        s.connect((HOST, PORT))
        request = b'GET / HTTP/1.1\r\nHost: 127.0.0.1:8000\r\nConnection: close\r\n\r\n'
        s.sendall(request)
        data = s.recv(4096)
        print(data.decode('utf-8', errors='replace'))
    except Exception as exc:
        print(type(exc).__name__, exc)
