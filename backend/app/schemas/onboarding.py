# app/schemas/onboarding.py
from datetime import date
from enum import Enum as PythonEnum
from typing import Optional

from pydantic import BaseModel, EmailStr


# ============================================
# ENUMS
# ============================================
class VisaType(str, PythonEnum):
    D7 = 'd7'
    # D8 = 'd8'
    # GOLDEN = 'golden'
    
class MovingSituation(str, PythonEnum):
    JUST_ME = "just_me"
    ME_AND_PARTNER = "me_and_partner"
    FAMILY = "family"
    
# ============================================
# SUB SCHEMAS
# ============================================
class PartnerSchema(BaseModel):
    full_name: str
    email: EmailStr                         #  Pydantic validates it's a real email format before it ever reaches service layer
class ChildSchema(BaseModel):
    full_name: str

# ============================================
# REQUEST SCHEMA
# ============================================
class OnboardingStepRequest(BaseModel):
    step: int
    
    # step 1
    visa_type: Optional[VisaType] = None
    moving_situation: Optional[MovingSituation] = None
    # step 2
    full_name: Optional[str] = None
    partner: Optional[PartnerSchema] = None
    children: Optional[list[ChildSchema]] = []
    # step 3
    target_move_date: Optional[date] = None
    urgency: Optional[str] = None

class OnboardingRequest(BaseModel):
    full_name: str
    visa_type: VisaType
    target_move_date: Optional[date] = None
    moving_situation: MovingSituation
    partner: Optional[PartnerSchema] = None
    children: Optional[list[ChildSchema]] = []
    
# ============================================
# RESPONSE SCHEMA
# ============================================
class OnboardingResponse(BaseModel):
    current_step: int
    onboarding_metadata: dict
    
    # household_id: int
    # member_id: int
    # invite_sent: bool
    # children_added: int
