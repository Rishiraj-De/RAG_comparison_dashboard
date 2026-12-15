from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, Filter, FilterSelector, VectorParams

import config
from models import embeddings

if config.QDRANT_URL:
    client = QdrantClient(url=config.QDRANT_URL, api_key=config.QDRANT_API_KEY, timeout=30)
    WHERE = f"Qdrant server ({config.QDRANT_URL})"
else:
    client = QdrantClient(path=config.QDRANT_PATH)
    WHERE = f"Qdrant local ({config.QDRANT_PATH} folder)"
print("Vector database:", WHERE)

VECTOR_SIZE = len(embeddings.embed_query("hello"))


def save_chunks(chunks: list[Document]) -> QdrantVectorStore:
    if client.collection_exists(config.QDRANT_COLLECTION):
        client.delete_collection(config.QDRANT_COLLECTION)

    client.create_collection(
        collection_name=config.QDRANT_COLLECTION,
        vectors_config=VectorParams(
            size=VECTOR_SIZE,
            distance=Distance.COSINE,
        ),
    )

    # Local Qdrant on Windows can't remove the open SQLite file in delete_collection,
    # so the previous upload's points survive into the new collection. Clear them.
    client.delete(config.QDRANT_COLLECTION, points_selector=FilterSelector(filter=Filter()))

    store = open_vector_store()
    store.add_documents(chunks)
    return store


def open_vector_store() -> QdrantVectorStore:
    return QdrantVectorStore(
        client=client,
        collection_name=config.QDRANT_COLLECTION,
        embedding=embeddings,
    )


def load_saved_chunks() -> list[Document]:
    if not client.collection_exists(config.QDRANT_COLLECTION):
        return []

    chunks = []
    next_page = None
    while True:
        points, next_page = client.scroll(
            collection_name=config.QDRANT_COLLECTION,
            limit=256,
            offset=next_page,
            with_payload=True,
            with_vectors=False,
        )
        for point in points:
            chunks.append(
                Document(page_content=point.payload["page_content"], metadata=point.payload["metadata"])
            )
        if next_page is None:
            break

    chunks.sort(key=lambda chunk: chunk.metadata["chunk_id"])
    return chunks
