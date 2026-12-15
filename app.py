import copy
import threading
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import config
import guardrails
from advanced_rag import answer_with_advanced_rag
from document_loader import load_pdf, load_txt, split_into_chunks
from evaluation import evaluate_system, pick_winner
import vector_db
from guardrails import GuardrailError
from knowledge_base import KnowledgeBase, load_saved_knowledge_base
from normal_rag import answer_with_normal_rag

app = FastAPI(title="RAG Comparison Lab")


def load_document_from_qdrant() -> KnowledgeBase | None:
    try:
        kb = load_saved_knowledge_base()
    except Exception as error:
        print("Could not load the saved document from Qdrant:", repr(error))
        return None
    if kb:
        print(f"Loaded {', '.join(kb.file_names)} ({len(kb.chunks)} chunks) from Qdrant.")
    return kb


state = {"kb": load_document_from_qdrant(), "runs": []}
# Requests and background grading run in separate threads and share `state`.
lock = threading.Lock()


@app.middleware("http")
async def no_cache_for_frontend(request: Request, call_next):
    response = await call_next(request)
    if not request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.exception_handler(GuardrailError)
def handle_guardrail_error(request: Request, error: GuardrailError):
    guardrails.log_event(error.kind, error.message)
    status = 429 if error.kind == "rate_limited" else 400
    return JSONResponse(status_code=status, content={"detail": error.message, "guardrail": error.kind})


def friendly_llm_error(error: Exception) -> str:
    name = type(error).__name__
    if isinstance(error, RuntimeError) and "GROQ_API_KEY" in str(error):
        return str(error)
    if name == "RateLimitError":
        return "Groq's free-tier rate limit was reached. Wait about a minute and try again."
    if name == "AuthenticationError":
        return "Groq rejected the API key. Check GROQ_API_KEY in the .env file."
    if name == "NotFoundError":
        return "Groq does not know one of the model names. Change LLM_MODEL / JUDGE_MODEL in .env."
    if name in ("APIConnectionError", "APITimeoutError", "ConnectError"):
        return "Could not reach Groq. Check your internet connection."
    return f"The LLM call failed ({name}). Check the server terminal for details."


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@app.get("/api/status")
def status():
    kb = state["kb"]
    return {
        "api_key_set": bool(config.GROQ_API_KEY),
        "models": {
            "llm": config.LLM_MODEL,
            "judge": config.JUDGE_MODEL,
            "safety": config.SAFETY_MODEL or "off",
            "embeddings": config.EMBEDDING_MODEL,
            "reranker": config.RERANKER_MODEL,
            "vector_db": vector_db.WHERE,
        },
        "document": None if kb is None else {
            "files": kb.file_names, "pages": kb.pages, "chunks": len(kb.chunks),
            "vector_db": vector_db.WHERE,
        },
        "limits": {
            "max_file_mb": config.MAX_FILE_SIZE_MB,
            "max_files": config.MAX_FILES,
            "max_question_chars": config.MAX_QUESTION_CHARS,
        },
    }


@app.post("/api/upload")
def upload(request: Request, files: list[UploadFile] = File(...)):
    guardrails.check_rate_limit("upload:" + client_ip(request), limit=5)

    if len(files) > config.MAX_FILES:
        raise GuardrailError(f"Please upload at most {config.MAX_FILES} files at once.", "file_rejected")

    max_bytes = config.MAX_FILE_SIZE_MB * 1024 * 1024
    all_pages = []
    file_names = []
    for uploaded in files:
        name = guardrails.clean_filename(uploaded.filename)
        data = uploaded.file.read(max_bytes + 1)
        extension = guardrails.check_file(name, data)
        pages = load_pdf(data, name) if extension == ".pdf" else load_txt(data, name)
        all_pages.extend(pages)
        file_names.append(name)

    chunks, injections_removed = split_into_chunks(all_pages)
    if injections_removed:
        guardrails.log_event(
            "injection_removed",
            f"{injections_removed} hidden instruction(s) removed from {', '.join(file_names)}",
        )

    try:
        kb = KnowledgeBase(chunks, file_names, pages=len(all_pages))
    except Exception as error:
        print("Qdrant error:", repr(error))
        with lock:
            state["kb"] = None
        raise HTTPException(
            status_code=500,
            detail=f"Could not save the document in Qdrant ({type(error).__name__}). "
            "If you use Qdrant Cloud, check QDRANT_URL and QDRANT_API_KEY in .env.",
        )

    with lock:
        state["kb"] = kb

    return {
        "files": file_names,
        "pages": len(all_pages),
        "chunks": len(chunks),
        "injections_removed": injections_removed,
        "vector_db": vector_db.WHERE,
    }


