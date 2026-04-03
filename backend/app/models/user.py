from datetime import datetime, timezone
from enum import Enum as PythonEnum

from app.models.base import Base
from sqlalchemy import JSON, Boolean, Column, ForeignKey, Integer, String
from sqlalchemy import DateTime as SQLDateTime
from sqlalchemy import Enum as SQLEnum

# ============================================
# DATABASE ENUMS (SQLAlchemy)
# ============================================
# These are regular Python Enums used with SQLAlchemy's Enum type
# They will be stored in the database as strings

class UserRole(PythonEnum):
    CHILD = "child"
    ADULT = "adult"

class UserPermission(PythonEnum):
    ADMIN = "admin"
    VIEWER = "viewer"

class UserStatus(str, PythonEnum):
    ACTIVE = "active"
    PENDING = "pending"
    REMOVED = "removed"

class PlatformRole(str, PythonEnum):
    CLIENT = "client"
    LAWYER = "lawyer"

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

class User(Base):
    """User is the login account — it's about authentication. It's how someone gets into the app.
    """
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True, index=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=True, unique=True)      # Unique ensures 1:1
    firebase_uid = Column(String, unique=True, nullable=False, index=True)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=True)
    email = Column(String, unique=True, nullable=False)
    full_name = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    onboarding_metadata = Column(JSON, nullable=True)
    onboarding_complete = Column(Boolean, default=False, nullable=False)
    created_at = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_logged_in = Column(SQLDateTime(timezone=True), nullable=True)    # None = never logged in = trigger wizard
    platform_role = Column(SQLEnum(PlatformRole, native_enum=False), default=PlatformRole.CLIENT)
    def to_dict(self):
        """Convert SQLAlchemy model to dictionary for API responses"""
        return {
            "id": self.id,
            "member_id": self.member_id,
            "firebase_uid": self.firebase_uid,
            "household_id": self.household_id,
            "email": self.email,
            "full_name": self.full_name,
            "is_active": self.is_active,
            "onboarding_metadata": self.onboarding_metadata,
            "onboarding_complete": self.onboarding_complete,
            "created_at": self.created_at,
            "last_logged_in": self.last_logged_in,
            "platform_role": self.platform_role,
        }