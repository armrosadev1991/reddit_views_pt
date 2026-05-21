"""FastAPI app for the React dashboard."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from src.api.config import settings
from src.api.routers import generation, prices
from src.api.ws import hub


@asynccontextmanager
async def lifespan(app: FastAPI):
    hub.start()
    try:
        yield
    finally:
        await hub.stop()


app = FastAPI(
    title="Energy Monitor API",
    version="0.1.0",
    description="Backs the React dashboard. Reads Gold Delta tables, proxies ENTSO-E.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(prices.router)
app.include_router(generation.router)


@app.get("/api/zones")
def zones():
    """Configured bidding zones — frontends can pull this for dynamic UI."""
    from src.zones import ZONES
    return [
        {
            "code": z.code,
            "eic": z.eic,
            "display_name": z.display_name,
            "color": z.color,
            "country_id": z.country_id,
        }
        for z in ZONES
    ]


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "server_time": datetime.now(tz=timezone.utc).isoformat(),
        "gold_path": settings.gold_path,
        "entsoe_token_configured": bool(settings.entsoe_token),
    }


@app.websocket("/ws/prices")
async def ws_prices(websocket: WebSocket):
    await hub.connect(websocket)
    try:
        while True:
            # Drain any client messages (we don't expect them, but keep socket alive).
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await hub.disconnect(websocket)
