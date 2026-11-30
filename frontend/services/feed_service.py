from __future__ import annotations

from typing import Any

from services.api_client import api

TANDA = 12

async def inicio(limit: int = TANDA) -> dict[str, Any]:
    return await api.get(f"/api/feed?limit={limit}")

async def por_tag(tag_id: int, limit: int = TANDA) -> dict[str, Any]:
    return await api.get(f"/api/feed/tags/{tag_id}?limit={limit}")

async def intereses() -> list[dict[str, Any]]:
    return await api.get("/api/feed/intereses")
