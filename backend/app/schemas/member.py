from pydantic import BaseModel
from app.models.member import MemberPermission

class UpdateMemberPermission(BaseModel):
    permission: MemberPermission