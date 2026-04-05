from datetime import datetime, timezone

from app.models.base import Base
from sqlalchemy import Boolean, Column, ForeignKey, Integer, String
from sqlalchemy import DateTime as SQLDateTime
from sqlalchemy import Enum as SQLEnum
from enum import Enum as PythonEnum


class CaseVisibility(PythonEnum):
    CLIENT_AND_LAWYER = "client_and_lawyer"
    LAWYER_ONLY = "lawyer_only"
    CLIENT_ONLY = "client_only"

class CaseType(PythonEnum):
    CLIENT_ACTION = "client_action"
    LAWYER_ACTION = "lawyer_action"
    MILESTONE = "milestone"

class CaseStep(Base):
    __tablename__ = "case_steps"

    id = Column(Integer, primary_key=True)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=False)
    title = Column(String(100), nullable=False)
    description = Column(String(255), nullable=True)
    step_date = Column(SQLDateTime(timezone=True), nullable=True)
    is_complete = Column(Boolean, default=False, nullable=False)
    order = Column(Integer, nullable=False)
    created_at = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    completed_at = Column(SQLDateTime(timezone=True), nullable=True)
    visibility = Column(SQLEnum(CaseVisibility, native_enum=False), nullable=False, default=CaseVisibility.CLIENT_AND_LAWYER)
    type = Column(SQLEnum(CaseType, native_enum=False), nullable=False, default=CaseType.MILESTONE)

    def to_dict(self):
        return {
            "id": self.id,
            "household_id": self.household_id,
            "description": self.description,
            "step_date": self.step_date,
            "is_complete": self.is_complete,
            "order": self.order,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "visibility": self.visibility.value,
            "type": self.type.value
        }