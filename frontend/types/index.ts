export enum UserRole {
  MEMBER = 'member',
  ADMIN = 'admin',
}

export enum ApprovalStatus {
  PENDING = 'pending',
  APPROVED = 'approved',
  REJECTED = 'rejected',
}

export enum Gender {
  MALE = 'male',
  FEMALE = 'female',
  OTHER = 'other',
}

export interface User {
  user_id: string;
  email: string;
  phone_number?: string;
  name: string;
  profile_picture?: string;
  age?: number;
  gender?: Gender;
  role: UserRole;
  approval_status: ApprovalStatus;
  approval_count: number;
  approvers: string[];
  rejected_by: string[];
  created_at: string;
  updated_at: string;
}

export interface ApprovalRequest {
  request_id: string;
  user_id: string;
  requester_name: string;
  requester_email: string;
  requester_age: number;
  requester_gender: Gender;
  requester_picture?: string;
  approver_id: string;
  status: ApprovalStatus;
  created_at: string;
}

export interface Notification {
  notification_id: string;
  user_id: string;
  type: string;
  title: string;
  message: string;
  data?: any;
  read: boolean;
  created_at: string;
}
