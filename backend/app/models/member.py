from datetime import datetime, timezone
from enum import Enum as PythonEnum

from app.models.base import Base
from sqlalchemy import Column, ForeignKey, Integer, String
from sqlalchemy import DateTime as SQLDateTime
from sqlalchemy import Enum as SQLEnum

# ============================================
# DATABASE ENUMS (SQLAlchemy)
# ============================================
# These are regular Python Enums used with SQLAlchemy's Enum type
# They will be stored in the database as strings

class MemberRole(PythonEnum):
    ADULT = "adult"
    CHILD = "child"

class MemberPermission(PythonEnum):
    ADMIN = "admin"
    VIEWER = "viewer"

class MemberStatus(PythonEnum):
    ACTIVE = "active"
    PENDING = "pending"
    REMOVED = "removed"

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
class Member(Base):
    """Member is the person in the household. It has documents attached to it, a role in the family, and exists whether or not that person can log in.
    """
    __tablename__ = 'members'
    
    id = Column(Integer, primary_key=True)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=False)
    name = Column(String, nullable=False)
    role = Column(SQLEnum(MemberRole, native_enum=False), nullable=False)   # "adult", "child"
    permission = Column(SQLEnum(MemberPermission, native_enum=False), nullable=False, default=MemberPermission.ADMIN)   # "admin", "viewer"
    status = Column(SQLEnum(MemberStatus, native_enum=False), nullable=False,  default=MemberStatus.ACTIVE)   # "active", "pending", "removed"
    created_at = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_updated = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))
    
    def to_dict(self):
        """Convert SQLAlchemy model to dictionary for API responses"""
        return {
            "id": self.id,
            "household_id": self.household_id,
            "name": self.name,
            "role": self.role.value,
            "permission": self.permission.value,
            "status": self.status.value,
            "created_at": self.created_at,
            "last_updated": self.last_updated
        }
    
    @property
    def effective_permission(self) -> str:
        if self.role == MemberRole.CHILD:
            return MemberPermission.VIEWER.value
        return self.permission.value
    
    @property
    def display_name(self) -> str:
        return self.name