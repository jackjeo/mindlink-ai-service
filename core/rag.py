from typing import List, Optional
from db.qdrant import QdrantDB, get_qdrant
from core.llm import LLMService


class RAGService:
    def __init__(self, qdrant: QdrantDB, llm: LLMService):
        self.qdrant = qdrant
        self.llm = llm

    async def retrieve(self, query: str, app_id: str, top_k: int = 5) -> List[dict]:
        query_vector = await self.llm.embed(query)
        
        results = self.qdrant.search(
            vector=query_vector,
            top_k=top_k,
            filter_conditions={"app_id": app_id}
        )
        
        return [
            {
                "content": r["payload"].get("content", ""),
                "chunk_index": r["payload"].get("chunk_index", 0),
                "score": r["score"]
            }
            for r in results
        ]

    def chunk_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        chunks = []
        start = 0
        text_len = len(text)
        
        while start < text_len:
            end = start + chunk_size
            chunk = text[start:end]
            
            if chunk.strip():
                chunks.append(chunk.strip())
            
            start = end - overlap
        
        return chunks

    async def index_document(
        self,
        app_id: str,
        doc_id: str,
        title: str,
        content: str
    ) -> int:
        chunks = self.chunk_text(content)
        
        for i, chunk in enumerate(chunks):
            vector = await self.llm.embed(chunk)
            payload = {
                "app_id": app_id,
                "doc_id": doc_id,
                "title": title,
                "content": chunk,
                "chunk_index": i
            }
            self.qdrant.insert(vector, payload, doc_id=f"{doc_id}_{i}")
        
        return len(chunks)
