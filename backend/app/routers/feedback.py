import logging

from app.dependencies import get_current_user
from app.models.user import User
from app.services.email_service import send_feedback_email
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/feedback", redirect_slashes=False)
logger = logging.getLogger(__name__)


class FeedbackRequest(BaseModel):
    type: str   # "question" | "bug"
    message: str


@router.post("")
async def submit_feedback(
    payload: FeedbackRequest,
    current_user: User = Depends(get_current_user),
):
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Message is required")
    if payload.type not in ("question", "bug"):
        raise HTTPException(status_code=400, detail="Invalid feedback type")

    sent = await send_feedback_email(
        from_user_email=current_user.email,
        feedback_type=payload.type,
        message=payload.message.strip(),
    )

    if not sent:
        logger.error(f"Feedback email failed | user_id={current_user.id}")

    logger.info(f"Feedback received | user_id={current_user.id} type={payload.type}")
    return {"status": "ok"}
