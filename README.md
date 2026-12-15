# Adv_RAG — Normal vs Advanced RAG Comparison Lab

A document question-answering application that compares a baseline **vector-search RAG** pipeline with an **Advanced RAG** pipeline using **hybrid retrieval (BM25 + vector search), Reciprocal Rank Fusion (RRF), and cross-encoder reranking**.

The project includes a web interface for uploading documents and asking questions, plus an evaluation dashboard that compares answer quality, retrieval context, latency, and guardrail activity.

## Overview

Retrieval-Augmented Generation (RAG) systems depend heavily on the quality of the context retrieved before an LLM generates an answer. This project makes that retrieval step observable by running the same question through two pipelines and presenting their results side by side.

- **Normal RAG:** retrieves the top-k chunks using Qdrant vector similarity search.
- **Advanced RAG:** combines BM25 keyword retrieval and Qdrant vector retrieval, merges the ranked results with Reciprocal Rank Fusion, and reranks candidates with a cross-encoder.
- Both pipelines use the same answer-generation prompt and configured LLM, helping isolate the effect of retrieval strategy during comparison.

## Key Features

- Upload multiple PDF and TXT documents through the web interface.
- Extract document text, split it into overlapping chunks, and retain source/page metadata.
- Generate embeddings with `sentence-transformers/all-MiniLM-L6-v2`.
- Store and retrieve document chunks using Qdrant (local storage by default, with optional Qdrant server configuration).
- Compare vector-only retrieval against hybrid retrieval with BM25, RRF, and cross-encoder reranking.
- Generate answers grounded in retrieved document excerpts, with source citations.
- Skip LLM answer generation when retrieved content does not meet the configured relevance threshold.
- Apply input, document, prompt-injection, output, and safety checks through the guardrails module.
- Evaluate both answers with an LLM judge and display the results in a dashboard.
- Inspect retrieved chunks, retrieval/generation timing, token usage, evaluation results, and guardrail events.

## Architecture

### 1. Document Ingestion

1. The user uploads PDF or TXT files.
2. The application validates file type and size.
3. PDF/TXT text is extracted and cleaned.
4. Text is split into chunks using `RecursiveCharacterTextSplitter` with configurable chunk size and overlap.
5. Detected prompt-injection phrases are removed from chunk text.
6. Chunks are embedded and stored in Qdrant.

### 2. Normal RAG Pipeline

1. Run vector similarity search against Qdrant.
2. Select the configured top-k chunks.
3. Check whether the best similarity score meets the relevance threshold.
4. If relevant, pass the retrieved context to the LLM to generate a cited answer; otherwise return the configured not-found response.

### 3. Advanced RAG Pipeline

1. Run BM25 keyword search and Qdrant vector search independently.
2. Merge the ranked candidate lists using Reciprocal Rank Fusion (RRF).
3. Score question–chunk pairs with a cross-encoder reranker.
4. Select the highest-ranked chunks.
5. Apply the same relevance/answer-generation flow used by the baseline pipeline.

### 4. Evaluation

After both systems answer a question, an LLM judge evaluates their outputs. The dashboard presents the available metrics:

- **Faithfulness:** proportion of answer claims supported by the retrieved context.
- **Answer Relevancy:** how well the answer addresses the question.
- **Context Relevance:** proportion of retrieved chunks judged useful for the question.
- **Context Precision:** ranking-aware measure of how useful retrieved chunks are near the top.
- **Context Recall:** proportion of expected-answer facts found in the retrieved context; available when an expected answer is supplied.
- **Answer Similarity:** semantic similarity between the generated answer and expected answer; available when an expected answer is supplied.
- **Latency:** retrieval, generation, and total response timing are recorded for comparison.

The dashboard also shows per-question results, average metric scores, guardrail activity, and the selected winner when an overall comparison score is available.

## Tech Stack

| Area | Technologies |
|---|---|
| Language | Python |
| API / Backend | FastAPI, Uvicorn |
| RAG Orchestration | LangChain |
| LLM Provider | Groq |
| Embeddings | Hugging Face Sentence Transformers |
| Reranking | Sentence Transformers Cross-Encoder |
| Vector Database | Qdrant |
| Keyword Retrieval | BM25 (`rank-bm25`) |
| Document Processing | PyMuPDF, LangChain Text Splitters |
| Frontend | HTML, CSS, JavaScript |
| Evaluation | LLM-as-a-Judge, NumPy |

## Project Structure

```text
Adv_RAG/
├── static/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   ├── app.js
│   │   ├── common.js
│   │   ├── dashboard.js
│   │   └── effects.js
│   ├── dashboard.html
│   └── index.html
├── advanced_rag.py       # Hybrid retrieval, RRF, and reranking pipeline
├── app.py                # FastAPI application and API endpoints
├── config.py             # Environment-backed configuration
├── document_loader.py    # PDF/TXT extraction and chunking
├── evaluation.py         # LLM judge and evaluation metrics
├── guardrails.py         # Input, document, output, and safety checks
├── knowledge_base.py     # BM25 and vector retrieval interface
├── models.py             # LLM, embedding, and reranker initialization
├── normal_rag.py         # Baseline vector-search RAG pipeline
├── rag_common.py         # Shared answer generation and result formatting
├── vector_db.py          # Qdrant storage and retrieval
├── requirements.txt
└── pyproject.toml
```

