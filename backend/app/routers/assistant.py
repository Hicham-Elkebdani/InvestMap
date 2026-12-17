from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.services import conversations, public_chat
from app.routers.auth import get_current_user

router = APIRouter(prefix="/assistant", tags=["Assistant InvestMap"])

class PublicQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=600)
    previous: str | None = Field(None, min_length=1, max_length=600)


@router.post("/public")
def ask_public(data: PublicQuestion, request: Request, response: Response, db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    public_chat.quota.check(request.client.host if request.client else "unknown")
    return public_chat.answer(db, data.question, data.previous)


class AskQuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_id: str
    question: str = Field(max_length=800)
    conversation_id: str | None = Field(default=None, min_length=1, max_length=36)

@router.post("/ask")
def ask_question(
    data: AskQuestionRequest,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not data.question.strip():
        raise HTTPException(status_code=400, detail="La question ne peut pas être vide.")

    response.headers["Cache-Control"] = "no-store"
    return conversations.ask(db, current_user, data.project_id, data.question.strip(), data.conversation_id)


@router.get("/conversations/{project_id}")
def list_conversations(project_id: str, response: Response, db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    response.headers["Cache-Control"] = "no-store"
    return conversations.conversations(db, user, project_id)


@router.get("/conversations/{project_id}/{conversation_id}")
def read_conversation(project_id: str, conversation_id: str, response: Response,
                      db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    response.headers["Cache-Control"] = "no-store"
    return conversations.history(db, user, project_id, conversation_id)


@router.get("/sample-questions/{project_id}")
def get_sample_questions(project_id: str):
    return [
        {
            "id": "amount",
            "question": "Quel montant ce projet recherche-t-il ?",
            "category": "Besoin de financement"
        },
        {
            "id": "technology",
            "question": "Quelle solution propose ce projet ?",
            "category": "Solution"
        },
        {
            "id": "team",
            "question": "Qui sont les fondateurs de ce projet ?",
            "category": "Équipe fondatrice"
        },
        {
            "id": "missing_test",
            "question": "Quelles informations manquent dans le dossier ?",
            "category": "Dossier"
        }
    ]
