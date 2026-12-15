import time

import config
from knowledge_base import KnowledgeBase
from rag_common import build_result, chunk_to_dict


def answer_with_normal_rag(question: str, kb: KnowledgeBase) -> dict:
    start = time.perf_counter()
    results = kb.vector_search(question, k=config.TOP_K)
    retrieval_ms = (time.perf_counter() - start) * 1000

    chunks = [chunk for chunk, _ in results]
    chunk_info = [chunk_to_dict(chunk, similarity=round(score, 3)) for chunk, score in results]
    best_similarity = results[0][1] if results else 0.0

    return build_result("normal", question, chunks, chunk_info, best_similarity, retrieval_ms)
