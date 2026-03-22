from enum import Enum as PythonEnum
from sqlalchemy import Column, Integer, String, Enum as SQLEnum, DateTime as SQLDateTime, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import ARRAY
from datetime import datetime, timezone
from pydantic import BaseModel, field_validator, ConfigDict
from typing import Literal
from app.models.base import Base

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

# ============================================
# PYDANTIC ENUMS (Validation)
# ============================================
# These inherit from str to work seamlessly with Pydantic validation
# They're used for API request/response validation

# None

# ============================================
# PYDANTIC MODELS (Request/Response Validation)
# ============================================
class DocumentModel(BaseModel):
    # tells Pydantic to allow the enum type
    model_config = ConfigDict(arbitrary_types_allowed=True)
    
    id: int
    member_id: int
    status: Literal["not_started", "in_progress", "finished", "blocked"]
    
    @field_validator('status')
    @classmethod
    def validate_status(cls, v) -> str:
        valid_statuses = ["not_started", "in_progress", "finished", "blocked"]
        
        if v.lower() not in valid_statuses:
            raise ValueError(f"Statuses must be one of: {valid_statuses}")
        
        return v.lower()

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
    metadata_json = Column(JSON, default=dict)
    
    def to_dict(self):
        """Convert SQLAlchemy model to dictionary for API responses"""
        return {
            "id": self.id,
            "title": self.title,
            "family_member_id": self.member_id,
            "status": self.status.value,
            "depends_on": self.depends_on_ids or [],
            "created_at": self.created_at if self.created_at else None,
            "last_updated": self.last_updated if self.last_updated else None
        }

class FamilyDocument(Base):
    __tablename__ = 'family_documents'
    
    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    status = Column(SQLEnum(DocumentStatus), default=DocumentStatus.NOT_STARTED)
    created_at = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_updated = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))
    member_ids = Column(ARRAY(Integer), nullable=False)    # Store family members as array of enums
    depends_on_ids = Column(ARRAY(Integer), default=list)                 # Store dependency IDs
    metadata_json = Column(JSON, default=dict)
    
    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "status": self.status.value,
            "created_at": self.created_at if self.created_at else None,
            "last_updated": self.last_updated if self.last_updated else None,
            "member_ids": [m for m in self.member_ids],
            "depends_on": self.depends_on_ids or [],
            "metadata_json": self.metadata_json

    }