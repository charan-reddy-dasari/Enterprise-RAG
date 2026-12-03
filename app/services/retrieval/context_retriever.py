import logfire
from qdrant_client import QdrantClient
from app.config import Settings
from app.services.retrieval.embedding import embed_query
from typing import Any


qdrant_client = QdrantClient(
    url=Settings.QDRANT_CLUSTER_ENDPOINT,
    api_key=Settings.QDRANT_API_KEY
)


def enterprise_knowledge_retriever(query:str, limit : int = 15) -> list[dict[str:Any]]:
    ''' Retrieve the documents stored in Qdrant by performing a cosine similarity search using the user query.'''

    try:
        query_vector = embed_query(query)

        response = qdrant_client.query_points(
            collection_name=Settings.QDRANT_COLLECTION_NAME,
            query= query_vector,
            limit= limit,
            with_payload=True
        )

        retrieved_docs = []

        for res in response.points:
            item = {
                "content" : res.payload.get("text", ""),
                "source" : res.payload.get("source", ""),
                "score" : res.score
            }
            retrieved_docs.append(item)

        return retrieved_docs

    except Exception as e:
        logfire.warning(f"documents retrieval from knowledge base is failed {e}")


