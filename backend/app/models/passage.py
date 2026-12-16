import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.database import Base

class Passage(Base):
    __tablename__ = "passages"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    version_id = Column(String, ForeignKey("project_versions.id"), nullable=False)
    document_id = Column(String, ForeignKey("documents.id"), nullable=False)
    page_number = Column(Integer, nullable=False)
    position = Column(Integer)
    header_page = Column(Integer)
    section_title = Column(String, nullable=True)
    content = Column(Text, nullable=False)
    embedding_json = Column(Text, nullable=True)  # JSON serialized vector
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    version = relationship("ProjectVersion", back_populates="passages")
    document = relationship("Document", back_populates="passages")
