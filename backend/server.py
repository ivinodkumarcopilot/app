from fastapi import FastAPI, APIRouter, HTTPException, Depends, Response
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from typing import List, Optional
import uuid
from datetime import datetime, timezone

from models import (
    User, UserCreate, UserUpdate, SessionData, ApprovalRequest,
    ApprovalResponse, Notification, ApprovalStatus, UserRole
)
from auth import (
    exchange_session_id_for_data, create_user_session, get_current_user,
    get_current_approved_user, get_current_admin_user
)
from approval_logic import (
    select_diverse_approvers, create_approval_requests, process_approval
)


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app
app = FastAPI(title="Community App API")

# Create API router
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ==================== DEPENDENCY FUNCTIONS ====================

async def get_current_user_dep(
    authorization: Optional[str] = Header(None),
    session_token: Optional[str] = Cookie(None)
) -> User:
    """Dependency to get current authenticated user"""
    return await get_current_user(db, authorization, session_token)

async def get_current_approved_user_dep(
    authorization: Optional[str] = Header(None),
    session_token: Optional[str] = Cookie(None)
) -> User:
    """Dependency to get current authenticated and approved user"""
    return await get_current_approved_user(db, authorization, session_token)

async def get_current_admin_user_dep(
    authorization: Optional[str] = Header(None),
    session_token: Optional[str] = Cookie(None)
) -> User:
    """Dependency to get current authenticated admin user"""
    return await get_current_admin_user(db, authorization, session_token)

# ==================== AUTH ENDPOINTS ====================

@api_router.post("/auth/session")
async def create_session(session_id: str, response: Response):
    """Exchange session_id for session_token and user data"""
    # Exchange session_id with Emergent Auth
    user_data = await exchange_session_id_for_data(session_id)
    
    if not user_data:
        raise HTTPException(status_code=401, detail="Invalid session_id")
    
    # Check if user exists
    existing_user = await db.users.find_one(
        {"email": user_data["email"]},
        {"_id": 0}
    )
    
    if existing_user:
        user = User(**existing_user)
    else:
        # New user - create with pending status
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        new_user = User(
            user_id=user_id,
            email=user_data["email"],
            name=user_data["name"],
            profile_picture=user_data.get("picture"),
            role=UserRole.MEMBER,
            approval_status=ApprovalStatus.PENDING,
            approval_count=0,
            approvers=[],
            rejected_by=[],
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        await db.users.insert_one(new_user.model_dump())
        user = new_user
    
    # Create session
    session_token = user_data["session_token"]
    await create_user_session(db, user.user_id, session_token)
    
    # Set cookie
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        max_age=7 * 24 * 60 * 60,  # 7 days
        path="/"
    )
    
    return SessionData(
        user_id=user.user_id,
        session_token=session_token,
        email=user.email,
        name=user.name,
        picture=user.profile_picture
    )


@api_router.get("/auth/me", response_model=User)
async def get_me(user: User = Depends(lambda: get_current_user(db))):
    """Get current user info"""
    return user


@api_router.post("/auth/logout")
async def logout(response: Response, user: User = Depends(lambda: get_current_user(db))):
    """Logout user"""
    # Delete session from database
    await db.user_sessions.delete_many({"user_id": user.user_id})
    
    # Clear cookie
    response.delete_cookie(key="session_token", path="/")
    
    return {"message": "Logged out successfully"}


# ==================== USER REGISTRATION & PROFILE ====================

