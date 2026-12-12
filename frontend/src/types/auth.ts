export type UserRoleName = "ADMIN" | "STAFF";

export interface Role {
  id: string;
  name: UserRoleName;
  description: string | null;
  permissions: Record<string, string[]>;
}

export interface User {
  id: string;
  full_name: string;
  email: string;
  phone: string | null;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
  updated_at: string;
  role: Role;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface CreateUserPayload {
  full_name: string;
  email: string;
  phone?: string;
  password: string;
  role_name: UserRoleName;
  is_active: boolean;
}

export interface UpdateUserPayload {
  full_name?: string;
  phone?: string;
  role_name?: UserRoleName;
  is_active?: boolean;
}
