import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, Integer, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.database import Base

class ProjectVersion(Base):
    __tablename__ = "project_versions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    version_number = Column(Integer, nullable=False, default=1)
    title = Column(String)
    city = Column(String)
    sector = Column(String)
    region = Column(String)
    image_url = Column(String)
    summary = Column(Text, nullable=True)
    detailed_description = Column(Text, nullable=True)
    team_description = Column(Text, nullable=True)
    target_amount_dh = Column(Float, nullable=False, default=0.0)
    stage = Column(String, nullable=True)
    currency = Column(String, default="DH")
    
    # JSON-encoded structures
    manual_fields = Column(Text)
    extracted_facts = Column(Text, default="{}")
    missing_fields = Column(Text, default="[]")
    clarification_questions = Column(Text, default="[]")
    
    status = Column(String, nullable=False, default="draft")  # draft, submitted, changes_requested, published
    admin_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    validated_at = Column(DateTime, nullable=True)

    project = relationship("Project", back_populates="versions")
    passages = relationship("Passage", back_populates="version", cascade="all, delete-orphan")
