from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, String

from app.database import Base


class Selection(Base):
    __tablename__ = "selections"

    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    kind = Column(String, primary_key=True)
    project_id = Column(String, ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
