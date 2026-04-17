from datetime import datetime, timezone

from app.models.base import Base
from app.models.document import DocumentStatus
from sqlalchemy import Boolean, Column, Date, ForeignKey, Integer, String
from sqlalchemy import DateTime as SQLDateTime
from sqlalchemy import Enum as SQLEnum


class CaseDocument(Base):
    __tablename__ = "case_documents"

    id = Column(Integer, primary_key=True)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=False)
    document_name = Column(String(200), nullable=False)
    status = Column(
        SQLEnum(DocumentStatus, native_enum=False),
        nullable=False,
        default=DocumentStatus.NOT_STARTED,
    )
    due_date = Column(Date, nullable=True)
    expiry_date = Column(Date, nullable=True)
    notes = Column(String(500), nullable=True)
    is_custom = Column(Boolean, default=True, nullable=False)
    is_published = Column(Boolean, default=False, nullable=False)
    order = Column(Integer, nullable=True)
    created_at = Column(
        SQLDateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = Column(
        SQLDateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    finished_at = Column(SQLDateTime(timezone=True), nullable=True)
    deleted_at = Column(SQLDateTime(timezone=True), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "household_id": self.household_id,
            "document_name": self.document_name,
            "status": self.status.value,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "expiry_date": self.expiry_date.isoformat() if self.expiry_date else None,
            "notes": self.notes,
            "is_custom": self.is_custom,
            "is_published": self.is_published,
            "order": self.order,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
