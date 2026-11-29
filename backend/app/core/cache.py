import json
from typing import Any

from redis.asyncio import Redis

from app.core.config import get_settings

_client: Redis | None = None


async def initialize_cache() -> None:
    global _client
    candidate = Redis.from_url(get_settings().redis_url, decode_responses=True)
    try:
        await candidate.ping()
    except Exception:
        await candidate.aclose()
        _client = None
        return
    _client = candidate


async def close_cache() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
    _client = None


async def cache_get(key: str) -> Any | None:
    if _client is None:
        return None
    value = await _client.get(key)
    return json.loads(value) if value else None


async def cache_set(key: str, value: Any, ttl_seconds: int = 300) -> None:
    if _client is not None:
        await _client.set(key, json.dumps(value), ex=ttl_seconds)


async def cache_status() -> str:
    if _client is None:
        return "unavailable"
    try:
        return "ok" if await _client.ping() else "unavailable"
    except Exception:
        return "unavailable"


async def rate_limit_allow(key: str, limit: int, window_seconds: int = 60) -> bool:
    if _client is None:
        return True
    namespaced = f"rate:{key}"
    count = await _client.incr(namespaced)
    if count == 1:
        await _client.expire(namespaced, window_seconds)
    return count <= limit
