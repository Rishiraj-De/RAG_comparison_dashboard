import pymupdf
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

import config
from guardrails import GuardrailError, remove_injections


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")

    lines = [" ".join(line.split()) for line in text.split("\n")]
    text = "\n".join(lines)

    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text.strip()


def load_pdf(file_bytes: bytes, filename: str) -> list[Document]:
    try:
        pdf = pymupdf.open(stream=file_bytes, filetype="pdf")
    except Exception:
        raise GuardrailError(f"'{filename}' could not be opened. The PDF may be damaged.", "file_rejected")

    if pdf.needs_pass:
        raise GuardrailError(f"'{filename}' is password-protected. Please upload an unlocked PDF.", "file_rejected")

    if len(pdf) > config.MAX_PDF_PAGES:
        raise GuardrailError(
            f"'{filename}' has {len(pdf)} pages. The limit is {config.MAX_PDF_PAGES}.", "file_rejected"
        )

    pages = []
    for page_index in range(len(pdf)):
        text = clean_text(pdf[page_index].get_text("text"))
        if text:
            pages.append(
                Document(page_content=text, metadata={"source": filename, "page": page_index + 1})
            )
    pdf.close()

    if not pages:
        raise GuardrailError(
            f"No text was found in '{filename}'. It is probably a scanned PDF (only images).",
            "file_rejected",
        )
    return pages


def load_txt(file_bytes: bytes, filename: str) -> list[Document]:
    text = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = file_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    text = clean_text(text or "")
    if not text:
        raise GuardrailError(f"'{filename}' contains no readable text.", "file_rejected")

    return [Document(page_content=text, metadata={"source": filename, "page": None})]


def split_into_chunks(pages: list[Document]) -> tuple[list[Document], int]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE,
        chunk_overlap=config.CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(pages)

    if len(chunks) > config.MAX_CHUNKS:
        raise GuardrailError(
            f"The document is too large ({len(chunks)} chunks, limit {config.MAX_CHUNKS}). "
            "Please upload a smaller file.",
            "file_rejected",
        )

    injections_removed = 0
    for chunk_id, chunk in enumerate(chunks):
        chunk.page_content, count = remove_injections(chunk.page_content)
        injections_removed += count
        chunk.metadata["chunk_id"] = chunk_id

    return chunks, injections_removed
