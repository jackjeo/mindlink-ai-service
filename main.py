from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from config import get_settings
from db.postgres import init_postgres, close_postgres
from db.redis import init_redis, close_redis
from api import chat, skill, memory, knowledge, sessions

settings = get_settings()
logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting MindLink AI Service...")
    
    try:
        await init_postgres()
        logger.info("PostgreSQL connected")
    except Exception as e:
        logger.warning(f"PostgreSQL connection failed: {e}")
    
    try:
        await init_redis()
        logger.info("Redis connected")
    except Exception as e:
        logger.warning(f"Redis connection failed: {e}")
    
    yield
    
    await close_postgres()
    await close_redis()
    logger.info("MindLink AI Service stopped")


app = FastAPI(
    title="MindLink AI Service",
    description="AI SaaS Platform - Core AI Service",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(skill.router)
app.include_router(memory.router)
app.include_router(knowledge.router)
app.include_router(sessions.router)


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "mindlink-ai"}


@app.get("/")
async def root():
    return {"message": "MindLink AI Service", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
