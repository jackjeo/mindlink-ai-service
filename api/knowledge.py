from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from typing import List, Optional
from models.knowledge import KnowledgeDoc, KnowledgeUploadResponse, KnowledgeSearchRequest, KnowledgeSearchResult
from db.qdrant import QdrantDB, get_qdrant
from core.rag import RAGService
from core.llm import LLMService
import uuid
import aiofiles
import os
from datetime import datetime

router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge"])


async def get_rag():
    return RAGService(QdrantDB(get_qdrant()), LLMService())


def extract_text_from_pdf(file_path: str) -> str:
    try:
        import PyPDF2
        with open(file_path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            text = ""
            for page in reader.pages:
                text += page.extract_text() or ""
        return text
    except Exception:
        return ""


def extract_text_from_docx(file_path: str) -> str:
    try:
        from docx import Document
        doc = Document(file_path)
        return "\n".join([p.text for p in doc.paragraphs])
    except Exception:
        return ""


def extract_text_from_txt(file_path: str) -> str:
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception:
        try:
            import chardet
            with open(file_path, "rb") as f:
                raw = f.read()
                encoding = chardet.detect(raw)["encoding"]
            with open(file_path, "r", encoding=encoding) as f:
                return f.read()
        except Exception:
            return ""


@router.post("/upload", response_model=KnowledgeUploadResponse)
async def upload_document(
    app_id: str,
    title: str,
    file: UploadFile = File(...),
    rag: RAGService = Depends(get_rag)
):
    doc_id = str(uuid.uuid4())
    temp_path = f"/tmp/{doc_id}_{file.filename}"
    
    content = await file.read()
    with open(temp_path, "wb") as f:
        f.write(content)
    
    file_ext = file.filename.lower().split(".")[-1]
    
    if file_ext == "pdf":
        text = extract_text_from_pdf(temp_path)
    elif file_ext in ["doc", "docx"]:
        text = extract_text_from_docx(temp_path)
    elif file_ext in ["txt", "md"]:
        text = extract_text_from_txt(temp_path)
    else:
        raise HTTPException(status_code=400, detail="Unsupported file type")
    
    os.remove(temp_path)
    
    if not text.strip():
        raise HTTPException(status_code=400, detail="Could not extract text from file")
    
    chunk_count = await rag.index_document(app_id, doc_id, title, text)
    
    return KnowledgeUploadResponse(
        doc_id=doc_id,
        title=title,
        chunk_count=chunk_count
    )


@router.get("/{app_id}", response_model=List[KnowledgeDoc])
async def list_knowledge(
    app_id: str,
    rag: RAGService = Depends(get_rag)
):
    docs = rag.qdrant.list_docs(app_id)
    
    doc_map = {}
    for doc in docs:
        doc_id = doc.get("doc_id", "")
        base_id = doc_id.rsplit("_", 1)[0] if "_" in doc_id else doc_id
        if base_id not in doc_map:
            doc_map[base_id] = {
                "doc_id": base_id,
                "app_id": app_id,
                "title": doc.get("title", ""),
                "content": "",
                "chunks": [],
                "chunk_count": 0
            }
        if doc.get("content"):
            doc_map[base_id]["chunks"].append(doc["content"])
            doc_map[base_id]["chunk_count"] += 1
    
    return [KnowledgeDoc(**d) for d in doc_map.values()]


@router.delete("/{doc_id}")
async def delete_document(
    doc_id: str,
    rag: RAGService = Depends(get_rag)
):
    doc = rag.qdrant.get_by_id(doc_id)
    if doc:
        app_id = doc.get("app_id")
        all_docs = rag.qdrant.list_docs(app_id)
        for d in all_docs:
            if d.get("doc_id", "").startswith(doc_id):
                rag.qdrant.delete(d.get("doc_id"))
    
    return {"status": "deleted"}


@router.post("/search", response_model=List[KnowledgeSearchResult])
async def search_knowledge(
    request: KnowledgeSearchRequest,
    rag: RAGService = Depends(get_rag)
):
    results = await rag.retrieve(request.query, request.app_id, request.top_k)
    
    return [
        KnowledgeSearchResult(
            doc_id=r["payload"].get("doc_id", ""),
            title=r["payload"].get("title", ""),
            chunk=r["content"],
            score=r["score"]
        )
        for r in results
    ]
