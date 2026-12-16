"""Historique privé. Le contexte reformule la recherche et ne sert jamais de source."""
from hashlib import sha256
import json
import re
from uuid import uuid4

from fastapi import HTTPException

from app.models.assistant_turn import AssistantTurn
from app.models.document import Document
from app.models.passage import Passage
from app.services.ai_assistant import ai_assistant_service
from app.services.semantic import scope


def context(db, user, project_id):
    _, version = ai_assistant_service.dossier(db, user, project_id)
    # Une version de travail peut perdre des documents sans changer d'identifiant.
    rows = (scope(db, project_id, version.id)
            .with_entities(Passage.id, Document.id, Document.updated_at)
            .order_by(Passage.id))
    signature = sha256()
    for row in rows:
        signature.update(repr(tuple(row)).encode())
    return dict(user_id=user.id, project_id=project_id, version_id=version.id,
                fingerprint=signature.hexdigest())


def resolve(question, previous):
    if not previous:
        return question
    year = re.search(r"\b(?:19|20)\d{2}\b", question)
    if year and re.fullmatch(r"(?:et\s+)?(?:(?:pour|en)\s+)?\d{4}\s*[?.!]*", question, re.I):
        if re.search(r"\b(?:19|20)\d{2}\b", previous):
            return re.sub(r"\b(?:19|20)\d{2}\b", year.group(), previous)
        return f"{previous[:780]} en {year.group()} ?"
    if re.match(r"^(?:et\b|pourquoi\b|comment\b|combien\b|qu[’']en est-il|précise\b|peux-tu préciser|à quoi\b)", question, re.I):
        return f"{previous[:400]} {question}"[-800:]
    return question


def ask(db, user, project_id, question, conversation_id=None):
    keys = context(db, user, project_id)
    previous = None
    if conversation_id is not None:
        last = (db.query(AssistantTurn).filter_by(**keys, conversation_id=conversation_id)
                .order_by(AssistantTurn.created_at.desc(), AssistantTurn.id.desc()).first())
        if not last:
            raise HTTPException(404, "Conversation inaccessible pour cette version.")
        previous = last.resolved_question
    else:
        conversation_id = str(uuid4())
    resolved = resolve(question, previous)
    result = ai_assistant_service.answer_question(db, user, project_id, resolved)
    # Le service distant peut avoir pris plusieurs secondes.
    db.expire_all()
    if context(db, user, project_id) != keys:
        raise HTTPException(409, "Dossier modifié. Ouvrez une nouvelle conversation.")
    db.add(AssistantTurn(**keys, conversation_id=conversation_id, question=question,
                         resolved_question=resolved, response_json=json.dumps(result, ensure_ascii=False)))
    db.commit()
    return {**result, "conversation_id": conversation_id, "version_id": keys["version_id"]}


def conversations(db, user, project_id):
    rows = (db.query(AssistantTurn.conversation_id, AssistantTurn.question, AssistantTurn.created_at)
            .filter_by(**context(db, user, project_id))
            .order_by(AssistantTurn.created_at.desc(), AssistantTurn.id.desc()))
    items = {}
    for cid, question, date in rows:
        items.setdefault(cid, {"id": cid, "updated_at": date})["title"] = question[:80]
    return list(items.values())


def history(db, user, project_id, conversation_id):
    rows = (db.query(AssistantTurn).filter_by(**context(db, user, project_id),
                                              conversation_id=conversation_id)
            .order_by(AssistantTurn.created_at, AssistantTurn.id).all())
    if not rows:
        raise HTTPException(404, "Conversation inaccessible pour cette version.")
    return [dict(question=row.question, response=json.loads(row.response_json),
                 created_at=row.created_at) for row in rows]
