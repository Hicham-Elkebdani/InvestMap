import json
from app.services.agents.extractor import extract
from app.services.agents.enrichment import enrich
from app.services.agents.orchestrator import ProcessingRun, STAGES
from app.services.agents.control import audit, completeness
from app.services.agents.synthesis import synthesize, update_suggestions
from typing import Dict, Any, List
from pathlib import Path
from app.services.agents.reader import read_document, page_text, diagnostics
from app.services import supabase
from sqlalchemy.orm import Session
from app.models.document import Document
from app.models.version import ProjectVersion
from app.models.passage import Passage
from app.models.project import Project
from app.config import settings

class PDFProcessingPipeline:
    def __init__(self, db: Session, run=None):
        self.db = db
        self.run = run or ProcessingRun()

    def read(self, content):
        return self.run.step(STAGES[0], lambda: self.read_pages(content() if callable(content) else content),
                             lambda pages: f"{len(pages)} pages, {sum(bool(p['warning']) for p in pages.values())} à vérifier")

    def process_document(self, document_id: str, version_id: str, *, pages=None, prepare=True) -> Dict[str, Any]:
        document = self.db.query(Document).filter(Document.id == document_id).first()
        version = self.db.query(ProjectVersion).filter(ProjectVersion.id == version_id).first()
        if (not document or not version or document.version_id != version.id
                or document.project_id != version.project_id):
            raise ValueError("Document ou version introuvable")

        project = self.db.query(Project).filter(Project.id == version.project_id).first()

        # Étape 1 : Lecture du document avec pagination
        pages = pages if pages is not None else self._extract_pages(document.file_path)
        pages_text = {n: page_text(p) for n, p in pages.items()}
        document.page_count = len(pages_text)
        document.extracted_text_by_page = json.dumps(pages, ensure_ascii=False)

        # Idempotence : Supprimer les passages préexistants pour cette version avant ré-insertion
        self.db.query(Passage).filter(
            Passage.version_id == version.id,
            Passage.document_id == document.id
        ).delete()

        # Indexation de morceaux courts avec page source conservée.
        for page_num_str, text in pages_text.items():
            page_num = int(page_num_str)
            for idx, chunk in enumerate(self._chunk_text(text)):
                passage = Passage(
                    project_id=project.id,
                    version_id=version.id,
                    document_id=document.id,
                    page_number=page_num,
                    section_title=next(iter(pages[page_num_str]["sections"]), f"Page {page_num} - Section {idx + 1}"),
                    content=chunk,
                    embedding_json=None
                )
                self.db.add(passage)

        document.processing_status = "completed"
        self.db.flush()
        result = self.prepare_version(version, prepare)
        return dict(result, status="completed", page_count=len(pages), reading=diagnostics(pages))

    def prepare_version(self, version, prepare=True):
        self.db.flush()
        documents = self.db.query(Document).filter_by(
            project_id=version.project_id, version_id=version.id, processing_status="completed"
        ).order_by(Document.created_at, Document.id).all()
        sources = []
        for doc in documents:
            pages = json.loads(doc.extracted_text_by_page or "{}")
            if not pages:
                for passage in sorted(doc.passages, key=lambda p: (p.page_number, p.section_title or "")):
                    n = str(passage.page_number)
                    pages[n] = pages.get(n, "") + passage.content + "\n"
            sources.append((doc.id, doc.file_name, pages))
        facts, _ = self.run.step(
            STAGES[1], lambda: enrich(extract(sources), sources),
            lambda data: f"{data[1]} · {len(data[0])} champs trouvés",
        )
        proposal = self.run.step(STAGES[2], lambda: synthesize(facts),
                                 lambda data: f"{len(data['sections'])} rubriques préparées")

        def verify():
            issues = audit(facts, sources)
            # Écarter les données invalidées par le contrôle avant de proposer le texte.
            return issues, synthesize(facts) if any(i["issue"] != "missing" for i in issues) else proposal

        missing, synthesis = self.run.step(STAGES[3], verify, lambda data: f"{len(data[0])} points à vérifier")
        questions = [item["question"] for item in missing]
        if prepare and version.status == "draft":
            old = json.loads(version.extracted_facts or "{}")
            update_suggestions(version, old, synthesis)
            version.extracted_facts = json.dumps(facts, ensure_ascii=False)
            version.missing_fields = json.dumps(missing, ensure_ascii=False)
            version.clarification_questions = json.dumps(questions, ensure_ascii=False)
            for key in ("target_amount_dh", "stage", "region", "sector"):
                fact = facts.get(key)
                was_generated = key in old and old[key]["value"] == getattr(version, key)
                if key in old and not was_generated:
                    continue
                if key == "target_amount_dh" and was_generated and (not fact or fact["status"] != "sourced"):
                    version.target_amount_dh = 0
                elif fact and fact["status"] == "sourced":
                    setattr(version, key, fact["value"])
            self.db.flush()
        return dict(facts=facts, completeness=completeness(facts), synthesis=synthesis, missing_fields=missing, clarification_questions=questions)

    @staticmethod
    def _chunk_text(text: str, max_chars: int = 1200, overlap_words: int = 25) -> List[str]:
        words = text.split()
        chunks = []
        start = 0
        while start < len(words):
            end = start
            length = 0
            while end < len(words) and length + len(words[end]) + 1 <= max_chars:
                length += len(words[end]) + 1
                end += 1
            if end == start:
                end += 1
            chunks.append(" ".join(words[start:end]))
            if end == len(words):
                break
            start = max(start + 1, end - overlap_words)
        return chunks

    def _extract_pages(self, file_path: str) -> Dict[str, str]:
        return self.read(lambda: supabase.read(file_path, "documents") if settings.INVESTMAP_SUPABASE
                         else Path(file_path).read_bytes())

    read_pages = staticmethod(read_document)
