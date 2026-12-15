"""Lecture locale, une entrée par page physique, même en cas d’échec OCR."""
import os
import re
import shutil
import subprocess
import sys
import threading
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import HTTPException
from pypdf import PdfReader
import pypdfium2 as pdfium

_RENDER = threading.Lock()


def ocr(image):
    with TemporaryDirectory() as folder:
        path = Path(folder) / "scan.png"
        image.save(path)
        env = os.environ.copy()
        if sys.platform == "win32":
            env["INVESTMAP_OCR_IMAGE"] = str(path)
            script = Path(__file__).with_name("windows_ocr.ps1").read_text(encoding="utf-8")
            command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script]
        elif shutil.which("tesseract"):
            command = ["tesseract", str(path), "stdout", "-l", os.getenv("INVESTMAP_OCR_LANG", "fra+eng")]
        else:
            raise OSError("OCR indisponible")
        result = subprocess.run(command, check=True, env=env, capture_output=True, timeout=25,
                                encoding="utf-8", errors="replace")
        return result.stdout.strip()


def render(content, index):
    # PDFium ne doit pas être appelé simultanément depuis plusieurs threads.
    with _RENDER, pdfium.PdfDocument(content) as pdf:
        page = pdf[index]
        scale = min(3, 3000 / max(page.get_size()))
        return page.render(scale=scale).to_pil().copy()


def format_lines(text):
    lines, tables, sections = [], [], []
    for line in text.splitlines():
        if not line.strip():
            continue
        cells = [part.strip() for part in re.split(r"\s{3,}", line.strip())]
        if len(cells) > 1:
            tables.append(cells)
        elif len(cells[0]) <= 85 and (cells[0].isupper() or re.match(
            r"^(?:\d+[.)] |résumé|équipe|solution|marché|financ|problème|concurrence|prévisions|annexe)",
            cells[0], re.I
        )):
            sections.append(cells[0])
        lines.append(" | ".join(cells))
    return "\n".join(lines), tables, sections


def read_document(content):
    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted or not len(reader.pages):
            raise ValueError()
    except Exception:
        raise HTTPException(400, "PDF illisible, vide ou protégé par mot de passe.") from None
    result = {}
    for index, page in enumerate(reader.pages):
        try:
            text = page.extract_text(extraction_mode="layout", layout_mode_space_vertically=False) or ""
        except Exception:
            text = ""
        method, warning = "text", None
        if not any(c.isalnum() for c in text) or re.fullmatch(r"\s*(?:page\s*)?\d+\s*(?:/\s*\d+)?\s*", text, re.I):
            method = "ocr"
            try:
                text = ocr(render(content, index))
            except Exception:
                text = ""
                warning = "Échec de la lecture OCR. Vérifiez le scan et le moteur local."
        text, tables, sections = format_lines(text)
        if not any(c.isalnum() for c in text):
            text, tables, sections = "", [], []
            warning = warning or "Page vide ou illisible."
        result[str(index + 1)] = dict(text=text, method=method, warning=warning,
                                      tables=tables, sections=sections)
    return result


def page_text(page):
    return page["text"] if isinstance(page, dict) else page


def diagnostics(pages):
    return [dict(page=int(n), method=p["method"], warning=p["warning"], sections=p["sections"],
                 tables=len(p["tables"])) for n, p in pages.items() if isinstance(p, dict)]
