from datetime import datetime, timezone

from app.models.base import Base
from sqlalchemy import Column, Date, ForeignKey, Integer, String
from sqlalchemy import DateTime as SQLDateTime
from sqlalchemy import Enum as SQLEnum
from enum import Enum as PythonEnum

# ============================================
# DATABASE ENUMS (SQLAlchemy)
# ============================================
# These are regular Python Enums used with SQLAlchemy's Enum type
# They will be stored in the database as strings

class HouseholdStatus(PythonEnum):
    NOT_STARTED = "not_started"
    ACTIVE = "active"
    PENDING = "pending"
    CLOSED = "closed"

# ============================================
# PYDANTIC ENUMS (Validation)
# ============================================
# These inherit from str to work seamlessly with Pydantic validation
# They're used for API request/response validation

# None

# ============================================
# PYDANTIC MODELS (Request/Response Validation)
# ============================================

# None

# ============================================
# SQLAlchemy MODELS
# ============================================

class Household(Base):
    __tablename__ = 'households'
    
    id = Column(Integer, primary_key=True)
    visa_type = Column(String, nullable=False, default="D7")
    moving_situation = Column(String, nullable=False)
    target_move_date = Column(Date, nullable=True)
    created_at = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_updated = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))
    consulate_appointment_date = Column(Date, nullable=True)
    consulate_location = Column(String, nullable=True)
    lawyer_id = Column(ForeignKey("users.id"), nullable=True)
    case_status = Column(SQLEnum(HouseholdStatus, native_enum=False), default=HouseholdStatus.NOT_STARTED, nullable=True)
    lawyer_deadline = Column(SQLDateTime(timezone=True), nullable=True)
    
    def to_dict(self):
        """Convert SQLAlchemy model to dictionary for API responses"""
        return {
            "id": self.id,
            "moving_situation": self.moving_situation,
            "target_move_date": self.target_move_date,
            "visa_type": self.visa_type,
            "created_at": self.created_at,
            "last_updated": self.last_updated,
            "consulate_appointment_date": self.consulate_appointment_date,
            "consulate_location": self.consulate_location,
            "lawyer_id": self.lawyer_id,
            "case_status": self.case_status.value if self.case_status else None,
            "lawyer_deadline": self.lawyer_deadline,
        }