## Getting Started

### Prerequisites

- Python **3.13 or newer** (as declared in `pyproject.toml`).
- A Groq API key for answer generation and LLM-based evaluation.
- Internet access for the configured Groq API and for downloading the embedding/reranker models on first use.
- Git, if cloning the repository.

### 1. Clone the Repository

```bash
git clone https://github.com/<your-username>/Adv_RAG.git
cd Adv_RAG
```

### 2. Create and Activate a Virtual Environment

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3.13 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key

# Optional: override the default models
LLM_MODEL=openai/gpt-oss-20b
JUDGE_MODEL=openai/gpt-oss-120b
SAFETY_MODEL=openai/gpt-oss-safeguard-20b

# Optional: use a Qdrant server or Qdrant Cloud instead of local storage
# QDRANT_URL=https://your-qdrant-instance
# QDRANT_API_KEY=your_qdrant_api_key
```

Keep `.env` private. Do not commit API keys or other credentials to GitHub.

If `QDRANT_URL` is not set, the application uses local Qdrant storage in the `qdrant_data/` directory.

### 5. Run the Application

```bash
uvicorn app:app --reload
```

Open the local address printed by Uvicorn (normally `http://127.0.0.1:8000`).

## Using the Application

1. Open the **Ask** page.
2. Upload one or more PDF or TXT documents.
3. Enter a question about the uploaded content.
4. Optionally provide the expected/correct answer to enable context-recall and answer-similarity evaluation.
5. Select **Ask both systems**.
6. Compare the Normal RAG and Advanced RAG answers, retrieved chunks, scores, and timing.
7. Open the **Evaluation** page to review the LLM-judge results and dashboard charts.

The application currently configures limits for file size, number of uploaded files, PDF pages, chunk count, and question length in `config.py`.

## Configuration

Important settings are defined in `config.py`, including:

- `TOP_K`: number of chunks passed to answer generation.
- `HYBRID_CANDIDATES`: number of candidates requested from each retrieval method in Advanced RAG.
- `RRF_K`: RRF ranking constant.
- `CHUNK_SIZE` and `CHUNK_OVERLAP`: document chunking parameters.
- `MIN_RELEVANCE` and `MIN_RERANK_SCORE`: retrieval relevance thresholds.
- `MAX_FILE_SIZE_MB`, `MAX_FILES`, `MAX_PDF_PAGES`, and `MAX_CHUNKS`: ingestion limits.
- `LLM_MODEL`, `JUDGE_MODEL`, and `SAFETY_MODEL`: model settings read through environment variables.

Change configuration thoughtfully and evaluate the impact on retrieval quality, latency, and answer quality.

## API Endpoints

The FastAPI backend exposes these main endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/status` | Check server, model, vector database, and document status |
| `POST` | `/api/upload` | Upload and index PDF/TXT documents |
| `POST` | `/api/ask` | Run both RAG pipelines for a question |
| `GET` | `/api/runs` | Retrieve comparison runs and guardrail events |
| `GET` | `/api/runs/{run_id}` | Retrieve a specific run |
| `POST` | `/api/runs/{run_id}/evaluate` | Retry evaluation for a run |
| `DELETE` | `/api/runs` | Clear run history and guardrail events |

## Security and Responsible Use

- Store API keys in `.env` and keep that file out of version control.
- The application includes checks for allowed file types, file size, question length, request rate, prompt-injection phrases, and potentially unsafe requests.
- Uploaded document content is treated as untrusted context by the answer prompt.
- Guardrails are defense-in-depth checks, not a guarantee that every malicious input or unsafe output will be detected.
- Avoid uploading confidential, personal, or sensitive documents unless you are authorized to process them and understand the data handling of the services you use.

## Current Scope and Limitations

- PDF ingestion extracts text; scanned/image-only PDFs are rejected when no text can be extracted.
- Supported upload formats are PDF and TXT.
- LLM answer generation and LLM-as-a-judge evaluation require a working Groq API configuration.
- Embedding and reranker models are downloaded through Sentence Transformers and may require a first-run download.
- Evaluation metrics that depend on a human-provided expected answer are unavailable when no expected answer is supplied.
- The dashboard compares the configured pipelines and metrics; results depend on the selected models, documents, questions, and configuration.

## Future Improvements

Potential directions for extending the project:

- Add a repeatable benchmark dataset with manually verified questions and reference answers.
- Export evaluation runs and comparison reports.
- Add support for additional document formats and OCR for scanned PDFs.
- Persist evaluation history across application restarts.
- Experiment with retrieval parameters and additional reranking strategies.

## Author

**Rishiraj De**  
Computer Science and Engineering  
[GitHub](https://github.com/Rishiraj-De) · [LinkedIn](https://www.linkedin.com/in/rishiraj-cse/)

---

If you find this project useful, consider giving the repository a ⭐ on GitHub.
