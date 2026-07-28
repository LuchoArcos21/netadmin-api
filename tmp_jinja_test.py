from fastapi.templating import Jinja2Templates
from starlette.requests import Request
from starlette.datastructures import URL

try:
    templates = Jinja2Templates(directory="app/templates")
    template = templates.get_template("dashboard.html")
    print("template loaded", template)
    # minimal fake request object for template rendering
    request = Request({
        "type": "http",
        "method": "GET",
        "path": "/dashboard",
        "headers": [],
        "scheme": "http",
        "root_path": "",
        "query_string": b"",
        "client": None,
        "server": ("127.0.0.1", 8000),
        "http_version": "1.1",
    })
    context = {
        "request": request,
        "total_dispositivos": 0,
        "tipos": {},
        "dispositivos": [],
        "eventos": [],
        "historial": [],
    }
    response = templates.TemplateResponse("dashboard.html", context)
    print("response class", type(response))
except Exception:
    import traceback
    traceback.print_exc()