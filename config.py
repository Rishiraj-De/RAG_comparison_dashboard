import os

from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-20b")

# Deliberately a different model from LLM_MODEL, so it isn't grading its own answers.
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "openai/gpt-oss-120b")

SAFETY_MODEL = os.getenv("SAFETY_MODEL", "openai/gpt-oss-safeguard-20b")

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

# Empty = embedded local Qdrant stored in QDRANT_PATH; set it to use a server or Qdrant Cloud.
QDRANT_URL = os.getenv("QDRANT_URL", "")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY") or None
QDRANT_PATH = "qdrant_data"
QDRANT_COLLECTION = "adv_rag_chunks"

CHUNK_SIZE = 800
CHUNK_OVERLAP = 150

TOP_K = 4
HYBRID_CANDIDATES = 10
RRF_K = 60

MAX_FILE_SIZE_MB = 10
MAX_FILES = 5
MAX_PDF_PAGES = 300
MAX_CHUNKS = 3000
MIN_QUESTION_CHARS = 3
MAX_QUESTION_CHARS = 500
MAX_EXPECTED_ANSWER_CHARS = 2000
MIN_RELEVANCE = 0.20
MIN_RERANK_SCORE = 0.5
RATE_LIMIT_PER_MINUTE = 10
MASK_PII = True
MAX_ANSWER_TOKENS = 700

NOT_FOUND_ANSWER = "I could not find the answer to this question in the uploaded document."