class AskRequest(BaseModel):
    question: str
    expected_answer: str | None = None


@app.post("/api/ask")
def ask(body: AskRequest, request: Request, background_tasks: BackgroundTasks):
    guardrails.check_rate_limit("ask:" + client_ip(request))

    kb = state["kb"]
    if kb is None:
        raise HTTPException(status_code=400, detail="Please upload a document first.")

    question = guardrails.check_question(body.question)
    expected = guardrails.check_expected_answer(body.expected_answer)
    guardrails.llm_safety_check(question)

    try:
        normal = answer_with_normal_rag(question, kb)
        advanced = answer_with_advanced_rag(question, kb)
    except Exception as error:
        print("LLM error:", repr(error))
        raise HTTPException(status_code=502, detail=friendly_llm_error(error))

    run = {
        "id": uuid.uuid4().hex[:8],
        "time": datetime.now().strftime("%H:%M:%S"),
        "question": question,
        "expected_answer": expected,
        "document": ", ".join(kb.file_names),
        "normal": normal,
        "advanced": advanced,
        "eval_status": "pending",
        "eval_error": None,
        "winner": None,
    }

    if not normal["answered_by_llm"] and not advanced["answered_by_llm"]:
        run["eval_status"] = "skipped"
        guardrails.log_event("off_topic", f"Not related to the document: {question}")
    else:
        background_tasks.add_task(evaluate_run, run["id"])

    with lock:
        state["runs"].append(run)
        return copy.deepcopy(run)


def find_run(run_id: str) -> dict:
    for run in state["runs"]:
        if run["id"] == run_id:
            return run
    raise HTTPException(status_code=404, detail="Run not found.")


def evaluate_run(run_id: str) -> None:
    with lock:
        run = next((r for r in state["runs"] if r["id"] == run_id), None)
        if run is None:
            return
        run["eval_status"] = "running"
        run["eval_error"] = None
        question, expected = run["question"], run["expected_answer"]
        normal, advanced = copy.deepcopy(run["normal"]), copy.deepcopy(run["advanced"])

    try:
        normal_eval = evaluate_system(question, normal, expected)
        advanced_eval = evaluate_system(question, advanced, expected)
    except Exception as error:
        print("Evaluation error:", repr(error))
        with lock:
            run["eval_status"] = "error"
            run["eval_error"] = friendly_llm_error(error)
        return

    with lock:
        run["normal"]["evaluation"] = normal_eval
        run["advanced"]["evaluation"] = advanced_eval
        run["winner"] = pick_winner(normal_eval, advanced_eval)
        run["eval_status"] = "done"


@app.post("/api/runs/{run_id}/evaluate")
def retry_evaluation(run_id: str, background_tasks: BackgroundTasks):
    with lock:
        run = find_run(run_id)
        if run["eval_status"] in ("pending", "running"):
            raise HTTPException(status_code=409, detail="This run is already being evaluated.")
        if run["eval_status"] == "skipped":
            raise HTTPException(status_code=400, detail="This question was stopped by a guardrail; nothing to grade.")
        run["eval_status"] = "pending"
    background_tasks.add_task(evaluate_run, run_id)
    return {"ok": True}


@app.get("/api/runs")
def list_runs():
    with lock:
        return {
            "runs": copy.deepcopy(state["runs"]),
            "guardrail_events": list(reversed(guardrails.guardrail_events)),
        }


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    with lock:
        return copy.deepcopy(find_run(run_id))


@app.delete("/api/runs")
def clear_runs():
    with lock:
        state["runs"].clear()
        guardrails.guardrail_events.clear()
    return {"ok": True}


STATIC_DIR = Path(__file__).parent / "static"
# Must stay last: a mount at "/" would shadow the /api routes registered after it.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
