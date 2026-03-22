from enum import Enum
from sqlalchemy import Column, Integer, String, Boolean, DateTime as SQLDateTime
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.dialects.postgresql import ARRAY
from datetime import datetime, timezone
from pydantic import BaseModel
from typing import List
from app.models.base import Base

# ============================================
# PYDANTIC ENUMS (Validation)
# ============================================
# These inherit from str to work seamlessly with Pydantic validation
# They're used for API request/response validation

class LearningVerbSchema(BaseModel):
    rank: int  # You don't have rank in your model though?
    verb: str
    translation: str
    category: str
    irregular: bool  # Note: your model has String, should probably be Boolean?
    examples: List[str]
    status: str
    
    
    class Config:
        from_attributes = True

# ============================================
# SQLAlchemy MODELS
# ============================================
class LearningVerbs(Base):
    """Database of portuguese verbs
    {
        "rank": 1,
        "verb": "ser",
        "translation": "to be (permanent)",
        "category": "er",
        "irregular": true,
        "examples": [
        "Eu quero ser agora. – I want to be (permanent) now.",
        "Costumas ser? – Do you usually be (permanent)?",
        "Vamos ser mais tarde. – We will be (permanent) later.",
        "Eles gostam de ser. – They like to be (permanent).",
        "Preciso de ser hoje. – I need to be (permanent) today."
        ]
    }...
    """
    __tablename__ = 'learning_verbs'
    
    rank = Column(Integer, primary_key=True)          
    verb = Column(String, nullable=False)
    translation = Column(String, nullable=False)
    category = Column(String, nullable=False)
    irregular = Column(Boolean, nullable=False)
    examples = Column(ARRAY(String), default=list)
    status = Column(String, nullable=False)
    last_updated = Column(SQLDateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))
    
    def to_dict(self):
        """Convert SQLAlchemy model to dictionary for API responses"""
        return {
            "rank": self.rank,
            "verb": self.verb,
            "translation": self.translation,
            "category": self.category,
            "irregular": self.irregular,
            "examples": self.examples,
            "status": self.status,
            "last_updated": self.last_updated
        }