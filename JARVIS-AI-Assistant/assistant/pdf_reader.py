"""PDF validation, text extraction and simple keyword retrieval (no heavy AI needed)."""
import re
import shutil
import uuid
from pathlib import Path

import config


class PDFError(Exception):
    pass


STOPWORDS = set("the a an and or of to in on for is are was were be it this that with as by at from what "
                "how why who which when does do did can you me about tell explain".split())


def validate_pdf(path) -> Path:
    path = Path(path)
    if path.suffix.lower() != ".pdf" or not path.is_file():
        raise PDFError("Please choose a valid .pdf file.")
    if path.stat().st_size > config.MAX_PDF_MB * 1024 * 1024:
        raise PDFError(f"PDF is larger than {config.MAX_PDF_MB} MB.")
    with open(path, "rb") as f:
        if f.read(5) != b"%PDF-":
            raise PDFError("This file is not a real PDF.")
    return path


def extract_text(path) -> tuple[str, int]:
    """Return (text, page_count)."""
    path = validate_pdf(path)
    try:
        import fitz  # PyMuPDF
        with fitz.open(path) as doc:
            pages = len(doc)
            text = "\n".join(page.get_text() for page in doc)
    except Exception as exc:
        raise PDFError(f"Could not read this PDF: {exc}")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 20:
        raise PDFError("No readable text found. It may be a scanned image PDF.")
    return text, pages


def store_pdf_copy(src, user_id: int) -> Path:
    folder = config.PDF_DIR / str(user_id)
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f"{uuid.uuid4().hex}.pdf"
    shutil.copy2(src, dest)
    return dest


def chunk_text(text: str, size: int = config.PDF_CHUNK_SIZE, overlap: int = 150) -> list[str]:
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start:start + size])
        start += size - overlap
    return chunks


def _words(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 2 and w not in STOPWORDS]


def top_chunks(question: str, text: str, k: int = config.PDF_TOP_CHUNKS) -> list[str]:
    chunks = chunk_text(text)
    q = set(_words(question))
    scored = []
    for i, ch in enumerate(chunks):
        words = _words(ch)
        scored.append((sum(words.count(w) for w in q), -i, ch))
    scored.sort(reverse=True)
    if not scored or scored[0][0] == 0:
        return chunks[:k]
    return [c for _, _, c in scored[:k]]


def sample_for_summary(text: str, max_chars: int = config.MAX_SUMMARY_CHARS) -> str:
    """Whole text if short, else start + middle + end."""
    if len(text) <= max_chars:
        return text
    part = max_chars // 3
    mid = len(text) // 2
    return "\n...\n".join([text[:part], text[mid - part // 2: mid + part // 2], text[-part:]])
