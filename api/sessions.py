from fastapi import APIRouter, Depends, HTTPException
from typing import List
from pydantic import BaseModel
from db.postgres import PostgresDB, get_postgres
from db.redis import RedisCache, get_redis
import json

router = APIRouter(prefix="/api/v1/sessions", tags=["sessions"])


class SessionInfo(BaseModel):
    session_id: str
    app_id: str
    user_id: str


class Message(BaseModel):
    role: str
    content: str


async def get_pg():
    pool = await get_postgres()
    return PostgresDB(pool)


async def get_redis_cache():
    client = await get_redis()
    return RedisCache(client)


@router.get("/{user_id}", response_model=List[SessionInfo])
async def list_sessions(
    user_id: str,
    app_id: str = None,
    pg: PostgresDB = Depends(get_pg)
):
    if app_id:
        query = "SELECT DISTINCT session_id, app_id, user_id FROM sessions WHERE user_id = $1 AND app_id = $2"
        rows = await pg.fetch(query, user_id, app_id)
    else:
        query = "SELECT DISTINCT session_id, app_id, user_id FROM sessions WHERE user_id = $1"
        rows = await pg.fetch(query, user_id)
    
    return [SessionInfo(**dict(r)) for r in rows]


@router.get("/{session_id}/history")
async def get_session_history(
    session_id: str,
    redis: RedisCache = Depends(get_redis_cache)
):
    key = f"session:{session_id}"
    messages = await redis.get_list(key)
    
    result = []
    for msg in messages:
        try:
            result.append(json.loads(msg))
        except:
            pass
    
    return {"session_id": session_id, "messages": result}


@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    pg: PostgresDB = Depends(get_pg),
    redis: RedisCache = Depends(get_redis_cache)
):
    await redis.delete(f"session:{session_id}")
    await pg.execute("DELETE FROM sessions WHERE session_id = $1", session_id)
    return {"status": "deleted"}
