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

class Message(Base):
    __tablename__ = 'messages'

    id = Column(Integer, primary_key=True)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=False)
    sender_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    body = Column(String, nullable=False)
    is_read = Column(Boolean, nullable=False)
    created_at = Column(SQLDateTime(timezone=True), nullable=False)

    def to_dict(self):
        return {
            "household_id": self.household_id,
            "sender_id": self.sender_id,
            "body": self.body,
            "is_read": self.is_read,
            "created_at": self.created_at,
        }
