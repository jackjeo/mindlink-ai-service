from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, HTTPException
from typing import Optional
from pydantic import BaseModel
import json

from core.llm import LLMService
from core.intent import IntentClassifier
from core.skill_executor import SkillExecutor, SkillExecutionError
from core.memory_manager import MemoryManager
from core.rag import RAGService
from core.tools import TOOL_DEFINITIONS, execute_builtin_tool
from db.redis import RedisCache, get_redis
from db.postgres import PostgresDB, get_postgres
from db.qdrant import QdrantDB, get_qdrant

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


class ChatRequest(BaseModel):
    session_id: str
    app_id: str
    user_id: str
    message: str
    context: dict = {}


class ChatResponse(BaseModel):
    answer: str
    skill_used: Optional[str] = None
    actions: list = []
    memory_written: bool = False


async def get_services():
    redis_client = await get_redis()
    pg = await get_postgres()
    qdrant = get_qdrant()
    llm = LLMService()
    
    redis_cache = RedisCache(redis_client)
    pg_db = PostgresDB(pg)
    qdrant_db = QdrantDB(qdrant)
    memory_mgr = MemoryManager(redis_cache, pg_db, qdrant_db, llm)
    rag = RAGService(qdrant_db, llm)
    intent_cls = IntentClassifier(llm)
    skill_exec = SkillExecutor()
    
    return {
        "llm": llm,
        "memory_mgr": memory_mgr,
        "rag": rag,
        "intent_cls": intent_cls,
        "skill_exec": skill_exec
    }


@router.post("", response_model=ChatResponse)
async def chat(request: ChatRequest):
    services = await get_services()
    llm = services["llm"]
    memory_mgr = services["memory_mgr"]
    rag = services["rag"]
    intent_cls = services["intent_cls"]
    skill_exec = services["skill_exec"]
    
    short_memory = await memory_mgr.get_short_term(request.session_id)
    await memory_mgr.append_short_term(request.session_id, "user", request.message)
    
    long_memory = await memory_mgr.get_long_term(request.user_id, request.app_id)
    
    context_str = json.dumps(request.context, ensure_ascii=False)
    memory_context = "\n".join([m.get("content", "") for m in long_memory[:3]])
    
    system_prompt = f"""你是一个AI助手。用户的记忆信息：
{memory_context}

当前上下文：{context_str}
"""
    
    messages = short_memory + [{"role": "user", "content": request.message}]
    
    intent_result = await intent_cls.classify(request.message, request.context)
    
    skill_used = None
    actions = []
    skill_result = None
    
    if intent_result.intent == "skill":
        query = """
            SELECT * FROM skills 
            WHERE app_id = $1 AND user_id = $2
        """
        skills = await services.get("pg").fetch(query, request.app_id, request.user_id)
        
        for skill in skills:
            trigger = await intent_cls.match_skill_triggers(
                request.message,
                skill.get("trigger", [])
            )
            if trigger:
                try:
                    skill_result = await skill_exec.execute(
                        skill["code"],
                        {"message": request.message, "context": request.context},
                        {"user_id": request.user_id, "app_id": request.app_id}
                    )
                    skill_used = skill["name"]
                    actions.append({"type": "skill", "name": skill["name"], "result": skill_result})
                    
                    if skill.get("memory_template") and skill_result.get("status") == "success":
                        await memory_mgr.write_from_skill(
                            request.user_id,
                            request.app_id,
                            request.session_id,
                            skill["memory_template"],
                            skill_result.get("data", {})
                        )
                except SkillExecutionError as e:
                    actions.append({"type": "error", "message": str(e)})
                break
    
    if intent_result.intent == "knowledge" or (not skill_used and intent_result.intent == "mixed"):
        docs = await rag.retrieve(request.message, request.app_id)
        if docs:
            kb_context = "\n".join([d["content"] for d in docs[:3]])
            system_prompt += f"\n\n相关知识库内容：\n{kb_context}"
    
    answer = await llm.chat(messages, system_prompt=system_prompt, tools=TOOL_DEFINITIONS)
    
    await memory_mgr.append_short_term(request.session_id, "assistant", answer)
    
    return ChatResponse(
        answer=answer,
        skill_used=skill_used,
        actions=actions,
        memory_written=bool(skill_result)
    )


@router.websocket("/ws")
async def chat_ws(websocket: WebSocket, session_id: str = Query(...)):
    await websocket.accept()
    
    try:
        while True:
            data = await websocket.receive_json()
            request = ChatRequest(**data)
            
            services = await get_services()
            llm = services["llm"]
            memory_mgr = services["memory_mgr"]
            rag = services["rag"]
            
            short_memory = await memory_mgr.get_short_term(request.session_id)
            await memory_mgr.append_short_term(request.session_id, "user", request.message)
            
            long_memory = await memory_mgr.get_long_term(request.user_id, request.app_id)
            memory_context = "\n".join([m.get("content", "") for m in long_memory[:3]])
            
            system_prompt = f"""你是一个AI助手。用户的记忆信息：
{memory_context}
"""
            
            messages = short_memory + [{"role": "user", "content": request.message}]
            
            full_answer = ""
            async for chunk in llm.stream_chat(messages, system_prompt=system_prompt):
                full_answer += chunk
                await websocket.send_json({"type": "chunk", "content": chunk})
            
            await memory_mgr.append_short_term(request.session_id, "assistant", full_answer)
            
            await websocket.send_json({"type": "done", "answer": full_answer})
            
    except WebSocketDisconnect:
        pass
    except Exception as e:
        await websocket.send_json({"type": "error", "message": str(e)})
