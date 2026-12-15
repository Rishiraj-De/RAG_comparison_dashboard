from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

import vector_db

STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "of", "to", "in", "on", "at",
    "for", "and", "or", "but", "with", "by", "from", "as", "it", "its", "this", "that", "these",
    "those", "what", "which", "who", "whom", "how", "why", "when", "where", "do", "does", "did",
    "can", "could", "should", "would", "will", "about", "into", "than", "then", "there", "their",
    "i", "me", "my", "we", "our", "you", "your", "he", "she", "they", "them", "his", "her",
    "tell", "explain", "describe", "please", "give", "list", "according", "document",
}


def tokenize(text: str) -> list[str]:
    letters = [ch if ch.isalnum() else " " for ch in text.lower()]
    words = "".join(letters).split()
    return [w for w in words if w not in STOP_WORDS]


class KnowledgeBase:
    def __init__(self, chunks: list[Document], file_names: list[str], pages: int,
                 already_in_qdrant: bool = False):
        self.chunks = chunks
        self.file_names = file_names
        self.pages = pages

        if already_in_qdrant:
            self.vector_store = vector_db.open_vector_store()
        else:
            self.vector_store = vector_db.save_chunks(chunks)

        self.chunk_words = [tokenize(chunk.page_content) for chunk in chunks]
        self.bm25 = BM25Okapi(self.chunk_words)
        self.chunk_word_sets = [set(words) for words in self.chunk_words]

    def vector_search(self, question: str, k: int) -> list[tuple[Document, float]]:
        return self.vector_store.similarity_search_with_score(question, k=k)

    def keyword_search(self, question: str, k: int) -> list[tuple[Document, float]]:
        question_words = set(tokenize(question))
        if not question_words:
            return []

        scores = self.bm25.get_scores(list(question_words))

        ranked_ids = sorted(range(len(self.chunks)), key=lambda i: scores[i], reverse=True)

        results = []
        for chunk_id in ranked_ids:
            if question_words & self.chunk_word_sets[chunk_id]:
                results.append((self.chunks[chunk_id], float(scores[chunk_id])))
            if len(results) == k:
                break
        return results


def load_saved_knowledge_base() -> KnowledgeBase | None:
    chunks = vector_db.load_saved_chunks()
    if not chunks:
        return None

    file_names = list(dict.fromkeys(chunk.metadata["source"] for chunk in chunks))
    pages = len({(chunk.metadata["source"], chunk.metadata.get("page")) for chunk in chunks})
    return KnowledgeBase(chunks, file_names, pages, already_in_qdrant=True)
