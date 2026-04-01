from fastapi import APIRouter, HTTPException, Depends
from typing import List, Optional
from models.memory import Memory, MemoryCreate, MemoryType, MemorySummarizeRequest
from db.postgres import PostgresDB, get_postgres
from db.redis import RedisCache, get_redis
from db.qdrant import QdrantDB, get_qdrant
from core.llm import LLMService
from core.memory_manager import MemoryManager
import uuid
from datetime import datetime

router = APIRouter(prefix="/api/v1/memory", tags=["memory"])


async def get_memory_manager():
    redis_client = await get_redis()
    pg = await get_postgres()
    qdrant = get_qdrant()
    llm = LLMService()
    
    return MemoryManager(
        RedisCache(redis_client),
        PostgresDB(pg),
        QdrantDB(qdrant),
        llm
    )


@router.get("/{user_id}", response_model=List[Memory])
async def get_memories(
    user_id: str,
    type: MemoryType = MemoryType.SHORT,
    app_id: Optional[str] = None,
    memory_mgr: MemoryManager = Depends(get_memory_manager)
):
    if type == MemoryType.SHORT:
        sessions = await memory_mgr.redis.get_list(f"session:{user_id}:*")
        memories = []
        for session_data in sessions:
            try:
                import json
                memories.append(json.loads(session_data))
            except:
                pass
        return memories
    elif type == MemoryType.MEDIUM:
        return await memory_mgr.get_medium_term(user_id)
    else:
        return await memory_mgr.get_long_term(user_id, app_id)


@router.post("", response_model=Memory)
async def create_memory(
    memory: MemoryCreate,
    memory_mgr: MemoryManager = Depends(get_memory_manager)
):
    memory_id = str(uuid.uuid4())
    now = datetime.now()
    
    if memory.type == MemoryType.SHORT:
        await memory_mgr.redis.set_json(
            f"memory:{memory_id}",
            {"id": memory_id, "user_id": memory.user_id, "content": memory.content},
            ttl=3600
        )
        return Memory(id=memory_id, **memory.model_dump(), created_at=now)
    
    pg = await get_postgres()
    pg_db = PostgresDB(pg)
    
    query = """
        INSERT INTO memories (id, user_id, app_id, session_id, type, content, created_at, updated_at)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        RETURNING *
    """
    
    row = await pg_db.fetchrow(
        query, memory_id, memory.user_id, memory.app_id, memory.session_id,
        memory.type.value, memory.content, now, now
    )
    
    if memory.type == MemoryType.LONG:
        vector = await memory_mgr.llm.embed(memory.content)
        memory_mgr.qdrant.insert(vector, {
            "user_id": memory.user_id,
            "app_id": memory.app_id,
            "type": "longterm",
            "content": memory.content
        }, memory_id)
    
    return Memory(**dict(row))


@router.delete("/{memory_id}")
async def delete_memory(
    memory_id: str,
    memory_mgr: MemoryManager = Depends(get_memory_manager)
):
    await memory_mgr.redis.delete(f"memory:{memory_id}")
    
    pg = await get_postgres()
    pg_db = PostgresDB(pg)
    await pg_db.execute("DELETE FROM memories WHERE id = $1", memory_id)
    
    return {"status": "deleted"}


@router.post("/summarize")
async def summarize_memories(
    request: MemorySummarizeRequest,
    memory_mgr: MemoryManager = Depends(get_memory_manager)
):
    summary = await memory_mgr.summarize_medium_term(request.user_id, request.app_id)
    return {"summary": summary}
