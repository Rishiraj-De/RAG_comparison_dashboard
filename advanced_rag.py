import time

import numpy as np

import config
from knowledge_base import KnowledgeBase
from models import reranker
from rag_common import build_result, chunk_to_dict


def hybrid_search(question: str, kb: KnowledgeBase) -> tuple[list[int], dict, float]:
    keyword_results = kb.keyword_search(question, k=config.HYBRID_CANDIDATES)
    vector_results = kb.vector_search(question, k=config.HYBRID_CANDIDATES)

    rrf_scores = {}
    details = {}

    for rank, (chunk, bm25_score) in enumerate(keyword_results, start=1):
        chunk_id = chunk.metadata["chunk_id"]
        rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0) + 1 / (config.RRF_K + rank)
        details.setdefault(chunk_id, {})["keyword_rank"] = rank

    for rank, (chunk, similarity) in enumerate(vector_results, start=1):
        chunk_id = chunk.metadata["chunk_id"]
        rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0) + 1 / (config.RRF_K + rank)
        details.setdefault(chunk_id, {})["vector_rank"] = rank
        details[chunk_id]["similarity"] = round(similarity, 3)

    fused_ids = sorted(rrf_scores, key=lambda chunk_id: rrf_scores[chunk_id], reverse=True)
    for position, chunk_id in enumerate(fused_ids, start=1):
        details[chunk_id]["rrf_score"] = round(rrf_scores[chunk_id], 4)
        details[chunk_id]["rank_before_rerank"] = position

    best_similarity = vector_results[0][1] if vector_results else 0.0
    return fused_ids, details, best_similarity


def rerank(question: str, chunk_ids: list[int], kb: KnowledgeBase) -> list[tuple[int, float]]:
    pairs = [(question, kb.chunks[chunk_id].page_content) for chunk_id in chunk_ids]
    raw_scores = reranker.predict(pairs)
    # The cross-encoder returns raw logits; sigmoid maps them to 0..1 so MIN_RERANK_SCORE is meaningful.
    scores = 1 / (1 + np.exp(-np.array(raw_scores)))
    ranked = sorted(zip(chunk_ids, scores), key=lambda pair: pair[1], reverse=True)
    return [(chunk_id, float(score)) for chunk_id, score in ranked]


def answer_with_advanced_rag(question: str, kb: KnowledgeBase) -> dict:
    start = time.perf_counter()
    candidate_ids, details, best_similarity = hybrid_search(question, kb)
    reranked = rerank(question, candidate_ids, kb)[: config.TOP_K]
    retrieval_ms = (time.perf_counter() - start) * 1000

    chunks = [kb.chunks[chunk_id] for chunk_id, _ in reranked]
    chunk_info = [
        chunk_to_dict(kb.chunks[chunk_id], rerank_score=round(score, 3), **details[chunk_id])
        for chunk_id, score in reranked
    ]

    best_rerank = reranked[0][1] if reranked else 0.0
    result = build_result("advanced", question, chunks, chunk_info, best_similarity, retrieval_ms, best_rerank)
    result["candidates_considered"] = len(candidate_ids)
    return result
