from fastapi import APIRouter, HTTPException, Depends
from typing import List, Optional
from models.skill import Skill, SkillCreate, SkillUpdate, SkillExecuteRequest, SkillExecuteResult
from db.postgres import PostgresDB, get_postgres
import uuid
from datetime import datetime

router = APIRouter(prefix="/api/v1/skills", tags=["skills"])


async def get_pg():
    pool = await get_postgres()
    return PostgresDB(pool)


@router.get("", response_model=List[Skill])
async def list_skills(
    app_id: str,
    user_id: str,
    pg: PostgresDB = Depends(get_pg)
):
    query = """
        SELECT * FROM skills 
        WHERE app_id = $1 AND user_id = $2
        ORDER BY created_at DESC
    """
    rows = await pg.fetch(query, app_id, user_id)
    return [Skill(**dict(r)) for r in rows]


@router.post("", response_model=Skill)
async def create_skill(
    skill: SkillCreate,
    pg: PostgresDB = Depends(get_pg)
):
    skill_id = str(uuid.uuid4())
    now = datetime.now()
    
    query = """
        INSERT INTO skills (id, app_id, user_id, name, description, trigger, code, 
                           memory_template, permissions, created_at, updated_at)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
        RETURNING *
    """
    
    row = await pg.fetchrow(
        query, skill_id, skill.app_id, skill.user_id, skill.name, skill.description,
        skill.trigger, skill.code, skill.memory_template, skill.permissions, now, now
    )
    
    return Skill(**dict(row))


@router.put("/{skill_id}", response_model=Skill)
async def update_skill(
    skill_id: str,
    skill_update: SkillUpdate,
    pg: PostgresDB = Depends(get_pg)
):
    existing = await pg.fetchrow("SELECT * FROM skills WHERE id = $1", skill_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Skill not found")
    
    updates = {}
    for field in ["name", "description", "trigger", "code", "memory_template", "permissions"]:
        value = getattr(skill_update, field, None)
        if value is not None:
            updates[field] = value
    
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    
    updates["updated_at"] = datetime.now()
    
    set_clause = ", ".join([f"{k} = ${i+2}" for i, k in enumerate(updates.keys())])
    values = list(updates.values()) + [skill_id]
    
    query = f"UPDATE skills SET {set_clause} WHERE id = $1 RETURNING *"
    row = await pg.fetchrow(query, *values)
    
    return Skill(**dict(row))


@router.delete("/{skill_id}")
async def delete_skill(
    skill_id: str,
    pg: PostgresDB = Depends(get_pg)
):
    result = await pg.execute("DELETE FROM skills WHERE id = $1", skill_id)
    if "0" in result:
        raise HTTPException(status_code=404, detail="Skill not found")
    return {"status": "deleted"}


@router.post("/{skill_id}/execute", response_model=SkillExecuteResult)
async def execute_skill(
    skill_id: str,
    request: SkillExecuteRequest,
    pg: PostgresDB = Depends(get_pg)
):
    from core.skill_executor import SkillExecutor
    
    row = await pg.fetchrow("SELECT * FROM skills WHERE id = $1", skill_id)
    if not row:
        raise HTTPException(status_code=404, detail="Skill not found")
    
    skill = dict(row)
    executor = SkillExecutor()
    
    try:
        result = await executor.execute(
            skill["code"],
            request.params,
            request.context
        )
        
        return SkillExecuteResult(
            success=result.get("status") == "success",
            result=result.get("data"),
            error=result.get("error")
        )
    except Exception as e:
        return SkillExecuteResult(success=False, error=str(e))
