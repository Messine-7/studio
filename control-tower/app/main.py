"""Point d'entrée : API REST (/api), serveur MCP (/mcp) et interface web (/)."""

import contextlib
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from mcp.server.transport_security import TransportSecuritySettings

from .api import router
from .config import settings
from .db import init_db
from .mcp_server import mcp

hosts = [h.strip() for h in settings.mcp_allowed_hosts.split(",") if h.strip()]
mcp_app = mcp.streamable_http_app(
    streamable_http_path="/",
    stateless_http=True,
    transport_security=TransportSecuritySettings(allowed_hosts=hosts, allowed_origins=[]),
)


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="LOUK · Tour de contrôle", lifespan=lifespan)
app.include_router(router)
app.mount("/mcp", mcp_app)

# Interface React construite (frontend/dist), servie par l'API comme dans le RAG local.
dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if dist.exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        target = dist / path
        if path and target.is_file():
            return FileResponse(target)
        return FileResponse(dist / "index.html")
