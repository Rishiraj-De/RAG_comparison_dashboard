from functools import lru_cache

from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings
from sentence_transformers import CrossEncoder

import config

print("Loading embedding model:", config.EMBEDDING_MODEL)
embeddings = HuggingFaceEmbeddings(
    model_name=config.EMBEDDING_MODEL,
    encode_kwargs={"normalize_embeddings": True},
)

print("Loading reranker model:", config.RERANKER_MODEL)
reranker = CrossEncoder(config.RERANKER_MODEL)


@lru_cache
def get_llm(model_name: str, max_tokens: int = config.MAX_ANSWER_TOKENS, max_retries: int = 2) -> ChatGroq:
    if not config.GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is missing. Add it to the .env file and restart the server.")

    extra = {}
    if "gpt-oss" in model_name:
        extra["reasoning_effort"] = "low"

    return ChatGroq(
        model=model_name,
        api_key=config.GROQ_API_KEY,
        temperature=0,
        max_tokens=max_tokens,
        timeout=60,
        max_retries=max_retries,
        **extra,
    )
