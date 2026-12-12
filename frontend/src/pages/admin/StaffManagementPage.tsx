import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Edit2,
  KeyRound,
  Plus,
  Search,
  ShieldCheck,
  UserCheck,
  UserX,
} from "lucide-react";
import { userService } from "../../services/userService";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../context/ToastContext";
import { extractApiError, formatDateTime } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import { EmptyState } from "../../components/EmptyState";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { StaffFormModal } from "../../features/staff/StaffFormModal";
import { ResetPasswordModal } from "../../features/staff/ResetPasswordModal";
import type { CreateUserPayload, UpdateUserPayload, User } from "../../types/auth";
import { Select } from "../../components/ui/Select";

export function StaffManagementPage() {
  const { user: currentUser } = useAuth();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [searchTerm, setSearchTerm] = useState("");
  const [roleFilter, setRoleFilter] = useState<string>("ALL");
  const [formOpen, setFormOpen] = useState(false);
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [resetTarget, setResetTarget] = useState<User | null>(null);
  const [toggleTarget, setToggleTarget] = useState<User | null>(null);

  const usersQuery = useQuery({
    queryKey: ["users"],
    queryFn: () => userService.listUsers(),
  });

  const createMutation = useMutation({
    mutationFn: (payload: CreateUserPayload) => userService.createUser(payload),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ["users"] });
      showToast(`Created account for ${created.full_name}.`, "success");
      setFormOpen(false);
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: UpdateUserPayload }) =>
      userService.updateUser(id, payload),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["users"] });
      showToast(`Updated account for ${updated.full_name}.`, "success");
      setFormOpen(false);
      setEditingUser(null);
      setToggleTarget(null);
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const resetPasswordMutation = useMutation({
    mutationFn: ({ id, newPassword }: { id: string; newPassword: string }) =>
      userService.resetPassword(id, newPassword),
    onSuccess: () => {
      showToast("Password reset successfully.", "success");
      setResetTarget(null);
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const filteredUsers = (usersQuery.data ?? []).filter((account) => {
    const matchesRole = roleFilter === "ALL" || account.role.name === roleFilter;
    const query = searchTerm.trim().toLowerCase();
    const matchesSearch =
      !query ||
      account.full_name.toLowerCase().includes(query) ||
      account.email.toLowerCase().includes(query) ||
      (account.phone ?? "").toLowerCase().includes(query);
    return matchesRole && matchesSearch;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-[#171717]">Staff &amp; Access Management</h2>
          <p className="text-sm text-zinc-500">
            Manage facility Admin and Front Desk Staff accounts and role permissions.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setEditingUser(null);
            setFormOpen(true);
          }}
          className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700"
        >
          <Plus className="h-4 w-4" />
          Add Staff / Admin
        </button>
      </div>

      <div className="flex flex-col gap-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-2.5 h-4 w-4 text-zinc-400" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search by name, email, or phone..."
            className="w-full rounded-xl border border-zinc-300 py-2 pl-10 pr-3.5 text-sm text-[#171717] focus:border-red-500 focus:outline-none focus:ring-2 focus:ring-red-500/20"
          />
        </div>
        <div className="flex items-center gap-2">
          <label htmlFor="role-filter" className="text-xs font-medium text-zinc-500">
            Role:
          </label>
          <Select
            id="role-filter"
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm text-[#171717] focus:border-red-500 focus:outline-none"
          >
            <option value="ALL">All Roles</option>
            <option value="ADMIN">Admin</option>
            <option value="STAFF">Staff</option>
          </Select>
        </div>
      </div>

      {usersQuery.isLoading ? (
        <div className="rounded-xl border border-[#E5E7EB] bg-white p-8 text-center text-sm text-zinc-500">
          Loading facility accounts...
        </div>
      ) : usersQuery.isError ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
          {extractApiError(usersQuery.error, "Failed to load user accounts.")}
        </div>
      ) : filteredUsers.length === 0 ? (
        <EmptyState
          icon={ShieldCheck}
          title="No matching accounts"
          description="Try adjusting your search or role filter, or create a new staff account."
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
              <thead className="bg-zinc-50 text-xs font-semibold uppercase tracking-wide text-zinc-500">
                <tr>
                  <th className="px-6 py-3.5">Name &amp; Email</th>
                  <th className="px-6 py-3.5">Phone</th>
                  <th className="px-6 py-3.5">Role</th>
                  <th className="px-6 py-3.5">Status</th>
                  <th className="px-6 py-3.5">Last Login</th>
                  <th className="px-6 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {filteredUsers.map((account) => {
                  const isSelf = account.id === currentUser?.id;
                  return (
                    <tr key={account.id} className="hover:bg-zinc-50/70">
                      <td className="px-6 py-4">
                        <div className="font-semibold text-[#171717]">
                          {account.full_name} {isSelf ? <span className="text-xs text-[#E52424]">(You)</span> : null}
                        </div>
                        <div className="text-xs text-zinc-500">{account.email}</div>
                      </td>
                      <td className="px-6 py-4 text-[#525252]">{account.phone || "—"}</td>
                      <td className="px-6 py-4">
                        <StatusBadge
                          label={account.role.name}
                          tone={account.role.name === "ADMIN" ? "indigo" : "slate"}
                        />
                      </td>
                      <td className="px-6 py-4">
                        <StatusBadge
                          label={account.is_active ? "Active" : "Inactive"}
                          tone={account.is_active ? "success" : "danger"}
                        />
                      </td>
                      <td className="px-6 py-4 text-xs text-zinc-500">
                        {formatDateTime(account.last_login_at)}
                      </td>
                      <td className="px-6 py-4">
                        <div className="flex justify-end gap-2">
                          <button
                            type="button"
                            onClick={() => {
                              setEditingUser(account);
                              setFormOpen(true);
                            }}
                            title="Edit account"
                            className="rounded-lg border border-[#E5E7EB] p-1.5 text-[#525252] hover:bg-zinc-100"
                          >
                            <Edit2 className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setResetTarget(account)}
                            title="Reset password"
                            className="rounded-lg border border-[#E5E7EB] p-1.5 text-[#525252] hover:bg-zinc-100"
                          >
                            <KeyRound className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            disabled={isSelf}
                            onClick={() => setToggleTarget(account)}
                            title={account.is_active ? "Deactivate account" : "Activate account"}
                            className="rounded-lg border border-[#E5E7EB] p-1.5 text-[#525252] hover:bg-zinc-100 disabled:cursor-not-allowed disabled:opacity-40"
                          >
                            {account.is_active ? (
                              <UserX className="h-4 w-4 text-rose-600" />
                            ) : (
                              <UserCheck className="h-4 w-4 text-emerald-600" />
                            )}
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <StaffFormModal
        open={formOpen}
        editingUser={editingUser}
        isSubmitting={createMutation.isPending || updateMutation.isPending}
        onClose={() => {
          setFormOpen(false);
          setEditingUser(null);
        }}
        onCreate={async (payload) => {
          await createMutation.mutateAsync(payload);
        }}
        onUpdate={async (id, payload) => {
          await updateMutation.mutateAsync({ id, payload });
        }}
      />

      <ResetPasswordModal
        user={resetTarget}
        isSubmitting={resetPasswordMutation.isPending}
        onClose={() => setResetTarget(null)}
        onConfirm={async (id, newPassword) => {
          await resetPasswordMutation.mutateAsync({ id, newPassword });
        }}
      />

      <ConfirmDialog
        open={Boolean(toggleTarget)}
        title={toggleTarget?.is_active ? "Deactivate User Account" : "Activate User Account"}
        description={
          toggleTarget?.is_active
            ? `${toggleTarget?.full_name} will immediately lose access to the system.`
            : `${toggleTarget?.full_name} will regain access to the facility portal.`
        }
        confirmLabel={toggleTarget?.is_active ? "Deactivate" : "Activate"}
        variant={toggleTarget?.is_active ? "danger" : "primary"}
        isPending={updateMutation.isPending}
        onCancel={() => setToggleTarget(null)}
        onConfirm={() => {
          if (!toggleTarget) return;
          updateMutation.mutate({
            id: toggleTarget.id,
            payload: { is_active: !toggleTarget.is_active },
          });
        }}
      />
    </div>
  );
}
