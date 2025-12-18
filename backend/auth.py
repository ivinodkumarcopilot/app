from fastapi import HTTPException, Header, Cookie
from typing import Optional, Annotated
import httpx
from datetime import datetime, timezone, timedelta
import uuid
from motor.motor_asyncio import AsyncIOMotorDatabase
from models import User, SessionData, UserSession


EMERGENT_AUTH_API = "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data"


async def exchange_session_id_for_data(session_id: str) -> Optional[dict]:
    """Exchange session_id for user data from Emergent Auth"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                EMERGENT_AUTH_API,
                headers={"X-Session-ID": session_id},
                timeout=10.0
            )
            if response.status_code == 200:
                return response.json()
            return None
    except Exception as e:
        print(f"Error exchanging session_id: {e}")
        return None


async def create_user_session(
    db: AsyncIOMotorDatabase,
    user_id: str,
    session_token: str
) -> UserSession:
    """Create a new user session"""
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    session = UserSession(
        user_id=user_id,
        session_token=session_token,
        expires_at=expires_at,
        created_at=datetime.now(timezone.utc)
    )
    
    await db.user_sessions.insert_one(session.model_dump())
    return session


async def get_user_by_session_token(
    db: AsyncIOMotorDatabase,
    session_token: str
) -> Optional[User]:
    """Get user by session token"""
    session = await db.user_sessions.find_one(
        {"session_token": session_token},
        {"_id": 0}
    )
    
    if not session:
        return None
    
    # Check if session expired
    expires_at = session["expires_at"]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    
    if expires_at < datetime.now(timezone.utc):
        # Delete expired session
        await db.user_sessions.delete_one({"session_token": session_token})
        return None
    
    # Get user
    user_doc = await db.users.find_one(
        {"user_id": session["user_id"]},
        {"_id": 0}
    )
    
    if user_doc:
        return User(**user_doc)
    return None


async def get_current_user(
    db: AsyncIOMotorDatabase,
    authorization: Annotated[Optional[str], Header()] = None,
    session_token: Annotated[Optional[str], Cookie()] = None
) -> User:
    """Get current authenticated user"""
    # Try session_token from cookie first
    token = session_token
    
    # Fallback to Authorization header
    if not token and authorization:
        if authorization.startswith("Bearer "):
            token = authorization.replace("Bearer ", "")
    
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    user = await get_user_by_session_token(db, token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    
    return user


async def get_current_approved_user(
    db: AsyncIOMotorDatabase,
    authorization: Annotated[Optional[str], Header()] = None,
    session_token: Annotated[Optional[str], Cookie()] = None
) -> User:
    """Get current authenticated and approved user"""
    user = await get_current_user(db, authorization, session_token)
    
    if user.approval_status != "approved":
        raise HTTPException(
            status_code=403,
            detail="User not approved yet"
        )
    
    return user


async def get_current_admin_user(
    db: AsyncIOMotorDatabase,
    authorization: Annotated[Optional[str], Header()] = None,
    session_token: Annotated[Optional[str], Cookie()] = None
) -> User:
    """Get current authenticated admin user"""
    user = await get_current_approved_user(db, authorization, session_token)
    
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )
    
    return user
