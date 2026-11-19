"""Prescription / report -> structured, checkable Constraints.
Unit II: role prompting, chunking long text, hallucination reduction via verbatim source quotes."""
import base64
import io
import re

from langchain_core.prompts import ChatPromptTemplate
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from core.llm import get_llm, run_config
from core.models import Constraints, HardRule
from core.prompts import load_prompt_text

IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def report_to_text(data: bytes, filename: str) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
    ext = name[name.rfind("."):]
    if ext in IMAGE_TYPES:
        b64 = base64.b64encode(data).decode()
        msg = {"role": "user", "content": [
            {"type": "text", "text": "Transcribe this medical document verbatim as plain text. Output only the text."},
            {"type": "image_url", "image_url": {"url": f"data:{IMAGE_TYPES[ext]};base64,{b64}"}},
        ]}
        return get_llm(temperature=0).invoke([msg], config=run_config("transcribe_report")).content
    raise ValueError(f"Unsupported report type: {filename} (use PDF, PNG or JPG)")


def chunk_text(text: str, size: int = 2000, overlap: int = 200) -> list[str]:
    return RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=overlap).split_text(text)


def _collapse(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def verify_quotes(c: Constraints, source_text: str) -> Constraints:
    """Mark hard rules whose source_quote is not literally in the document as unverified (kept, flagged)."""
    text = _collapse(source_text)
    hard = [r.model_copy(update={"verified": bool(r.source_quote.strip()) and _collapse(r.source_quote) in text})
            for r in c.hard]
    return c.model_copy(update={"hard": hard})


def merge_constraints(parts: list[Constraints]) -> Constraints:
    limits: dict[tuple, HardRule] = {}
    excludes: dict[tuple, HardRule] = {}
    soft, notes, kcal = [], [], None
    for c in parts:
        for r in c.hard:
            if r.kind == "nutrient_limit":
                key = (r.nutrient, r.op, r.scope)
                cur = limits.get(key)
                stricter = cur is None or (r.value < cur.value if r.op == "<=" else r.value > cur.value)
                if stricter:
                    limits[key] = r
            else:
                excludes.setdefault((tuple(sorted(r.items)), r.source_quote), r)
        soft += [s for s in c.soft if s not in soft]
        notes += [n for n in c.notes if n not in notes]
        if c.kcal_target_from_report:
            kcal = min(kcal, c.kcal_target_from_report) if kcal else c.kcal_target_from_report
    return Constraints(hard=list(excludes.values()) + list(limits.values()), soft=soft, notes=notes,
                       kcal_target_from_report=kcal)


def extract_constraints(text: str, llm=None, session_id: str | None = None, chunk_size: int = 2000) -> Constraints:
    prompt = ChatPromptTemplate.from_messages([
        ("system", load_prompt_text("extraction.md")),
        ("human", "Document excerpt:\n\"\"\"\n{chunk}\n\"\"\"\nTranscribe its dietary instructions into the schema."),
    ])
    chain = prompt | (llm or get_llm(temperature=0)).with_structured_output(Constraints)
    chunks = chunk_text(text, size=chunk_size)
    parts = chain.batch([{"chunk": ch} for ch in chunks], config=run_config("extract_constraints", session_id))
    return verify_quotes(merge_constraints(parts), text)
