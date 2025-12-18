import random
from typing import List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from models import User, Gender, ApprovalRequest, ApprovalStatus
import uuid
from datetime import datetime, timezone


async def select_diverse_approvers(
    db: AsyncIOMotorDatabase,
    new_user_age: int,
    new_user_gender: Gender
) -> List[User]:
    """Select 4 diverse members based on age group and gender"""
    # Get all approved members (excluding admins)
    all_members = await db.users.find(
        {
            "approval_status": "approved",
            "role": "member"
        },
        {"_id": 0}
    ).to_list(1000)
    
    if len(all_members) < 4:
        # Not enough members, return what we have
        return [User(**m) for m in all_members]
    
    # Categorize members by age groups and gender
    age_groups = {
        "young": [],      # < 30
        "middle": [],     # 30-50
        "senior": []      # > 50
    }
    
    genders = {
        "male": [],
        "female": [],
        "other": []
    }
    
    for member in all_members:
        # Categorize by age
        age = member.get("age", 30)
        if age < 30:
            age_groups["young"].append(member)
        elif age <= 50:
            age_groups["middle"].append(member)
        else:
            age_groups["senior"].append(member)
        
        # Categorize by gender
        gender = member.get("gender", "other")
        genders[gender].append(member)
    
    # Select diverse approvers
    selected = []
    
    # Try to get at least 2 different genders
    opposite_gender = "female" if new_user_gender == "male" else "male"
    
    # Select 2 from opposite gender if available
    if genders[opposite_gender]:
        num_to_select = min(2, len(genders[opposite_gender]))
        selected.extend(random.sample(genders[opposite_gender], num_to_select))
    
    # Select from different age groups
    age_group_names = list(age_groups.keys())
    random.shuffle(age_group_names)
    
    for age_group_name in age_group_names:
        if len(selected) >= 4:
            break
        
        available = [m for m in age_groups[age_group_name] if m not in selected]
        if available:
            num_needed = 4 - len(selected)
            num_to_select = min(num_needed, len(available))
            selected.extend(random.sample(available, num_to_select))
    
    # If still not enough, fill from remaining members
    if len(selected) < 4:
        remaining = [m for m in all_members if m not in selected]
        if remaining:
            num_needed = 4 - len(selected)
            num_to_select = min(num_needed, len(remaining))
            selected.extend(random.sample(remaining, num_to_select))
    
    return [User(**m) for m in selected[:4]]


async def create_approval_requests(
    db: AsyncIOMotorDatabase,
    user_id: str,
    user_name: str,
    user_email: str,
    user_age: int,
    user_gender: Gender,
    user_picture: Optional[str],
    admin_id: str,
    member_approver_ids: List[str]
) -> List[ApprovalRequest]:
    """Create approval requests for admin and selected members"""
    requests = []
    all_approver_ids = [admin_id] + member_approver_ids
    
    for approver_id in all_approver_ids:
        request = ApprovalRequest(
            request_id=f"req_{uuid.uuid4().hex[:12]}",
            user_id=user_id,
            requester_name=user_name,
            requester_email=user_email,
            requester_age=user_age,
            requester_gender=user_gender,
            requester_picture=user_picture,
            approver_id=approver_id,
            status=ApprovalStatus.PENDING,
            created_at=datetime.now(timezone.utc)
        )
        requests.append(request)
        await db.approval_requests.insert_one(request.model_dump())
    
    return requests


async def process_approval(
    db: AsyncIOMotorDatabase,
    request_id: str,
    approver_id: str,
    approved: bool
) -> dict:
    """Process an approval/rejection"""
    # Get the approval request
    request = await db.approval_requests.find_one(
        {"request_id": request_id, "approver_id": approver_id},
        {"_id": 0}
    )
    
    if not request:
        raise ValueError("Approval request not found")
    
    if request["status"] != "pending":
        raise ValueError("This request has already been processed")
    
    # Update the approval request
    new_status = ApprovalStatus.APPROVED if approved else ApprovalStatus.REJECTED
    await db.approval_requests.update_one(
        {"request_id": request_id},
        {"$set": {"status": new_status}}
    )
    
    user_id = request["user_id"]
    
    # Update the user's approval list
    if approved:
        await db.users.update_one(
            {"user_id": user_id},
            {
                "$inc": {"approval_count": 1},
                "$push": {"approvers": approver_id}
            }
        )
    else:
        await db.users.update_one(
            {"user_id": user_id},
            {"$push": {"rejected_by": approver_id}}
        )
    
    # Check if user has been rejected by anyone
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if user and len(user.get("rejected_by", [])) > 0:
        # User has been rejected, update status
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {"approval_status": "rejected"}}
        )
        return {"status": "rejected", "message": "User application rejected"}
    
    # Check if user has 5 approvals
    if user and user.get("approval_count", 0) >= 5:
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {"approval_status": "approved"}}
        )
        return {"status": "approved", "message": "User approved and can now access the community"}
    
    return {"status": "pending", "message": f"Approval recorded. {user.get('approval_count', 0)}/5 approvals received"}
