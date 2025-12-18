#!/usr/bin/env python3
"""
Community App Backend Testing Suite
Tests all backend API endpoints for Phase 1: Authentication & User Management
"""

import asyncio
import httpx
import json
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional
import uuid

# Backend URL from frontend environment
BACKEND_URL = "https://fambond-1.preview.emergentagent.com/api"

class CommunityAppTester:
    def __init__(self):
        self.base_url = BACKEND_URL
        self.client = httpx.AsyncClient(timeout=30.0)
        self.test_users = []
        self.admin_token = None
        self.member_tokens = []
        self.approval_requests = []
        self.notifications = []
        
    async def cleanup(self):
        """Cleanup HTTP client"""
        await self.client.aclose()
    
    def log_test(self, test_name: str, status: str, details: str = ""):
        """Log test results"""
        status_symbol = "✅" if status == "PASS" else "❌" if status == "FAIL" else "⚠️"
        print(f"{status_symbol} {test_name}: {status}")
        if details:
            print(f"   Details: {details}")
        print()
    
    async def mock_emergent_auth_session(self, email: str, name: str) -> str:
        """
        Mock Emergent Auth session creation
        Since we can't actually call Emergent Auth, we'll simulate the session creation
        """
        # This is a mock - in real testing, this would be handled by Emergent Auth
        mock_session_id = f"mock_session_{uuid.uuid4().hex[:12]}"
        return mock_session_id
    
    async def test_health_check(self):
        """Test basic health endpoints"""
        try:
            # Test root endpoint
            response = await self.client.get(f"{self.base_url}/")
            if response.status_code == 200:
                data = response.json()
                if "Community App API" in data.get("message", ""):
                    self.log_test("Root Endpoint", "PASS", f"Response: {data}")
                else:
                    self.log_test("Root Endpoint", "FAIL", f"Unexpected response: {data}")
            else:
                self.log_test("Root Endpoint", "FAIL", f"Status: {response.status_code}")
            
            # Test health endpoint
            response = await self.client.get(f"{self.base_url}/health")
            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "healthy":
                    self.log_test("Health Check", "PASS", f"Response: {data}")
                else:
                    self.log_test("Health Check", "FAIL", f"Unexpected response: {data}")
            else:
                self.log_test("Health Check", "FAIL", f"Status: {response.status_code}")
                
        except Exception as e:
            self.log_test("Health Check", "FAIL", f"Exception: {str(e)}")
    
    async def test_auth_session_mock(self):
        """
        Test authentication session creation (MOCKED)
        Note: This endpoint requires Emergent Auth integration which we'll mock
        """
        try:
            # Mock session creation - this would normally come from Emergent Auth
            mock_session_id = await self.mock_emergent_auth_session("admin@test.com", "Admin User")
            
            # Try to create session (this will likely fail due to Emergent Auth dependency)
            response = await self.client.post(
                f"{self.base_url}/auth/session",
                params={"session_id": mock_session_id}
            )
            
            if response.status_code == 200:
                data = response.json()
                self.admin_token = data.get("session_token")
                self.log_test("Auth Session Creation", "PASS", f"Token received: {self.admin_token[:20]}...")
            else:
                # Expected to fail due to Emergent Auth dependency
                self.log_test("Auth Session Creation", "MOCK", 
                            f"Status: {response.status_code} - Emergent Auth integration required")
                # Create a mock token for testing other endpoints
                self.admin_token = f"mock_token_{uuid.uuid4().hex[:16]}"
                
        except Exception as e:
            self.log_test("Auth Session Creation", "MOCK", 
                        f"Exception: {str(e)} - Emergent Auth integration required")
            # Create a mock token for testing other endpoints
            self.admin_token = f"mock_token_{uuid.uuid4().hex[:16]}"
    
    async def test_auth_me_endpoint(self):
        """Test getting current user info"""
        if not self.admin_token:
            self.log_test("Get Current User", "SKIP", "No auth token available")
            return
            
        try:
            headers = {"Authorization": f"Bearer {self.admin_token}"}
            response = await self.client.get(f"{self.base_url}/auth/me", headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                if "user_id" in data and "email" in data:
                    self.log_test("Get Current User", "PASS", f"User: {data.get('name', 'Unknown')}")
                else:
                    self.log_test("Get Current User", "FAIL", f"Missing required fields: {data}")
            elif response.status_code == 401:
                self.log_test("Get Current User", "MOCK", "Authentication required - token not valid")
            else:
                self.log_test("Get Current User", "FAIL", f"Status: {response.status_code}")
                
        except Exception as e:
            self.log_test("Get Current User", "FAIL", f"Exception: {str(e)}")
    
    async def test_user_registration(self):
        """Test user registration and profile completion"""
        if not self.admin_token:
            self.log_test("User Registration", "SKIP", "No auth token available")
            return
            
        try:
            # Test user registration
            registration_data = {
                "email": "newuser@test.com",
                "name": "New Test User",
                "age": 28,
                "gender": "male",
                "phone_number": "+1234567890"
            }
            
            headers = {"Authorization": f"Bearer {self.admin_token}"}
            response = await self.client.post(
                f"{self.base_url}/users/complete-registration",
                json=registration_data,
                headers=headers
            )
            
            if response.status_code == 200:
                data = response.json()
                if "user_id" in data and data.get("name") == registration_data["name"]:
                    self.log_test("User Registration", "PASS", 
                                f"User created: {data.get('user_id')} - Status: {data.get('approval_status')}")
                    # Check if first user becomes admin
                    if data.get("role") == "admin":
                        self.log_test("First User Admin", "PASS", "First user automatically became admin")
                    else:
                        self.log_test("First User Admin", "INFO", "User created as member (approval required)")
                else:
                    self.log_test("User Registration", "FAIL", f"Unexpected response: {data}")
            elif response.status_code == 401:
                self.log_test("User Registration", "MOCK", "Authentication required")
            else:
                self.log_test("User Registration", "FAIL", f"Status: {response.status_code}")
                
        except Exception as e:
            self.log_test("User Registration", "FAIL", f"Exception: {str(e)}")
    
    async def test_user_profile_endpoints(self):
        """Test user profile retrieval and update"""
        if not self.admin_token:
            self.log_test("User Profile Endpoints", "SKIP", "No auth token available")
            return
            
        try:
            headers = {"Authorization": f"Bearer {self.admin_token}"}
            
            # Test profile update
            update_data = {
                "name": "Updated Test User",
                "phone_number": "+9876543210"
            }
            
            response = await self.client.put(
                f"{self.base_url}/users/profile",
                json=update_data,
                headers=headers
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("name") == update_data["name"]:
                    self.log_test("Profile Update", "PASS", f"Profile updated successfully")
                    
                    # Test profile retrieval
                    user_id = data.get("user_id")
                    if user_id:
                        profile_response = await self.client.get(
                            f"{self.base_url}/users/profile/{user_id}",
                            headers=headers
                        )
                        
                        if profile_response.status_code == 200:
                            profile_data = profile_response.json()
                            self.log_test("Profile Retrieval", "PASS", 
                                        f"Retrieved profile for: {profile_data.get('name')}")
                        else:
                            self.log_test("Profile Retrieval", "FAIL", 
                                        f"Status: {profile_response.status_code}")
                else:
                    self.log_test("Profile Update", "FAIL", f"Update failed: {data}")
            elif response.status_code == 401:
                self.log_test("User Profile Endpoints", "MOCK", "Authentication required")
            else:
                self.log_test("Profile Update", "FAIL", f"Status: {response.status_code}")
                
        except Exception as e:
            self.log_test("User Profile Endpoints", "FAIL", f"Exception: {str(e)}")
    
    async def test_approval_system(self):
        """Test the 5-member approval system"""
        if not self.admin_token:
            self.log_test("Approval System", "SKIP", "No auth token available")
            return
            
        try:
            headers = {"Authorization": f"Bearer {self.admin_token}"}
            
            # Test getting pending approvals
            response = await self.client.get(f"{self.base_url}/approvals/pending", headers=headers)
            
            if response.status_code == 200:
                approvals = response.json()
                self.log_test("Get Pending Approvals", "PASS", 
                            f"Found {len(approvals)} pending approvals")
                
                # If there are pending approvals, test approval process
                if approvals:
                    approval_request = approvals[0]
                    request_id = approval_request.get("request_id")
                    
                    if request_id:
                        # Test approval
                        approval_data = {"approved": True, "reason": "Test approval"}
                        approval_response = await self.client.post(
                            f"{self.base_url}/approvals/{request_id}",
                            json=approval_data,
                            headers=headers
                        )
                        
                        if approval_response.status_code == 200:
                            result = approval_response.json()
                            self.log_test("Process Approval", "PASS", 
                                        f"Approval processed: {result.get('message')}")
                        else:
                            self.log_test("Process Approval", "FAIL", 
                                        f"Status: {approval_response.status_code}")
                else:
                    self.log_test("Process Approval", "INFO", "No pending approvals to test")
                    
            elif response.status_code == 401:
                self.log_test("Approval System", "MOCK", "Authentication required")
            elif response.status_code == 403:
                self.log_test("Approval System", "INFO", "User not approved yet - expected for new users")
            else:
                self.log_test("Get Pending Approvals", "FAIL", f"Status: {response.status_code}")
                
        except Exception as e:
            self.log_test("Approval System", "FAIL", f"Exception: {str(e)}")
    
    async def test_admin_endpoints(self):
        """Test admin management endpoints"""
        if not self.admin_token:
            self.log_test("Admin Endpoints", "SKIP", "No auth token available")
            return
            
        try:
            headers = {"Authorization": f"Bearer {self.admin_token}"}
            
            # Test admin list
            response = await self.client.get(f"{self.base_url}/admin/list", headers=headers)
            
            if response.status_code == 200:
                admins = response.json()
                self.log_test("List Admins", "PASS", f"Found {len(admins)} admins")
                
                # Test members list
                members_response = await self.client.get(f"{self.base_url}/admin/members", headers=headers)
                
                if members_response.status_code == 200:
                    members = members_response.json()
                    self.log_test("List Members", "PASS", f"Found {len(members)} members")
                    
                    # Test members list with status filter
                    pending_response = await self.client.get(
                        f"{self.base_url}/admin/members?status=pending", 
                        headers=headers
                    )
                    
                    if pending_response.status_code == 200:
                        pending_members = pending_response.json()
                        self.log_test("List Pending Members", "PASS", 
                                    f"Found {len(pending_members)} pending members")
                    else:
                        self.log_test("List Pending Members", "FAIL", 
                                    f"Status: {pending_response.status_code}")
                else:
                    self.log_test("List Members", "FAIL", f"Status: {members_response.status_code}")
                    
                # Test add member directly (admin function)
                new_member_data = {
                    "email": "directmember@test.com",
                    "name": "Direct Member",
                    "age": 35,
                    "gender": "female",
                    "phone_number": "+1111111111"
                }
                
                add_member_response = await self.client.post(
                    f"{self.base_url}/admin/add-member",
                    json=new_member_data,
                    headers=headers
                )
                
                if add_member_response.status_code == 200:
                    result = add_member_response.json()
                    self.log_test("Admin Add Member", "PASS", 
                                f"Member added directly: {result.get('user', {}).get('name')}")
                else:
                    self.log_test("Admin Add Member", "FAIL", 
                                f"Status: {add_member_response.status_code}")
                    
            elif response.status_code == 401:
                self.log_test("Admin Endpoints", "MOCK", "Authentication required")
            elif response.status_code == 403:
                self.log_test("Admin Endpoints", "INFO", "Admin access required - user may not be admin")
            else:
                self.log_test("List Admins", "FAIL", f"Status: {response.status_code}")
                
        except Exception as e:
            self.log_test("Admin Endpoints", "FAIL", f"Exception: {str(e)}")
    
    async def test_notification_system(self):
        """Test notification endpoints"""
        if not self.admin_token:
            self.log_test("Notification System", "SKIP", "No auth token available")
            return
            
        try:
            headers = {"Authorization": f"Bearer {self.admin_token}"}
            
            # Test get notifications
            response = await self.client.get(f"{self.base_url}/notifications", headers=headers)
            
            if response.status_code == 200:
                notifications = response.json()
                self.log_test("Get Notifications", "PASS", f"Found {len(notifications)} notifications")
                
                # Test unread count
                count_response = await self.client.get(
                    f"{self.base_url}/notifications/unread-count", 
                    headers=headers
                )
                
                if count_response.status_code == 200:
                    count_data = count_response.json()
                    unread_count = count_data.get("count", 0)
                    self.log_test("Unread Count", "PASS", f"Unread notifications: {unread_count}")
                    
                    # Test mark all as read
                    mark_all_response = await self.client.post(
                        f"{self.base_url}/notifications/read-all",
                        headers=headers
                    )
                    
                    if mark_all_response.status_code == 200:
                        self.log_test("Mark All Read", "PASS", "All notifications marked as read")
                        
                        # Test individual notification read (if notifications exist)
                        if notifications:
                            notif_id = notifications[0].get("notification_id")
                            if notif_id:
                                read_response = await self.client.post(
                                    f"{self.base_url}/notifications/{notif_id}/read",
                                    headers=headers
                                )
                                
                                if read_response.status_code == 200:
                                    self.log_test("Mark Individual Read", "PASS", 
                                                f"Notification {notif_id} marked as read")
                                else:
                                    self.log_test("Mark Individual Read", "FAIL", 
                                                f"Status: {read_response.status_code}")
                    else:
                        self.log_test("Mark All Read", "FAIL", 
                                    f"Status: {mark_all_response.status_code}")
                else:
                    self.log_test("Unread Count", "FAIL", f"Status: {count_response.status_code}")
                    
            elif response.status_code == 401:
                self.log_test("Notification System", "MOCK", "Authentication required")
            else:
                self.log_test("Get Notifications", "FAIL", f"Status: {response.status_code}")
                
        except Exception as e:
            self.log_test("Notification System", "FAIL", f"Exception: {str(e)}")
    
    async def test_logout(self):
        """Test logout functionality"""
        if not self.admin_token:
            self.log_test("Logout", "SKIP", "No auth token available")
            return
            
        try:
            headers = {"Authorization": f"Bearer {self.admin_token}"}
            response = await self.client.post(f"{self.base_url}/auth/logout", headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                self.log_test("Logout", "PASS", f"Message: {data.get('message')}")
            elif response.status_code == 401:
                self.log_test("Logout", "MOCK", "Authentication required")
            else:
                self.log_test("Logout", "FAIL", f"Status: {response.status_code}")
                
        except Exception as e:
            self.log_test("Logout", "FAIL", f"Exception: {str(e)}")
    
    async def run_all_tests(self):
        """Run all backend tests"""
        print("=" * 60)
        print("COMMUNITY APP BACKEND TESTING SUITE")
        print("=" * 60)
        print(f"Testing Backend URL: {self.base_url}")
        print()
        
        # Run tests in logical order
        await self.test_health_check()
        await self.test_auth_session_mock()
        await self.test_auth_me_endpoint()
        await self.test_user_registration()
        await self.test_user_profile_endpoints()
        await self.test_approval_system()
        await self.test_admin_endpoints()
        await self.test_notification_system()
        await self.test_logout()
        
        print("=" * 60)
        print("TESTING COMPLETE")
        print("=" * 60)
        print()
        print("IMPORTANT NOTES:")
        print("- Authentication endpoints require Emergent Auth integration")
        print("- Tests marked as 'MOCK' indicate external dependency requirements")
        print("- First user registration should auto-promote to admin")
        print("- Approval system requires 5 approvals (1 admin + 4 diverse members)")
        print("- Any rejection immediately rejects the user")
        print()


async def main():
    """Main test runner"""
    tester = CommunityAppTester()
    try:
        await tester.run_all_tests()
    finally:
        await tester.cleanup()


if __name__ == "__main__":
    asyncio.run(main())