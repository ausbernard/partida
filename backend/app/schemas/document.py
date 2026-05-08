from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator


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
# PYDANTIC MODELS (Timing.py)
# ============================================
class CustomMetadata(BaseModel):
    notes: str | None = None
    link_url: str | None = None

class BinaryMetadata(BaseModel):
    completed_date: date | None = None
    notes: str | None = None
    link_url: str | None = None

class SharedMetadata(BaseModel):
    completed_date: date | None = None
    notes: str | None = None
    link_url: str | None = None

class DateSensitiveMetadata(BaseModel):
    obtained_date: date | None = None
    institution: str | None = None
    notes: str | None = None
    link_url: str | None = None

class FixedValidityMetadata(BaseModel):
    expiry_date: date | None = None
    doc_number: str | None = None
    notes: str | None = None
    link_url: str | None = None

class ProcessStep(BaseModel):
    """nested Pydantic model for ProcessMetadata"""
    label: str
    completed_date: date | None = None

class ProcessMetadata(BaseModel):
    steps: list[ProcessStep] | None = None
    notes: str | None = None
    link_url: str | None = None