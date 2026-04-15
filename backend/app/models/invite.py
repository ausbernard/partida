from datetime import datetime, timezone

from app.models.base import Base
from sqlalchemy import Boolean, Column, ForeignKey, Integer, String
from sqlalchemy import DateTime as SQLDateTime

# ============================================
# DATABASE ENUMS (SQLAlchemy)
# ============================================
# These are regular Python Enums used with SQLAlchemy's Enum type
# They will be stored in the database as strings

# None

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

class Invite(Base):
    __tablename__ = 'invites'
    
    id = Column(Integer, primary_key=True)
    invited_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=False)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=True)
    email = Column(String, nullable=True)
    # store only a hash of the token so plaintext tokens are not recoverable from DB
    token_hash = Column(String, unique=True, nullable=False)
    accepted = Column(Boolean, default=False)
    expires_at = Column(SQLDateTime(timezone=True), nullable=False)
    created_at = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    def to_dict(self):
        return {
            "id": self.id,
            "household_id": self.household_id,
            "member_id": self.member_id,
            "email": self.email,
            "accepted": self.accepted,
            "expires_at": self.expires_at,
            "created_at": self.created_at,
        }