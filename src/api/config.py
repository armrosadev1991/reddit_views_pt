"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os


class Settings:
    data_root: str = os.environ.get("DATA_ROOT", "/data")
    entsoe_token: str = os.environ.get("ENTSOE_SECURITY_TOKEN", "").strip()
    cors_origins: list[str] = [
        o.strip()
        for o in os.environ.get("CORS_ORIGINS", "*").split(",")
        if o.strip()
    ]
    # How often the WebSocket pusher checks the Gold table for new rows
    ws_poll_seconds: float = float(os.environ.get("WS_POLL_SECONDS", "5"))

    @property
    def gold_path(self) -> str:
        return f"{self.data_root}/gold/price_analytics"


settings = Settings()
