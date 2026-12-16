import uuid
from datetime import datetime, timezone
from sqlalchemy import ForeignKey, LargeBinary, Column, String, Boolean, DateTime
from sqlalchemy.orm import relationship
from app.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(String, nullable=False, default="investisseur")  # porteur, investisseur, admin
    investor_status = Column(String, default="none")  # none, pending, validated, rejected
    organization = Column(String, nullable=True)
    bio = Column(String, nullable=True)
    is_mre = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    verification = relationship("Verification", uselist=False, cascade="all, delete-orphan")
    preferences = relationship("Preferences", uselist=False, cascade="all, delete-orphan")
    projects = relationship("Project", back_populates="owner", cascade="all, delete-orphan")
    authorizations = relationship("InvestorAuthorization", foreign_keys="InvestorAuthorization.investor_id", back_populates="investor")
    contact_requests = relationship("ContactRequest", back_populates="investor")


class Preferences(Base):
    __tablename__ = "preferences"

    id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    phone = Column(String)
    contact_email = Column(String)
    landing = Column(String)
    investment_filters = Column(String)
    avatar = Column(LargeBinary)


class Verification(Base):
    __tablename__ = "verifications"

    id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    revision = Column(String, nullable=False)
    submitted_at = Column(DateTime, nullable=False)
    reason = Column(String)
    proof = Column(LargeBinary, nullable=False)
