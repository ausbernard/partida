from pydantic import BaseModel, field_validator, ConfigDict
from typing import Literal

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