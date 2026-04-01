import json
from typing import List, Optional
from db.redis import RedisCache, get_redis
from db.postgres import PostgresDB, get_postgres
from db.qdrant import QdrantDB, get_qdrant
from core.llm import LLMService
from models.memory import Memory, MemoryType


class MemoryManager:
    def __init__(self, redis: RedisCache, pg: PostgresDB, qdrant: QdrantDB, llm: LLMService):
        self.redis = redis
        self.pg = pg
        self.qdrant = qdrant
        self.llm = llm

    async def get_short_term(self, session_id: str) -> List[dict]:
        key = f"session:{session_id}"
        messages = await self.redis.get_list(key)
        result = []
        for msg in messages:
            try:
                result.append(json.loads(msg))
            except:
                pass
        return result

    async def append_short_term(self, session_id: str, role: str, content: str):
        key = f"session:{session_id}"
        message = json.dumps({"role": role, "content": content}, ensure_ascii=False)
        await self.redis.append_to_list(key, message)
        await self.redis.expire(key, 3600)

    async def get_medium_term(self, user_id: str) -> List[dict]:
        query = """
            SELECT * FROM memories 
            WHERE user_id = $1 AND type = 'medium'
            ORDER BY created_at DESC LIMIT 50
        """
        rows = await self.pg.fetch(query, user_id)
        return [dict(r) for r in rows]

    async def write_medium_term(self, user_id: str, app_id: str, content: str):
        query = """
            INSERT INTO memories (user_id, app_id, type, content, created_at, updated_at)
            VALUES ($1, $2, 'medium', $3, NOW(), NOW())
            RETURNING id
        """
        return await self.pg.fetchval(query, user_id, app_id, content)

    async def get_long_term(self, user_id: str, app_id: str = None, top_k: int = 10) -> List[dict]:
        if app_id:
            filter_cond = {"app_id": app_id}
        else:
            filter_cond = None
        
        query_vector = await self.llm.embed(f"user {user_id} memories and preferences")
        results = self.qdrant.search(
            vector=query_vector,
            top_k=top_k,
            filter_conditions=filter_cond
        )
        return [r["payload"] for r in results]

    async def write_long_term(self, user_id: str, app_id: str, content: str, memory_type: str = "longterm"):
        vector = await self.llm.embed(content)
        payload = {
            "user_id": user_id,
            "app_id": app_id,
            "type": memory_type,
            "content": content
        }
        return self.qdrant.insert(vector, payload)

    async def summarize_medium_term(self, user_id: str, app_id: str) -> str:
        memories = await self.get_medium_term(user_id)
        if not memories:
            return ""
        
        content_list = [m["content"] for m in memories]
        summary_prompt = f"""请总结以下记忆，提取关键信息：

{chr(10).join(content_list)}

请用简洁的语言总结（不超过100字）："""
        
        messages = [{"role": "user", "content": summary_prompt}]
        summary = await self.llm.chat(messages)
        
        await self.write_long_term(user_id, app_id, summary, "summarized")
        
        return summary

    async def write_from_skill(
        self,
        user_id: str,
        app_id: str,
        session_id: str,
        memory_template: str,
        skill_result: dict
    ):
        if not memory_template:
            return None
        
        try:
            content = memory_template.format(**skill_result)
        except Exception:
            content = str(skill_result)
        
        await self.write_medium_term(user_id, app_id, content)
        
        return content
