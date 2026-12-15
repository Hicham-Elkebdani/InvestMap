"""Suivi en direct dans le processus FastAPI et bilan durable dans audit_logs."""
import json
from contextlib import contextmanager
from copy import deepcopy
from threading import Lock
from uuid import uuid4

from fastapi import HTTPException

from app.models.audit_log import AuditLog

STAGES = ("Lecture", "Extraction", "Synthèse", "Contrôle")
MAX_ATTEMPTS = 3
_active = {}
_guard = Lock()


class ProcessingRun:
    def __init__(self):
        self.state = dict(id=str(uuid4()), status="running", steps=[], error=None)

    def step(self, name, operation, describe):
        step = dict(name=name, attempts=0, status="running", result=None, errors=[])
        with _guard:
            self.state["steps"].append(step)
        for attempt in range(1, MAX_ATTEMPTS + 1):
            with _guard:
                step["attempts"] = attempt
            try:
                result = operation()
                message = describe(result)
            except Exception as exc:
                permanent = isinstance(exc, HTTPException) and exc.status_code < 500
                with _guard:
                    step["errors"].append(type(exc).__name__)
                    if permanent or attempt == MAX_ATTEMPTS:
                        step["status"] = "failed"
                        raise
            else:
                with _guard:
                    step.update(status="completed", result=message)
                return result

    def finish(self, db, project_id, actor_id, error=None):
        with _guard:
            self.state.update(status="failed" if error else "completed", error=error)
            snapshot = json.dumps(self.state, ensure_ascii=False)
        db.add(AuditLog(actor_id=actor_id, entity_type="processing", entity_id=project_id,
                        action="pipeline_" + self.state["status"], details_json=snapshot))
        db.commit()


def progress(db, project_id):
    with _guard:
        if project_id in _active:
            return deepcopy(_active[project_id].state)
    log = db.query(AuditLog).filter_by(entity_id=project_id, entity_type="processing").order_by(
        AuditLog.created_at.desc()).first()
    return json.loads(log.details_json) if log else dict(status="idle", steps=[])


@contextmanager
def processing(db, project_id, actor_id):
    run = ProcessingRun()
    with _guard:
        if project_id in _active:
            raise HTTPException(409, "Un traitement est déjà en cours pour ce projet.")
        _active[project_id] = run
    try:
        yield run
        run.finish(db, project_id, actor_id)
    except Exception as exc:
        db.rollback()
        if isinstance(exc, HTTPException) and exc.status_code < 500:
            run.finish(db, project_id, actor_id, str(exc.detail))
            raise
        message = "Échec du traitement. Les modifications du dossier ont été annulées."
        run.finish(db, project_id, actor_id, message)
        raise HTTPException(503, message) from exc
    finally:
        with _guard:
            _active.pop(project_id, None)
