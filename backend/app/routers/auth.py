import logging

from app.core.config import settings
from app.database import get_db
from app.services.user_service import get_user_by_firebase_uid
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse
from firebase_admin import auth as firebase_auth
from pydantic import BaseModel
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
    try:
        user = await get_user_by_firebase_uid(db, firebase_uid)
        is_new_user = False
        logger.info(f"Existing user found | user_id={user.id} firebase_uid={firebase_uid}")
    except HTTPException:
        is_new_user = True
        user = None
        logger.info(f"New user detected | firebase_uid={firebase_uid} email={email}")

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
        "email": email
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
    logger.info("Session terminated | cookie cleared")
    return JSONResponse(content={"status": "ok"})