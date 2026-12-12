import { useEffect, useState } from "react";
import { KeyRound, X } from "lucide-react";
import type { User } from "../../types/auth";

interface ResetPasswordModalProps {
  user: User | null;
  isSubmitting: boolean;
  onClose: () => void;
  onConfirm: (userId: string, newPassword: string) => Promise<void>;
}

export function ResetPasswordModal({
  user,
  isSubmitting,
  onClose,
  onConfirm,
}: ResetPasswordModalProps) {
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setNewPassword("");
    setConfirmPassword("");
    setError(null);
  }, [user]);

  if (!user) return null;

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);

    if (newPassword.length < 8) {
      setError("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    await onConfirm(user.id, newPassword);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="w-full max-w-md rounded-xl border border-[#E5E7EB] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
          <div className="flex items-center gap-2">
            <KeyRound className="h-5 w-5 text-[#E52424]" />
            <h2 className="text-base font-semibold text-[#171717]">Reset Account Password</h2>
          </div>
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
          <p className="text-sm text-[#525252]">
            Setting a new password for <span className="font-semibold text-[#171717]">{user.full_name}</span> ({user.email}).
          </p>

          {error ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
              {error}
            </div>
          ) : null}

          <div>
            <label htmlFor="reset-password-input" className="block text-sm font-medium text-zinc-700">
              New Password
            </label>
            <input
              id="reset-password-input"
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm text-[#171717] focus:border-red-500 focus:outline-none focus:ring-2 focus:ring-red-500/20"
            />
          </div>

          <div>
            <label htmlFor="reset-password-confirm" className="block text-sm font-medium text-zinc-700">
              Confirm New Password
            </label>
            <input
              id="reset-password-confirm"
              type="password"
              required
              minLength={8}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm text-[#171717] focus:border-red-500 focus:outline-none focus:ring-2 focus:ring-red-500/20"
            />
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
              {isSubmitting ? "Updating..." : "Reset Password"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