@api_router.post("/users/complete-registration", response_model=User)
async def complete_registration(
    user_update: UserCreate,
    user: User = Depends(lambda: get_current_user(db))
):
    """Complete user registration with profile details"""
    # Update user with profile information
    update_data = {
        "name": user_update.name,
        "age": user_update.age,
        "gender": user_update.gender.value,
        "phone_number": user_update.phone_number,
        "updated_at": datetime.now(timezone.utc)
    }
    
    if user_update.profile_picture:
        update_data["profile_picture"] = user_update.profile_picture
    
    await db.users.update_one(
        {"user_id": user.user_id},
        {"$set": update_data}
    )
    
    # Get first admin for approval
    admin = await db.users.find_one(
        {"role": "admin", "approval_status": "approved"},
        {"_id": 0}
    )
    
    if not admin:
        # No admin exists, auto-approve first user as admin
        await db.users.update_one(
            {"user_id": user.user_id},
            {
                "$set": {
                    "role": "admin",
                    "approval_status": "approved",
                    "approval_count": 5
                }
            }
        )
        
        updated_user = await db.users.find_one({"user_id": user.user_id}, {"_id": 0})
        return User(**updated_user)
    
    # Select diverse approvers
    diverse_members = await select_diverse_approvers(db, user_update.age, user_update.gender)
    member_ids = [m.user_id for m in diverse_members]
    
    # Create approval requests
    await create_approval_requests(
        db,
        user.user_id,
        user_update.name,
        user.email,
        user_update.age,
        user_update.gender,
        user_update.profile_picture,
        admin["user_id"],
        member_ids
    )
    
    # Create notifications for approvers
    for approver_id in [admin["user_id"]] + member_ids:
        notification = Notification(
            notification_id=f"notif_{uuid.uuid4().hex[:12]}",
            user_id=approver_id,
            type="approval_request",
            title="New Member Approval Request",
            message=f"{user_update.name} wants to join the community",
            data={
                "user_id": user.user_id,
                "user_name": user_update.name,
                "user_email": user.email
            },
            read=False,
            created_at=datetime.now(timezone.utc)
        )
        await db.notifications.insert_one(notification.model_dump())
    
    updated_user = await db.users.find_one({"user_id": user.user_id}, {"_id": 0})
    return User(**updated_user)


@api_router.get("/users/profile/{user_id}", response_model=User)
async def get_user_profile(
    user_id: str,
    current_user: User = Depends(lambda: get_current_approved_user(db))
):
    """Get user profile (only approved users can view)"""
    user = await db.users.find_one(
        {"user_id": user_id, "approval_status": "approved"},
        {"_id": 0}
    )
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return User(**user)


@api_router.put("/users/profile", response_model=User)
async def update_profile(
    user_update: UserUpdate,
    user: User = Depends(lambda: get_current_user(db))
):
    """Update user profile"""
    update_data = {k: v for k, v in user_update.model_dump().items() if v is not None}
    
    if update_data:
        update_data["updated_at"] = datetime.now(timezone.utc)
        await db.users.update_one(
            {"user_id": user.user_id},
            {"$set": update_data}
        )
    
    updated_user = await db.users.find_one({"user_id": user.user_id}, {"_id": 0})
    return User(**updated_user)


# ==================== APPROVAL ENDPOINTS ====================

@api_router.get("/approvals/pending", response_model=List[ApprovalRequest])
async def get_pending_approvals(
    user: User = Depends(lambda: get_current_approved_user(db))
):
    """Get pending approval requests for current user"""
    requests = await db.approval_requests.find(
        {"approver_id": user.user_id, "status": "pending"},
        {"_id": 0}
    ).to_list(100)
    
    return [ApprovalRequest(**req) for req in requests]


@api_router.post("/approvals/{request_id}")
async def process_approval_request(
    request_id: str,
    approval: ApprovalResponse,
    user: User = Depends(lambda: get_current_approved_user(db))
):
    """Approve or reject a user"""
    try:
        result = await process_approval(db, request_id, user.user_id, approval.approved)
        
        # Get the approval request to find the user
        request = await db.approval_requests.find_one({"request_id": request_id}, {"_id": 0})
        
        if request:
            # Create notification for the user being approved/rejected
            action = "approved" if approval.approved else "rejected"
            notification = Notification(
                notification_id=f"notif_{uuid.uuid4().hex[:12]}",
                user_id=request["user_id"],
                type="approval_response",
                title=f"Approval {action.capitalize()}",
                message=f"Your membership request has been {action} by {user.name}",
                data={"status": result["status"]},
                read=False,
                created_at=datetime.now(timezone.utc)
            )
            await db.notifications.insert_one(notification.model_dump())
        
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ==================== ADMIN ENDPOINTS ====================

