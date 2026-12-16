import json
from app.services.agents.extractor import extract
from app.services.agents.enrichment import enrich
from app.services.agents.orchestrator import ProcessingRun, STAGES
from app.services.agents.control import audit, completeness
from app.services.agents.synthesis import synthesize, update_suggestions
from typing import Dict, Any
from pathlib import Path
from app.services.agents.reader import read_document, page_text, diagnostics
from app.services import supabase
from sqlalchemy.orm import Session
from app.models.document import Document
from app.models.version import ProjectVersion
from app.models.passage import Passage
from app.services.chunking import index_document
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


        # Étape 1 : Lecture du document avec pagination
        pages = pages if pages is not None else self._extract_pages(document.file_path)
        pages_text = {n: page_text(p) for n, p in pages.items()}
        document.page_count = len(pages_text)
        document.extracted_text_by_page = json.dumps(pages, ensure_ascii=False)

        index_document(self.db, document, pages)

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
            manual = set(json.loads(version.manual_fields or "[]"))
            for key in ("target_amount_dh", "stage", "region", "sector"):
                fact = facts.get(key)
                was_generated = key in old and old[key]["value"] == getattr(version, key)
                if key in manual or (key in old and not was_generated):
                    manual.add(key)
                    continue
                if key == "target_amount_dh" and was_generated and (not fact or fact["status"] != "sourced"):
                    version.target_amount_dh = None
                elif fact and fact["status"] == "sourced":
                    setattr(version, key, fact["value"])
            version.manual_fields = json.dumps(sorted(manual))
            self.db.flush()
        return dict(facts=facts, completeness=completeness(facts), synthesis=synthesis, missing_fields=missing, clarification_questions=questions)

    def _extract_pages(self, file_path: str) -> Dict[str, str]:
        return self.read(lambda: supabase.read(file_path, "documents") if settings.INVESTMAP_SUPABASE
                         else Path(file_path).read_bytes())

    read_pages = staticmethod(read_document)
