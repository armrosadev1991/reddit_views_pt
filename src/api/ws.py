"""WebSocket hub + background pusher for live price updates.

A single asyncio task polls the Gold Delta table every WS_POLL_SECONDS.
When new rows appear (max window_start advances), a `price_update` message
is broadcast to every connected client.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from fastapi import WebSocket

from src.api.config import settings
from src.api.schemas import (
    AlertSummary,
    PricePoint,
    WsHello,
    WsPriceUpdate,
)
from src.api.services.gold import (
    alert_summary,
    df_to_points,
    latest_per_zone,
    max_window_start,
    read_gold,
)


class Hub:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._last_window: datetime | None = None
        self._pusher_task: asyncio.Task | None = None

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._clients.add(ws)
        await ws.send_json(WsHello(
            server_time=datetime.now(tz=timezone.utc),
            poll_seconds=settings.ws_poll_seconds,
        ).model_dump(mode="json"))

        # Send initial snapshot so the client can render immediately.
        df = await asyncio.to_thread(read_gold)
        if not df.empty:
            await ws.send_json(WsPriceUpdate(
                new_points=df_to_points(df),
                latest_per_zone=latest_per_zone(df),
                alerts=alert_summary(df),
            ).model_dump(mode="json"))
            self._last_window = max_window_start(df)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(ws)

    async def broadcast(self, payload: dict) -> None:
        async with self._lock:
            stale: list[WebSocket] = []
            for ws in self._clients:
                try:
                    await ws.send_json(payload)
                except Exception:
                    stale.append(ws)
            for ws in stale:
                self._clients.discard(ws)

    def start(self) -> None:
        if self._pusher_task is None or self._pusher_task.done():
            self._pusher_task = asyncio.create_task(self._pusher())

    async def stop(self) -> None:
        if self._pusher_task:
            self._pusher_task.cancel()
            try:
                await self._pusher_task
            except (asyncio.CancelledError, Exception):
                pass
            self._pusher_task = None

    async def _pusher(self) -> None:
        """Poll the Gold table and broadcast new rows whenever it advances."""
        while True:
            try:
                await asyncio.sleep(settings.ws_poll_seconds)
                if not self._clients:
                    continue
                df = await asyncio.to_thread(read_gold)
                latest = max_window_start(df)
                if latest is None:
                    continue
                if self._last_window is None or latest > self._last_window:
                    if self._last_window is None:
                        new_df = df
                    else:
                        new_df = df[df["window_start"] > self._last_window]
                    self._last_window = latest
                    payload = WsPriceUpdate(
                        new_points=df_to_points(new_df),
                        latest_per_zone=latest_per_zone(df),
                        alerts=alert_summary(df),
                    ).model_dump(mode="json")
                    await self.broadcast(payload)
            except asyncio.CancelledError:
                raise
            except Exception:
                # Best-effort pusher — keep looping on transient failures
                await asyncio.sleep(1)


hub = Hub()
