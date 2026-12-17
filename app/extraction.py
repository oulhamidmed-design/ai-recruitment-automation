"""Raw text from a CV file (PDF, DOCX or TXT)."""

import io
from pathlib import Path


class UnsupportedFile(ValueError):
    pass


def extract_text(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader

        text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(content)).pages)
    elif suffix == ".docx":
        from docx import Document

        doc = Document(io.BytesIO(content))
        parts = [p.text for p in doc.paragraphs]
        for table in doc.tables:  # many CV templates put the sidebar in a table
            for row in table.rows:
                parts += [cell.text for cell in row.cells]
        text = "\n".join(parts)
    elif suffix == ".txt":
        text = content.decode("utf-8", errors="replace")
    else:
        raise UnsupportedFile(f"Format non supporté : {suffix or filename} (PDF, DOCX ou TXT)")
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if len(text) < 50:
        raise UnsupportedFile("Le fichier ne contient presque pas de texte (CV scanné ?)")
    return text
