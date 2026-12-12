import { useEffect, useState } from "react";
import { X } from "lucide-react";
import type { CreateUserPayload, UpdateUserPayload, User, UserRoleName } from "../../types/auth";
import { Select } from "../../components/ui/Select";

interface StaffFormModalProps {
  open: boolean;
  editingUser: User | null;
  isSubmitting: boolean;
  onClose: () => void;
  onCreate: (payload: CreateUserPayload) => Promise<void>;
  onUpdate: (userId: string, payload: UpdateUserPayload) => Promise<void>;
}

export function StaffFormModal({
  open,
  editingUser,
  isSubmitting,
  onClose,
  onCreate,
  onUpdate,
}: StaffFormModalProps) {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [roleName, setRoleName] = useState<UserRoleName>("STAFF");
  const [isActive, setIsActive] = useState(true);
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setValidationError(null);
    if (editingUser) {
      setFullName(editingUser.full_name);
      setEmail(editingUser.email);
      setPhone(editingUser.phone ?? "");
      setPassword("");
      setRoleName(editingUser.role.name);
      setIsActive(editingUser.is_active);
    } else {
      setFullName("");
      setEmail("");
      setPhone("");
      setPassword("");
      setRoleName("STAFF");
      setIsActive(true);
    }
  }, [open, editingUser]);

  if (!open) return null;

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setValidationError(null);

    if (fullName.trim().length < 2) {
      setValidationError("Full name must be at least 2 characters.");
      return;
    }

    if (!editingUser) {
      if (!email.trim()) {
        setValidationError("Email address is required.");
        return;
      }
      if (password.length < 8) {
        setValidationError("Password must be at least 8 characters.");
        return;
      }
      await onCreate({
        full_name: fullName.trim(),
        email: email.trim(),
        phone: phone.trim() || undefined,
        password,
        role_name: roleName,
        is_active: isActive,
      });
      return;
    }

    await onUpdate(editingUser.id, {
      full_name: fullName.trim(),
      phone: phone.trim() || undefined,
      role_name: roleName,
      is_active: isActive,
    });
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="w-full max-w-lg rounded-xl border border-[#E5E7EB] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
          <h2 className="text-base font-semibold text-[#171717]">
            {editingUser ? "Edit Facility Account" : "Create Staff / Admin Account"}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-100 hover:text-[#525252]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-6">
          {validationError ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
              {validationError}
            </div>
          ) : null}

          <div>
            <label htmlFor="staff-full-name" className="block text-sm font-medium text-zinc-700">
              Full Name
            </label>
            <input
              id="staff-full-name"
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="e.g., Arjun Nair"
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm text-[#171717] focus:border-red-500 focus:outline-none focus:ring-2 focus:ring-red-500/20"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="staff-email" className="block text-sm font-medium text-zinc-700">
                Email Address
              </label>
              <input
                id="staff-email"
                type="email"
                required
                disabled={Boolean(editingUser)}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="staff@kingelitearena.com"
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm text-[#171717] focus:border-red-500 focus:outline-none focus:ring-2 focus:ring-red-500/20 disabled:bg-zinc-100 disabled:text-zinc-500"
              />
            </div>

            <div>
              <label htmlFor="staff-phone" className="block text-sm font-medium text-zinc-700">
                Phone Number (Optional)
              </label>
              <input
                id="staff-phone"
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="9876543210"
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm text-[#171717] focus:border-red-500 focus:outline-none focus:ring-2 focus:ring-red-500/20"
              />
            </div>
          </div>

          {!editingUser ? (
            <div>
              <label htmlFor="staff-password" className="block text-sm font-medium text-zinc-700">
                Initial Password
              </label>
              <input
                id="staff-password"
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm text-[#171717] focus:border-red-500 focus:outline-none focus:ring-2 focus:ring-red-500/20"
              />
            </div>
          ) : null}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="staff-role" className="block text-sm font-medium text-zinc-700">
                Role
              </label>
              <Select
                id="staff-role"
                value={roleName}
                onChange={(e) => setRoleName(e.target.value as UserRoleName)}
                className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-sm text-[#171717] focus:border-red-500 focus:outline-none focus:ring-2 focus:ring-red-500/20"
              >
                <option value="STAFF">STAFF — Front Desk Operations</option>
                <option value="ADMIN">ADMIN — Full System Access</option>
              </Select>
            </div>

            <div className="flex items-end pb-2">
              <label className="inline-flex cursor-pointer items-center gap-2.5">
                <input
                  type="checkbox"
                  checked={isActive}
                  onChange={(e) => setIsActive(e.target.checked)}
                  className="h-4 w-4 rounded border-zinc-300 text-[#E52424] focus:ring-red-500"
                />
                <span className="text-sm font-medium text-zinc-700">Account Active</span>
              </label>
            </div>
          </div>

          <div className="flex flex-col-reverse gap-2.5 border-t border-[#E5E7EB] pt-4 sm:flex-row sm:justify-end">
            <button
              type="button"
              disabled={isSubmitting}
              onClick={onClose}
              className="inline-flex h-10 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white px-4 text-sm font-medium text-[#171717] hover:bg-[#F7F8FA]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-10 items-center justify-center rounded-lg bg-[#E52424] px-4 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
            >
              {isSubmitting
                ? "Saving..."
                : editingUser
                  ? "Save Changes"
                  : "Create Account"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
