"""Une seule copie de travail par projet. Les fichiers stockés restent immuables."""
import uuid
import json

from fastapi import HTTPException

from app.models.audit_log import AuditLog
from app.models.document import Document
from app.models.passage import Passage
from app.models.project import Project
from app.models.version import ProjectVersion
from app.services.permissions import can_manage, require_active


def managed_project(db, project_id, user):
    project = db.query(Project).filter_by(id=project_id).with_for_update().first()
    if not project:
        raise HTTPException(404, "Projet introuvable.")
    if not can_manage(user, project):
        raise HTTPException(403, "Action non autorisée.")
    require_active(project)
    return project


def current_version(db, project):
    version = db.query(ProjectVersion).filter_by(id=project.current_version_id, project_id=project.id).first()
    if not version:
        raise HTTPException(404, "Version du projet introuvable.")
    return version


LISTING_FIELDS = ("title", "city", "region", "sector", "stage", "target_amount_dh", "image_url")


def listing(project, version):
    fields = {key: getattr(version, key) if getattr(version, key, None) is not None else getattr(project, key)
              for key in LISTING_FIELDS}
    if version is not None:
        fields["target_amount_dh"] = version.target_amount_dh
    return fields


def publish_listing(project, version):
    for key, value in listing(project, version).items():
        setattr(version, key, value)
        setattr(project, key, value)
    project.status = version.status = "published"


EVENTS = ("project_submitted", "project_approve", "project_request_changes",
          "project_corrected", "project_drafted", "project_archived")


def record_transition(db, project, version, actor, action, previous, **details):
    db.add(AuditLog(actor_id=actor.id, action=action, entity_type="project", entity_id=project.id,
                    details_json=json.dumps({
                        "version_id": version.id, "version_number": version.version_number,
                        "from": previous, "to": "withdrawn" if action == "project_archived" else version.status,
                        **details,
                    }, ensure_ascii=False)))


def transitions(db, project):
    return db.query(AuditLog).filter_by(entity_type="project", entity_id=project.id).filter(
        AuditLog.action.in_(EVENTS)).order_by(AuditLog.created_at.desc())


def working_copy(db, project, actor, document_id=None):
    version = current_version(db, project)
    if version.status not in ("draft", "changes_requested", "published"):
        raise HTTPException(409, "La version soumise est verrouillée pendant son examen.")
    if version.status == "changes_requested":
        version.status = "draft"
        if project.status != "published":
            project.status = "draft"
        record_transition(db, project, version, actor, "project_corrected", "changes_requested")
    source = None
    if document_id:
        source = db.query(Document).filter_by(
            id=document_id, project_id=project.id, version_id=version.id, processing_status="completed"
        ).first()
        if not source:
            raise HTTPException(409, "Document absent de la version en cours. Actualisez la fiche.")
    if version.status != "published":
        return version, source

    draft = ProjectVersion(
        id=str(uuid.uuid4()), project_id=project.id, version_number=version.version_number + 1,
        summary=version.summary, detailed_description=version.detailed_description,
        team_description=version.team_description, **listing(project, version),
        currency=version.currency, manual_fields=version.manual_fields, extracted_facts=version.extracted_facts,
        missing_fields=version.missing_fields, clarification_questions=version.clarification_questions,
        status="draft",
    )
    db.add(draft)
    record_transition(db, project, draft, actor, "project_drafted", "published")
    project.current_version_id = draft.id
    db.flush()
    selected = None
    facts = json.loads(draft.extracted_facts or "{}")
    for doc in db.query(Document).filter_by(project_id=project.id, version_id=version.id,
                                            processing_status="completed").all():
        copy = Document(
            id=str(uuid.uuid4()), project_id=project.id, version_id=draft.id,
            file_path=doc.file_path, file_name=doc.file_name, file_size_bytes=doc.file_size_bytes,
            mime_type=doc.mime_type, page_count=doc.page_count, processing_status="completed",
            extracted_text_by_page=doc.extracted_text_by_page, created_at=doc.created_at,
        )
        db.add(copy)
        for fact in facts.values():
            for source in [fact, *fact.get("alternatives", [])]:
                if source.get("document_id") == doc.id:
                    source["document_id"] = copy.id
        if doc.id == document_id:
            selected = copy
        for passage in doc.passages:
            db.add(Passage(project_id=project.id, version_id=draft.id, document=copy,
                           position=passage.position, header_page=passage.header_page,
                           page_number=passage.page_number, section_title=passage.section_title,
                           content=passage.content, embedding_json=passage.embedding_json))
    draft.extracted_facts = json.dumps(facts, ensure_ascii=False)
    db.flush()
    return draft, selected
