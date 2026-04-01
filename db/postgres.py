import asyncpg
from typing import Optional
from config import get_settings

settings = get_settings()

_pool: Optional[asyncpg.Pool] = None


async def init_postgres():
    global _pool
    _pool = await asyncpg.create_pool(
        settings.postgres_url.replace("postgresql+asyncpg://", ""),
        min_size=5,
        max_size=20
    )
    return _pool


async def get_postgres() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await init_postgres()
    return _pool


async def close_postgres():
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


class PostgresDB:
    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    async def execute(self, query: str, *args):
        async with self.pool.acquire() as conn:
            return await conn.execute(query, *args)

    async def fetch(self, query: str, *args):
        async with self.pool.acquire() as conn:
            return await conn.fetch(query, *args)

    async def fetchrow(self, query: str, *args):
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(query, *args)

    async def fetchval(self, query: str, *args):
        async with self.pool.acquire() as conn:
            return await conn.fetchval(query, *args)
