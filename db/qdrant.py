from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from typing import Optional, List
from config import get_settings
import uuid

settings = get_settings()

_client: Optional[QdrantClient] = None


def get_qdrant() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(url=settings.qdrant_url)
    return _client


async def init_collection():
    client = get_qdrant()
    collections = client.get_collections().collections
    collection_names = [c.name for c in collections]
    
    if settings.qdrant_collection not in collection_names:
        client.create_collection(
            collection_name=settings.qdrant_collection,
            vectors_config=VectorParams(size=1536, distance=Distance.COSINE)
        )
    return client


class QdrantDB:
    def __init__(self, client: QdrantClient):
        self.client = client
        self.collection = settings.qdrant_collection

    def search(self, vector: List[float], top_k: int = 5, filter_conditions: dict = None) -> List[dict]:
        results = self.client.search(
            collection_name=self.collection,
            query_vector=vector,
            limit=top_k,
            query_filter=filter_conditions
        )
        return [
            {
                "id": r.id,
                "score": r.score,
                "payload": r.payload
            }
            for r in results
        ]

    def insert(self, vector: List[float], payload: dict, doc_id: str = None):
        if doc_id is None:
            doc_id = str(uuid.uuid4())
        point = PointStruct(
            id=doc_id,
            vector=vector,
            payload=payload
        )
        self.client.upsert(
            collection_name=self.collection,
            points=[point]
        )
        return doc_id

    def delete(self, doc_id: str):
        self.client.delete(
            collection_name=self.collection,
            points_selector=[doc_id]
        )

    def list_docs(self, app_id: str) -> List[dict]:
        results = self.client.scroll(
            collection_name=self.collection,
            scroll_filter={"must": [{"key": "app_id", "match": {"value": app_id}}]}
        )
        return [r.payload for r in results[0]]

    def get_by_id(self, doc_id: str) -> Optional[dict]:
        results = self.client.retrieve(
            collection_name=self.collection,
            ids=[doc_id]
        )
        if results:
            return results[0].payload
        return None
