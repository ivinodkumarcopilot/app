from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Dict
from datetime import datetime
from enum import Enum


class UserRole(str, Enum):
    MEMBER = "member"
    ADMIN = "admin"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Gender(str, Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"


class User(BaseModel):
    user_id: str
    email: EmailStr
    phone_number: Optional[str] = None
    name: str
    profile_picture: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[Gender] = None
    role: UserRole = UserRole.MEMBER
    approval_status: ApprovalStatus = ApprovalStatus.PENDING
    approval_count: int = 0
    approvers: List[str] = Field(default_factory=list)
    rejected_by: List[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class UserCreate(BaseModel):
    email: EmailStr
    name: str
    profile_picture: Optional[str] = None
    age: int
    gender: Gender
    phone_number: Optional[str] = None


class UserUpdate(BaseModel):
    name: Optional[str] = None
    profile_picture: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[Gender] = None
    phone_number: Optional[str] = None


class SessionData(BaseModel):
    user_id: str
    session_token: str
    email: EmailStr
    name: str
    picture: Optional[str] = None


class UserSession(BaseModel):
    user_id: str
    session_token: str
    expires_at: datetime
    created_at: datetime


class ApprovalRequest(BaseModel):
    request_id: str
    user_id: str
    requester_name: str
    requester_email: str
    requester_age: int
    requester_gender: Gender
    requester_picture: Optional[str] = None
    approver_id: str
    status: ApprovalStatus = ApprovalStatus.PENDING
    created_at: datetime


class ApprovalResponse(BaseModel):
    approved: bool
    reason: Optional[str] = None


class Notification(BaseModel):
    notification_id: str
    user_id: str
    type: str
    title: str
    message: str
    data: Optional[Dict] = None
    read: bool = False
    created_at: datetime
