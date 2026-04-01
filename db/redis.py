import redis.asyncio as redis
from typing import Optional
import json
from config import get_settings

settings = get_settings()

_client: Optional[redis.Redis] = None


async def init_redis():
    global _client
    _client = redis.from_url(settings.redis_url, decode_responses=True)
    return _client


async def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = await init_redis()
    return _client


async def close_redis():
    global _client
    if _client:
        await _client.close()
        _client = None


class RedisCache:
    def __init__(self, client: redis.Redis):
        self.client = client

    async def get(self, key: str) -> Optional[str]:
        return await self.client.get(key)

    async def set(self, key: str, value: str, ttl: int = 3600):
        await self.client.set(key, value, ex=ttl)

    async def delete(self, key: str):
        await self.client.delete(key)

    async def get_json(self, key: str) -> Optional[dict]:
        data = await self.get(key)
        if data:
            return json.loads(data)
        return None

    async def set_json(self, key: str, value: dict, ttl: int = 3600):
        await self.set(key, json.dumps(value, ensure_ascii=False), ttl)

    async def append_to_list(self, key: str, value: str):
        await self.client.rpush(key, value)

    async def get_list(self, key: str, start: int = 0, end: int = -1):
        return await self.client.lrange(key, start, end)

    async def expire(self, key: str, ttl: int):
        await self.client.expire(key, ttl)