@api_router.post("/admin/add-member")
async def admin_add_member(
    new_member: UserCreate,
    admin: User = Depends(lambda: get_current_admin_user(db))
):
    """Admin can add members directly without approval"""
    # Check if user already exists
    existing = await db.users.find_one({"email": new_member.email}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="User with this email already exists")
    
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    new_user = User(
        user_id=user_id,
        email=new_member.email,
        name=new_member.name,
        profile_picture=new_member.profile_picture,
        age=new_member.age,
        gender=new_member.gender,
        phone_number=new_member.phone_number,
        role=UserRole.MEMBER,
        approval_status=ApprovalStatus.APPROVED,
        approval_count=5,  # Auto-approved by admin
        approvers=[admin.user_id],
        rejected_by=[],
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    await db.users.insert_one(new_user.model_dump())
    
    return {"message": "Member added successfully", "user": new_user}


@api_router.post("/admin/add-admin")
async def add_admin(
    user_id: str,
    admin: User = Depends(lambda: get_current_admin_user(db))
):
    """Make an existing approved member an admin (max 5 admins)"""
    # Check current admin count
    admin_count = await db.users.count_documents({"role": "admin"})
    
    if admin_count >= 5:
        raise HTTPException(status_code=400, detail="Maximum 5 admins allowed")
    
    # Check if user exists and is approved
    user = await db.users.find_one(
        {"user_id": user_id, "approval_status": "approved"},
        {"_id": 0}
    )
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found or not approved")
    
    if user["role"] == "admin":
        raise HTTPException(status_code=400, detail="User is already an admin")
    
    # Make user admin
    await db.users.update_one(
        {"user_id": user_id},
        {"$set": {"role": "admin", "updated_at": datetime.now(timezone.utc)}}
    )
    
    # Create notification
    notification = Notification(
        notification_id=f"notif_{uuid.uuid4().hex[:12]}",
        user_id=user_id,
        type="role_change",
        title="You are now an Admin!",
        message=f"Congratulations! You have been made an admin by {admin.name}",
        data={"role": "admin"},
        read=False,
        created_at=datetime.now(timezone.utc)
    )
    await db.notifications.insert_one(notification.model_dump())
    
    return {"message": "User promoted to admin successfully"}


@api_router.get("/admin/list", response_model=List[User])
async def list_admins(
    user: User = Depends(lambda: get_current_approved_user(db))
):
    """Get list of all admins"""
    admins = await db.users.find(
        {"role": "admin", "approval_status": "approved"},
        {"_id": 0}
    ).to_list(10)
    
    return [User(**admin) for admin in admins]


@api_router.get("/admin/members", response_model=List[User])
async def list_members(
    status: Optional[str] = None,
    admin: User = Depends(lambda: get_current_admin_user(db))
):
    """Get list of all members (with optional status filter)"""
    query = {"role": "member"}
    if status:
        query["approval_status"] = status
    
    members = await db.users.find(query, {"_id": 0}).to_list(1000)
    
    return [User(**member) for member in members]


# ==================== NOTIFICATION ENDPOINTS ====================

@api_router.get("/notifications", response_model=List[Notification])
async def get_notifications(
    user: User = Depends(lambda: get_current_user(db))
):
    """Get all notifications for current user"""
    notifications = await db.notifications.find(
        {"user_id": user.user_id},
        {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    
    return [Notification(**notif) for notif in notifications]


@api_router.post("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    user: User = Depends(lambda: get_current_user(db))
):
    """Mark a notification as read"""
    result = await db.notifications.update_one(
        {"notification_id": notification_id, "user_id": user.user_id},
        {"$set": {"read": True}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Notification not found")
    
    return {"message": "Notification marked as read"}


@api_router.post("/notifications/read-all")
async def mark_all_notifications_read(
    user: User = Depends(lambda: get_current_user(db))
):
    """Mark all notifications as read"""
    await db.notifications.update_many(
        {"user_id": user.user_id, "read": False},
        {"$set": {"read": True}}
    )
    
    return {"message": "All notifications marked as read"}


@api_router.get("/notifications/unread-count")
async def get_unread_count(
    user: User = Depends(lambda: get_current_user(db))
):
    """Get count of unread notifications"""
    count = await db.notifications.count_documents(
        {"user_id": user.user_id, "read": False}
    )
    
    return {"count": count}


# ==================== GENERAL ENDPOINTS ====================

@api_router.get("/")
async def root():
    return {"message": "Community App API", "version": "1.0.0"}


@api_router.get("/health")
async def health_check():
    return {"status": "healthy"}


# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
