from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Column, DateTime, ForeignKey, Index, String, Text

from app.database import Base


class AssistantTurn(Base):
    __tablename__ = "assistant_turns"
    __table_args__ = (Index("assistant_history", "user_id", "project_id", "version_id",
                            "fingerprint", "conversation_id", "created_at"),)

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    conversation_id = Column(String, nullable=False)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    project_id = Column(String, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    version_id = Column(String, ForeignKey("project_versions.id", ondelete="CASCADE"), nullable=False)
    fingerprint = Column(String, nullable=False)
    question = Column(Text, nullable=False)
    resolved_question = Column(Text, nullable=False)
    response_json = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
