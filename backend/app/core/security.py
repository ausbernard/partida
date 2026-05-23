# app/core/security.py
"""Infrastructure, not business logic. Like firebase.py, it's a building block the rest of the app depends on.
"""

from fastapi import HTTPException, Request
from firebase_admin import auth as firebase_admin_auth


# ============================================
# STEP 1: EXTRACT TOKEN FROM COOKIE
# ============================================
async def get_session_cookie(request: Request) -> str:
    """Pulls the session cookie off the incoming request. Every protected route will depend on this."""
    # - Get the session cookie from the incoming request
    session_cookie = request.cookies.get("session")
    # - If no cookie → raise 401 (not authenticated)
    if not session_cookie:
        raise HTTPException(
            status_code = 401,
            detail = "Not authorized"
        )
        
    return session_cookie


# ============================================
# STEP 2: VERIFY TOKEN WITH FIREBASE
# ============================================
async def verify_token_with_firebase(session_cookie: str) -> dict:
    """Verify the session cookie with Firebase Admin.
    Firebase checks: valid signature, not expired, issued by our project.
    Returns decoded token with firebase_uid and email.
    
    Returns: Dict [decoded_token]
    {
    "uid": "firebase_uid_here",
    "email": "user@example.com",
    "exp": 1234567890,
    ...
    }
    """
    # - Pass the token to Firebase Admin to verify it's legitimate
    try:
        # - Firebase checks: valid signature, not expired, issued by our project
        decoded_token = firebase_admin_auth.verify_session_cookie(
            session_cookie,
            check_revoked=True
        )
        # - If valid → returns decoded token with firebase_uid, email
        return decoded_token
    
    # - If invalid → raise 401
    except firebase_admin_auth.ExpiredSessionCookieError:
        raise HTTPException(
            status_code = 401,
            detail = "Session expired"
        )
    except firebase_admin_auth.RevokedSessionCookieError:
        raise HTTPException(
            status_code = 401, 
            detail = "Session revoked"
        )
    except firebase_admin_auth.InvalidSessionCookieError:
        raise HTTPException(
            status_code = 401,
            detail = "Invalid session"
        )
    except Exception:
        # Revocation network check failed — fall back to local JWT validation
        try:
            decoded_token = firebase_admin_auth.verify_session_cookie(
                session_cookie,
                check_revoked=False,
            )
            return decoded_token
        except Exception:
            raise HTTPException(status_code=503, detail="Authentication service unavailable")
