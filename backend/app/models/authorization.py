import uuid
from datetime import datetime, timezone
from sqlalchemy import UniqueConstraint, Column, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.database import Base

class InvestorAuthorization(Base):
    __tablename__ = "investor_authorizations"
    __table_args__ = (UniqueConstraint("investor_id", "project_id", name="investor_project_access"),)

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    investor_id = Column(String, ForeignKey("users.id"), nullable=False)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    status = Column(String, default="pending")  # pending, granted, revoked
    granted_by = Column(String, ForeignKey("users.id"), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    investor = relationship("User", foreign_keys=[investor_id], back_populates="authorizations")
    project = relationship("Project", back_populates="authorizations")
