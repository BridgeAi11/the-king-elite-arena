export const ARENA_MAPS_URL = "https://maps.app.goo.gl/ibQcUj8Rr1ZhzPeo6";

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "Never";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Invalid date";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function formatTimeIST(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: true,
  }).format(date);
}

export function formatHMS(totalSeconds: number): string {
  const safe = Math.max(0, Math.floor(totalSeconds));
  const hrs = Math.floor(safe / 3600);
  const mins = Math.floor((safe % 3600) / 60);
  const secs = safe % 60;
  return `${String(hrs).padStart(2, "0")}:${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function formatDurationDisplay(totalSeconds: number): string {
  const safe = Math.max(0, Math.floor(totalSeconds));
  const hrs = Math.floor(safe / 3600);
  const mins = Math.floor((safe % 3600) / 60);
  const secs = safe % 60;
  if (secs === 0) return `${hrs}h ${mins}m`;
  if (hrs > 0) return `${hrs}h ${mins}m ${secs}s`;
  return `${mins}m ${secs}s`;
}

export function computeLiveTimer(
  session: {
    session_status: string;
    accumulated_active_seconds: number;
    last_resumed_at: string | null;
    allowed_minutes: number;
    server_time_utc: string;
    elapsed_seconds: number;
    session_mode?: string;
    is_membership_session?: boolean;
    membership_remaining_seconds?: number | null;
    remaining_seconds?: number;
    overtime_seconds?: number;
  },
  nowMs: number,
  fetchedAtClientMs: number
): { elapsedSeconds: number; remainingSeconds: number; overtimeSeconds: number; isOvertime: boolean } {
  let elapsedSeconds = session.elapsed_seconds;
  if (
    (session.session_status === "ACTIVE" || session.session_status === "OVERTIME") &&
    session.last_resumed_at
  ) {
    const serverBaselineMs = new Date(session.server_time_utc).getTime();
    const clientAdvanceMs = Math.max(0, nowMs - fetchedAtClientMs);
    const estimatedServerNowMs = serverBaselineMs + clientAdvanceMs;
    const resumedMs = new Date(session.last_resumed_at).getTime();
    const activeDelta = Math.max(0, Math.floor((estimatedServerNowMs - resumedMs) / 1000));
    elapsedSeconds = session.accumulated_active_seconds + activeDelta;
  }

  const isOpenMembership =
    session.session_mode === "MEMBERSHIP_OPEN" ||
    Boolean(session.is_membership_session && session.allowed_minutes === 0);

  if (isOpenMembership) {
    if (session.session_status === "COMPLETED" || session.session_status === "CANCELLED") {
      const ot = session.overtime_seconds ?? 0;
      return {
        elapsedSeconds,
        remainingSeconds: 0,
        overtimeSeconds: ot,
        isOvertime: ot > 0,
      };
    }
    const baseWallet =
      typeof session.membership_remaining_seconds === "number"
        ? session.membership_remaining_seconds
        : (session.remaining_seconds ?? 0);
    const advanceSecs = Math.max(0, elapsedSeconds - session.elapsed_seconds);
    const remainingSeconds = Math.max(0, baseWallet - advanceSecs);
    const overtimeSeconds =
      (session.overtime_seconds ?? 0) + Math.max(0, advanceSecs - baseWallet);
    return {
      elapsedSeconds,
      remainingSeconds,
      overtimeSeconds,
      isOvertime: overtimeSeconds > 0 || session.session_status === "OVERTIME",
    };
  }

  const allowedSeconds = session.allowed_minutes * 60;
  const remainingSeconds = Math.max(0, allowedSeconds - elapsedSeconds);
  const overtimeSeconds = Math.max(0, elapsedSeconds - allowedSeconds);
  return {
    elapsedSeconds,
    remainingSeconds,
    overtimeSeconds,
    isOvertime: overtimeSeconds > 0 || session.session_status === "OVERTIME",
  };
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
  }).format(date);
}

export function formatCurrency(value: string | number | null | undefined): string {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return "₹0.00";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}

export function formatMinutesAsHours(minutes: number): string {
  if (!minutes || minutes <= 0) return "0m";
  const hrs = Math.floor(minutes / 60);
  const mins = minutes % 60;
  if (hrs === 0) return `${mins}m`;
  if (mins === 0) return `${hrs}h`;
  return `${hrs}h ${mins}m`;
}

export function extractApiError(error: unknown, fallback = "An unexpected error occurred."): string {
  if (typeof error === "object" && error !== null && "response" in error) {
    const resp = (error as { response?: { data?: { detail?: unknown } } }).response;
    const detail = resp?.data?.detail;
    if (typeof detail === "string") return detail;
    if (typeof detail === "object" && detail !== null && "message" in detail) {
      const msg = (detail as { message?: unknown }).message;
      if (typeof msg === "string") return msg;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { msg?: string };
      if (first?.msg) return first.msg;
    }
  }
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}
