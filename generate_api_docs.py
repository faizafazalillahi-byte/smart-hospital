"""API ki list (docs/API.md) khud banata hai, taake docs hamesha code se mele rahen.
Chalane ka tareeqa (backend folder me, venv active):   python generate_api_docs.py
"""
import os
from pathlib import Path

os.environ.setdefault("SECRET_KEY", "docs-only")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from fastapi.routing import APIRoute  # noqa: E402

from app.main import app  # noqa: E402


def access_of(route: APIRoute) -> str:
    roles, needs_login = None, False
    stack = list(route.dependant.dependencies)
    while stack:
        dep = stack.pop()
        if getattr(dep.call, "allowed_roles", None):
            roles = dep.call.allowed_roles
        if getattr(dep.call, "__name__", "") == "get_current_user":
            needs_login = True
        stack.extend(dep.dependencies)
    if roles:
        return ", ".join(roles)
    return "koi bhi login user" if needs_login else "public (bina login)"


def all_api_routes(routes):
    """Naye FastAPI me include_router ke routes ek lapete hue object me hote hain, unhe kholte hain."""
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        elif hasattr(route, "original_router"):
            yield from all_api_routes(route.original_router.routes)


rows = []
for route in all_api_routes(app.routes):
    if True:
        for method in sorted(route.methods - {"HEAD", "OPTIONS"}):
            tag = (route.tags or ["-"])[0]
            summary = (route.endpoint.__doc__ or "").strip().split("\n")[0]
            rows.append((tag, route.path, method, access_of(route), summary))
rows.sort(key=lambda r: (r[0], r[1], r[2]))

out = ["# API ki list", "",
       "Ye file `python generate_api_docs.py` se khud banti hai. Live test ke liye server chala kar "
       "`http://127.0.0.1:8000/docs` (Swagger) kholein.", "",
       "WebSocket: `ws://127.0.0.1:8000/ws/queue` (queue/doctor badalne par `{\"event\": ..., \"doctor_id\": ...}` bhejta hai).", ""]
current = None
for tag, path, method, access, summary in rows:
    if tag != current:
        out += ["", f"## {tag}", "", "| Method | Path | Kaun use kar sakta hai | Kaam |", "|---|---|---|---|"]
        current = tag
    out.append(f"| {method} | `{path}` | {access} | {summary} |")

target = Path(__file__).resolve().parent.parent / "docs" / "API.md"
target.parent.mkdir(exist_ok=True)
target.write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"{len(rows)} APIs ki list likh di: {target}")
