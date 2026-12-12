import { apiClient } from "./api";
import type { CreateUserPayload, Role, UpdateUserPayload, User } from "../types/auth";

export const userService = {
  async listUsers(params?: { role_name?: string; active_only?: boolean }): Promise<User[]> {
    const { data } = await apiClient.get<User[]>("/users", { params });
    return data;
  },

  async listRoles(): Promise<Role[]> {
    const { data } = await apiClient.get<Role[]>("/users/roles");
    return data;
  },

  async createUser(payload: CreateUserPayload): Promise<User> {
    const { data } = await apiClient.post<User>("/users", payload);
    return data;
  },

  async updateUser(userId: string, payload: UpdateUserPayload): Promise<User> {
    const { data } = await apiClient.patch<User>(`/users/${userId}`, payload);
    return data;
  },

  async resetPassword(userId: string, newPassword: string): Promise<void> {
    await apiClient.post(`/users/${userId}/reset-password`, {
      new_password: newPassword,
    });
  },
};
