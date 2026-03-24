from app.models.member import MemberPermission
from pydantic import BaseModel


class UpdateMemberPermission(BaseModel):
    permission: MemberPermission