"""Passages reproductibles. Une page de données et éventuellement une page d'en-tête."""
import re
from dataclasses import dataclass
from uuid import NAMESPACE_URL, uuid5

from app.models.passage import Passage
from app.services.embeddings import embed_rows
from app.services.agents.reader import page_text

MAX_CHARS = 600


@dataclass(frozen=True)
class Chunk:
    page: int
    section: str
    text: str
    header_page: int | None = None


def split_paragraph(text):
    # Préférer une phrase entière, puis un espace. Les mots très longs restent bornés.
    while len(text) > MAX_CHARS:
        cut = max(text.rfind(mark, 0, MAX_CHARS) for mark in (". ", "! ", "? ")) + 1
        if cut < MAX_CHARS // 2:
            cut = text.rfind(" ", 0, MAX_CHARS)
        if cut <= 0:
            cut = MAX_CHARS
        yield text[:cut].strip()
        text = text[cut:].lstrip()
    if text:
        yield text


def chunks(pages):
    section = ""
    carry = None
    for number, page in sorted(pages.items(), key=lambda item: int(item[0])):
        n = int(number)
        headings = set(page.get("sections", [])) if isinstance(page, dict) else set()
        lines = [s.strip() for s in page_text(page).splitlines()]
        lines = [s for s in lines if not re.fullmatch(r"(?:page\s*)?\d+\s*/\s*\d+", s, re.I)]
        start = 0
        previous, carry = carry, None
        while start < len(lines):
            line = lines[start]
            start += 1
            if not line:
                continue
            if "|" in line:
                rows = [line]
                while start < len(lines) and "|" in lines[start]:
                    rows.append(lines[start])
                    start += 1
                width = line.count("|")
                continued = (previous and previous[0] == n - 1 and previous[1].count("|") == width
                             and (line == previous[1] or re.search(r"\d", line)))
                if continued:
                    _, header, origin = previous
                    if rows[0] == header:
                        rows.pop(0)
                        origin = n
                elif (len(rows) > 1 or start == len(lines)) and not re.search(r"\d", line.split("|")[0]):
                    header, origin = (rows.pop(0), n) if not re.search(r"\d+[\s.,]*\d*\s*(?:DH|MAD|%)", line, re.I) else ("", None)
                else:
                    header, origin = "", None
                if header and not any(lines[start:]):
                    carry = (n, header, origin)
                if not rows:
                    yield Chunk(n, section, header, origin)
                for row in rows:
                    for part in split_paragraph(row):
                        yield Chunk(n, section, (header + "\n" + part).strip(), origin)
            elif (line in headings or line.isupper()) and ":" not in line and len(line) <= 85 and not re.search(r"\d+\s*DH", line, re.I):
                section = line
                if not any(lines[start:]):
                    yield Chunk(n, section, line)
            else:
                paragraph = [line]
                while start < len(lines):
                    following = lines[start]
                    if (not following or following in headings or following.isupper() or "|" in following
                            or re.match(r"^[-•]|^.{1,40}:", following) or paragraph[-1].endswith((".", "!", "?"))):
                        break
                    paragraph.append(following)
                    start += 1
                for part in split_paragraph(" ".join(paragraph)):
                    yield Chunk(n, section, part)
            previous = None


def passage_id(document_id, index, chunk):
    return str(uuid5(NAMESPACE_URL, f"investmap/{document_id}/{index}/{chunk.page}/{chunk.header_page}/{chunk.section}/{chunk.text}"))


def index_document(db, document, pages):
    """Ne modifie ni les faits ni les versions. La transaction appartient à l'appelant."""
    rows = []
    for index, chunk in enumerate(chunks(pages)):
        rows.append(Passage(
            id=passage_id(document.id, index, chunk), project_id=document.project_id,
            version_id=document.version_id, document_id=document.id, position=index,
            page_number=chunk.page, header_page=chunk.header_page, section_title=chunk.section,
            content=chunk.text,
        ))
    embed_rows(rows)
    db.query(Passage).filter_by(project_id=document.project_id, version_id=document.version_id,
                                document_id=document.id).delete(synchronize_session="fetch")
    db.add_all(rows)
    db.flush()
    return rows
