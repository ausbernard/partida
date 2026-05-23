from datetime import datetime, timezone
from enum import Enum as PythonEnum

from app.models.base import Base
from sqlalchemy import JSON, Boolean, Column, ForeignKey, Integer, String
from sqlalchemy import DateTime as SQLDateTime
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import ARRAY

# ============================================
# DATABASE ENUMS (SQLAlchemy)
# ============================================
# These are regular Python Enums used with SQLAlchemy's Enum type
# They will be stored in the database as strings

class DocumentStatus(PythonEnum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    FINISHED = "finished"

class DocumentType(PythonEnum):
    BINARY = "BINARY"
    DATE_SENSITIVE = "DATE_SENSITIVE"
    FIXED_VALIDITY = "FIXED_VALIDITY"
    PROCESS = "PROCESS"
    SHARED = "SHARED"

class RequiredFor(PythonEnum):
    ALL       = "ALL"
    ADULTS    = "ADULTS"
    SPOUSE    = "SPOUSE"
    CHILDREN  = "CHILDREN"
    HOUSEHOLD = "HOUSEHOLD"


# ============================================
# SQLAlchemy MODELS
# ============================================
class PersonalDocument(Base):
    __tablename__ = 'personal_documents'
    
    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False)
    status = Column(SQLEnum(DocumentStatus), default=DocumentStatus.NOT_STARTED)
    created_at = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_updated = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))
    depends_on_ids = Column(ARRAY(Integer), default=list) # Store dependency IDs
    metadata_json = Column(JSON, default=dict, nullable=True)
    doc_key       = Column(String, nullable=True, index=True)
    document_type = Column(SQLEnum(DocumentType), nullable=True)
    required_for  = Column(SQLEnum(RequiredFor), nullable=True)
    is_custom           = Column(Boolean, default=False, server_default="false", nullable=False)
    notes               = Column(String, nullable=True)
    link_url            = Column(String, nullable=True)
    needs_notarization  = Column(Boolean, default=False, server_default="false", nullable=False)
    needs_apostille     = Column(Boolean, default=False, server_default="false", nullable=False)

    def to_dict(self):
        """Convert SQLAlchemy model to dictionary for API responses"""
        return {
            "id": self.id,
            "title": self.title,
            "family_member_id": self.member_id,
            "status": self.status.value,
            "depends_on": self.depends_on_ids or [],
            "created_at": self.created_at if self.created_at else None,
            "last_updated": self.last_updated if self.last_updated else None,
            "metadata_json": self.metadata_json,
            "doc_key": self.doc_key,
            "document_type": self.document_type.value if self.document_type else None,
            "required_for": self.required_for.value if self.required_for else None,
            "is_custom": self.is_custom or False,
            "notes": self.notes,
            "link_url": self.link_url,
            "needs_notarization": self.needs_notarization or False,
            "needs_apostille": self.needs_apostille or False,
        }

class FamilyDocument(Base):
    __tablename__ = 'family_documents'
    
    id = Column(Integer, primary_key=True)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=False)
    title = Column(String, nullable=False)
    status = Column(SQLEnum(DocumentStatus), default=DocumentStatus.NOT_STARTED)
    created_at = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_updated = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))
    member_ids = Column(ARRAY(Integer), nullable=False)    # Store family members as array of enums
    depends_on_ids = Column(ARRAY(Integer), default=list)                 # Store dependency IDs
    metadata_json = Column(JSON, default=dict)
    doc_key       = Column(String, nullable=True, index=True)
    document_type = Column(SQLEnum(DocumentType), nullable=True)
    required_for  = Column(SQLEnum(RequiredFor), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "household_id": self.household_id,
            "title": self.title,
            "status": self.status.value,
            "created_at": self.created_at if self.created_at else None,
            "last_updated": self.last_updated if self.last_updated else None,
            "member_ids": [m for m in self.member_ids],
            "depends_on": self.depends_on_ids or [],
            "metadata_json": self.metadata_json,
            "doc_key": self.doc_key,
            "document_type": self.document_type.value if self.document_type else None,
            "required_for": self.required_for.value if self.required_for else None,
        }