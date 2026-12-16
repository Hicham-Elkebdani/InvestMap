import uuid
from datetime import datetime, timezone
from sqlalchemy import Integer, Column, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base
from app.models.funding import Funding

class Project(Funding, Base):
    __tablename__ = "projects"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String, nullable=False, index=True)
    slug = Column(String, unique=True, index=True)
    sector = Column(String, nullable=False, index=True)
    region = Column(String, nullable=False, index=True)
    city = Column(String, nullable=True)
    stage = Column(String, nullable=False, default="Prototype / MVP")
    image_url = Column(String, nullable=True)
    reliability_score = Column(String, default="98/100")
    cri_label = Column(String, default="Validé CRI")
    status = Column(String, nullable=False, default="draft")  # draft, submitted, changes_requested, published, withdrawn
    public_views = Column(Integer, nullable=False, default=0)
    current_version_id = Column(String, nullable=True)
    owner_id = Column(String, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    owner = relationship("User", back_populates="projects")
    versions = relationship("ProjectVersion", back_populates="project", cascade="all, delete-orphan", order_by="desc(ProjectVersion.version_number)")
    documents = relationship("Document", back_populates="project", cascade="all, delete-orphan")
    reels = relationship("Reel", back_populates="project", cascade="all, delete-orphan")
    authorizations = relationship("InvestorAuthorization", back_populates="project", cascade="all, delete-orphan")
    contact_requests = relationship("ContactRequest", back_populates="project", cascade="all, delete-orphan")
