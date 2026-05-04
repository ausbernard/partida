import logging
from datetime import datetime, timezone

from app.core.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models.invite import HouseholdInvite
from app.models.member import Member, MemberPermission
from app.models.user import User
from app.services.household_service import anonymize_household
from app.services.user_service import upsert_user_from_token
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse, RedirectResponse
from firebase_admin import auth as firebase_auth
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", redirect_slashes=False)

# ============================================
# REQUEST SCHEMA
# ============================================
class SessionRequest(BaseModel):
    """The raw Firebase ID token sent from the frontend once at login."""
    id_token: str

# ============================================
# POST /auth/session
# ============================================
@router.post("/session", response_model=None)
async def create_session(
    payload: SessionRequest,
    response: Response,
    db: AsyncSession = Depends(get_db)
):
    """
    ### Create an authenticated session

    Accepts a short-lived Firebase ID token from the frontend,
    verifies it, and exchanges it for a long-lived **HttpOnly session cookie**.

    **Flow:**
    1. Verify the Firebase ID token *(1 hour lifetime)*
    2. Check if user exists in our database
    3. Exchange ID token for session cookie *(2 week lifetime)*
    4. Set `HttpOnly` + `Secure` + `SameSite=Lax` cookie on response
    5. 

    **Returns:** `new_user: true` if first login — frontend redirects to onboarding.

    **Raises:**
    - `401` — Firebase ID token is invalid or expired
    - `500` — Session cookie creation failed on our end
    """
    logger.info("Session create | verifying ID token")

    # Step 1: verify the short-lived ID token with retry logic
    decoded = None
    verification_errors = []

    # Try different clock skew values in development
    clock_skew_values = [10, 30, 60] if settings.environment == "development" else [5]
    
    for clock_skew in clock_skew_values:
        try:
            decoded = firebase_auth.verify_id_token(
                payload.id_token,
                clock_skew_seconds=clock_skew
            )
            logger.debug(f"ID token verified for uid={decoded['uid']} with clock_skew={clock_skew}")
            break
        except Exception as e:
            error_msg = f"{type(e).__name__}: {str(e)}"
            verification_errors.append(f"clock_skew={clock_skew}: {error_msg}")
            logger.debug(f"Verification failed with {error_msg}")
            continue
    
    if not decoded:
        logger.warning(f"ID token verification failed after {len(clock_skew_values)} attempts: {', '.join(verification_errors)}")
        raise HTTPException(status_code=401, detail="Invalid ID token")

    firebase_uid = decoded["uid"]
    email = decoded.get("email", "")

    # Step 2: check if user exists in our DB
    user, is_new_user = await upsert_user_from_token(db, firebase_uid, email)

    # Check for a pending invite for this email
    pending_invite_token = None
    if email:
        now = datetime.now(timezone.utc)
        result = await db.execute(
            select(HouseholdInvite).where(
                HouseholdInvite.email == email,
                HouseholdInvite.accepted == False,
                HouseholdInvite.expires_at > now,
            )
        )
        pending_invite = result.scalar_one_or_none()
        if pending_invite:
            pending_invite_token = pending_invite.token

    # Step 3: exchange ID token for long-lived session cookie
    try:
        expires_in = 60 * 60 * 24 * 14  # 2 weeks in seconds
        session_cookie = firebase_auth.create_session_cookie(
            payload.id_token,
            expires_in=expires_in
        )
        logger.debug(f"Session cookie created | firebase_uid={firebase_uid} expires_in={expires_in}s")
    except Exception as e:
        logger.error(f"Session cookie creation failed | firebase_uid={firebase_uid} error={type(e).__name__}: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to create session")

    # Step 4: set the cookie on the response
    json_response = JSONResponse(content={
        "status": "ok",
        "new_user": is_new_user,
        "email": email,
        "onboarding_complete": user.onboarding_complete,
        "terms_accepted": user.terms_accepted,
        "pending_invite_token": pending_invite_token,
    })
    
    json_response.set_cookie(
        key="session",
        value=session_cookie,
        max_age=expires_in,
        httponly=True,
        secure=settings.environment == "production",
        samesite="lax"
    )

    logger.info(f"Session established | firebase_uid={firebase_uid} email={email} new_user={is_new_user}")

    return json_response

# ============================================
# POST /auth/terms/accept
# ============================================
@router.post("/terms/accept")
async def accept_terms(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Re-fetch the user inside this session to avoid stale-state issues
    # from update_last_logged_in's intermediate commit in get_current_user.
    result = await db.execute(select(User).where(User.id == current_user.id))
    user = result.scalar_one()
    user.terms_accepted = True
    user.terms_accepted_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(user)
    logger.info(f"Terms accepted | user_id={user.id} terms_accepted={user.terms_accepted}")
    return RedirectResponse(url="/dashboard", status_code=302)


# ============================================
# POST /auth/terms/decline
# ============================================
@router.post("/terms/decline")
async def decline_terms(response: Response):
    logger.info("Terms declined — signing out")
    redirect = RedirectResponse(url="/?terms=declined", status_code=302)
    redirect.delete_cookie(key="session", httponly=True, samesite="lax")
    return redirect


# ============================================
# DELETE /auth/account
# ============================================
@router.delete("/account")
async def delete_account(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """GDPR-compliant account deletion (admin only).

    Anonymizes all PII for every user in the household, hard-deletes invites,
    revokes Firebase auth for all members, then clears the session cookie.
    Household and document records are retained as anonymized system data.
    """
    member_result = await db.execute(select(Member).where(Member.id == current_user.member_id))
    member = member_result.scalar_one_or_none()
    if not member or member.effective_permission != MemberPermission.ADMIN.value:
        raise HTTPException(status_code=403, detail="Only admins can delete the household")

    firebase_uids = await anonymize_household(db, current_user.household_id)

    for uid in firebase_uids:
        try:
            firebase_auth.delete_user(uid)
            logger.info(f"Firebase user revoked | uid={uid}")
        except Exception as e:
            logger.warning(f"Firebase revocation failed | uid={uid} error={e}")

    logger.info(f"Account deletion complete | household_id={current_user.household_id}")

    redirect = RedirectResponse(url="/?deleted=true", status_code=303)
    redirect.delete_cookie(key="session", httponly=True, samesite="lax")
    return redirect


# ============================================
# POST /auth/logout
# ============================================
@router.post("/logout", response_model=None)
async def logout(response: Response):
    """
    ### Terminate the current session

    Clears the **HttpOnly session cookie** from the browser.
    The user will need to log in again to access protected routes.

    > **Note:** Does not revoke the Firebase session server-side.
    > For high-security revocation, add `firebase_auth.revoke_refresh_tokens(uid)`.
    """
    json_response = JSONResponse(content={"status": "ok"})
    json_response.delete_cookie(key="session", httponly=True, samesite="lax")
    logger.info("Session terminated | cookie cleared")
    return json_response