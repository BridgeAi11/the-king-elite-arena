import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bell,
  CheckCircle2,
  Edit3,
  FileText,
  Play,
  RefreshCw,
  RotateCw,
  Search,
  Send,
  Settings,
  X,
} from "lucide-react";
import { notificationService } from "../../services/notificationService";
import { customerService } from "../../services/customerService";
import { useToast } from "../../context/ToastContext";
import { extractApiError, formatDateTime } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import type { NotificationChannel, NotificationTemplate } from "../../types/phase5";
import { Select } from "../../components/ui/Select";

const LOG_TONE: Record<string, "success" | "danger" | "amber"> = {
  SENT: "success",
  FAILED: "danger",
  QUEUED: "amber",
};

const TEMPLATE_VARIABLES = [
 "{customer_name}",
 "{booking_reference}",
 "{booking_date}",
 "{sport_name}",
 "{plan_name}",
 "{membership_expiry}",
 "{remaining_hours}",
 "{payment_amount}",
 "{receipt_number}",
 "{invoice_number}",
];

export function NotificationsAdminPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<"logs" | "templates" | "settings">("logs");
  const [logSearch, setLogSearch] = useState("");
  const [channelFilter, setChannelFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [logPage, setLogPage] = useState(0);

  // Edit template modal
  const [editingTpl, setEditingTpl] = useState<NotificationTemplate | null>(null);
  const [tplName, setTplName] = useState("");
  const [tplBody, setTplBody] = useState("");
  const [tplActive, setTplActive] = useState(true);

  // Manual Send Test Modal
  const [sendOpen, setSendOpen] = useState(false);
  const [sendCustomerId, setSendCustomerId] = useState("");
  const [sendChannel, setSendChannel] = useState<NotificationChannel>("WHATSAPP");
  const [sendEventType, setSendEventType] = useState("BOOKING_CONFIRMATION");
  const [sendPhone, setSendPhone] = useState("");
  const [sendCustomMsg, setSendCustomMsg] = useState("");

  const settingsQuery = useQuery({
    queryKey: ["notification-settings"],
    queryFn: notificationService.getSettings,
  });

  const templatesQuery = useQuery({
    queryKey: ["notification-templates"],
    queryFn: () => notificationService.listTemplates(),
    enabled: tab === "templates",
  });

  const logsQuery = useQuery({
    queryKey: ["notification-logs", logSearch, channelFilter, statusFilter, logPage],
    queryFn: () =>
      notificationService.listLogs({
        search: logSearch.trim() || undefined,
        channel: channelFilter || undefined,
        status: statusFilter || undefined,
        limit: 20,
        offset: logPage * 20,
      }),
    enabled: tab === "logs",
  });

  const customersQuery = useQuery({
    queryKey: ["customers", "notify-modal"],
    queryFn: () => customerService.listCustomers({ status: "ACTIVE" }),
    enabled: sendOpen,
  });

  const refreshAll = () => {
    queryClient.invalidateQueries({ queryKey: ["notification-settings"] });
    queryClient.invalidateQueries({ queryKey: ["notification-templates"] });
    queryClient.invalidateQueries({ queryKey: ["notification-logs"] });
  };

  const updateSettingsMutation = useMutation({
    mutationFn: notificationService.updateSettings,
    onSuccess: () => {
      refreshAll();
      showToast("Notification settings updated.", "success");
    },
    onError: (err) => showToast(extractApiError(err, "Failed to update settings."), "error"),
  });

  const updateTemplateMutation = useMutation({
    mutationFn: ({
      id,
      payload,
    }: {
      id: string;
      payload: { name: string; body_template: string; is_active: boolean };
    }) => notificationService.updateTemplate(id, payload),
    onSuccess: () => {
      refreshAll();
      showToast("Notification template updated.", "success");
      setEditingTpl(null);
    },
    onError: (err) => showToast(extractApiError(err, "Template update failed."), "error"),
  });

  const retryMutation = useMutation({
    mutationFn: ({ id }: { id: string }) => notificationService.retryNotification(id),
    onSuccess: (log) => {
      refreshAll();
      showToast(`Retry finished with status: ${log.status}`, log.status === "SENT" ? "success" : "error");
    },
    onError: (err) => showToast(extractApiError(err, "Retry failed."), "error"),
  });

  const remindersMutation = useMutation({
    mutationFn: notificationService.runReminders,
    onSuccess: (res) => {
      refreshAll();
      showToast(
        `Reminders dispatched — Expiry: ${res.expiry_reminders_sent}, Low Balance: ${res.low_balance_alerts_sent}, Skipped duplicates: ${res.skipped_duplicates}.`,
       "success"
      );
    },
    onError: (err) => showToast(extractApiError(err, "Reminder sweep failed."), "error"),
  });

  const sendMutation = useMutation({
    mutationFn: notificationService.sendNotification,
    onSuccess: (log) => {
      refreshAll();
      showToast(`Notification ${log.status} via ${log.channel}.`, log.status === "SENT" ? "success" : "error");
      setSendOpen(false);
    },
    onError: (err) => showToast(extractApiError(err, "Send failed."), "error"),
  });

  const cfg = settingsQuery.data;
  const templates = templatesQuery.data ?? [];
  const logs = logsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-[#171717]">SMS &amp; WhatsApp Notifications</h2>
          <p className="text-sm text-zinc-500">
            Configure templates, automated triggers, expiry/low-balance reminders, and inspect
            delivery retries.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => remindersMutation.mutate()}
            disabled={remindersMutation.isPending}
            className="inline-flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-sm font-semibold text-amber-800 hover:bg-amber-100 disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            {remindersMutation.isPending ? "Running..." : "Run Expiry & Balance Reminders"}
          </button>
          <button
            type="button"
            onClick={() => {
              setSendCustomerId("");
              setSendChannel("WHATSAPP");
              setSendEventType("BOOKING_CONFIRMATION");
              setSendPhone("");
              setSendCustomMsg("");
              setSendOpen(true);
            }}
            className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700"
          >
            <Send className="h-4 w-4" />
            Send Notification
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 overflow-x-auto border-b border-[#E5E7EB] pb-1 no-scrollbar">
        {[
          { key: "logs", label: "Delivery Logs", icon: Bell },
          { key: "templates", label: "Message Templates", icon: FileText },
          { key: "settings", label: "Provider & Trigger Settings", icon: Settings },
        ].map((item) => {
          const Icon = item.icon;
          const active = tab === item.key;
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => setTab(item.key as typeof tab)}
              className={`inline-flex shrink-0 whitespace-nowrap items-center gap-2 border-b-2 px-3.5 py-2 text-xs font-semibold transition sm:px-4 sm:py-2.5 sm:text-sm ${
                active
                  ? "border-red-600 text-[#E52424]"
                  : "border-transparent text-zinc-500 hover:text-zinc-800"
              }`}
            >
              <Icon className="h-4 w-4" />
              {item.label}
            </button>
          );
        })}
      </div>

      {/* TAB 1: LOGS */}
      {tab === "logs" ? (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm sm:grid-cols-4">
            <div className="relative sm:col-span-2">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
              <input
                type="text"
                value={logSearch}
                onChange={(e) => {
                  setLogSearch(e.target.value);
                  setLogPage(0);
                }}
                placeholder="Search customer, mobile, message body, event..."
                className="w-full rounded-xl border border-zinc-300 py-2 pl-9 pr-3 text-sm"
              />
            </div>
            <Select
              value={channelFilter}
              onChange={(e) => {
                setChannelFilter(e.target.value);
                setLogPage(0);
              }}
              className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All Channels</option>
              <option value="SMS">SMS</option>
              <option value="WHATSAPP">WHATSAPP</option>
            </Select>
            <Select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setLogPage(0);
              }}
              className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All Statuses</option>
              <option value="SENT">SENT</option>
              <option value="FAILED">FAILED</option>
              <option value="QUEUED">QUEUED</option>
            </Select>
          </div>

          <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
            {logsQuery.isLoading ? (
              <div className="p-8 text-center text-sm text-zinc-500">Loading delivery logs...</div>
            ) : logs.length === 0 ? (
              <div className="p-10 text-center text-sm text-zinc-500">
                No notification logs found.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
                  <thead className="bg-zinc-50 text-xs font-semibold uppercase text-zinc-500">
                    <tr>
                      <th className="px-4 py-3">Timestamp</th>
                      <th className="px-4 py-3">Customer &amp; Phone</th>
                      <th className="px-4 py-3">Channel / Event</th>
                      <th className="px-4 py-3">Rendered Message</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Retry</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {logs.map((log) => (
                      <tr key={log.id} className="hover:bg-zinc-50/70">
                        <td className="px-4 py-3 text-xs text-zinc-500">
                          {formatDateTime(log.sent_at || log.created_at)}
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <p className="font-semibold text-[#171717]">
                            {log.customer_name || "Direct Recipient"}
                          </p>
                          <p className="font-mono text-zinc-500">{log.recipient_phone}</p>
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <span className="font-bold text-red-700">{log.channel}</span>
                          <p className="text-[#525252]">{log.event_type}</p>
                        </td>
                        <td className="max-w-md px-4 py-3 text-xs text-zinc-700">
                          <p className="line-clamp-2">{log.message_body}</p>
                          {log.error_message ? (
                            <p className="mt-1 text-rose-600">Error: {log.error_message}</p>
                          ) : null}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge
                            label={`${log.status}${log.retry_count ? ` (${log.retry_count}x)` : ""}`}
                            tone={LOG_TONE[log.status] ?? "amber"}
                          />
                        </td>
                        <td className="px-4 py-3 text-right">
                          {log.status !== "SENT" ? (
                            <button
                              type="button"
                              onClick={() => retryMutation.mutate({ id: log.id })}
                              className="inline-flex items-center gap-1 rounded-lg bg-[#E52424] px-2.5 py-1 text-xs font-semibold text-white hover:bg-red-700"
                            >
                              <RotateCw className="h-3.5 w-3.5" />
                              Retry
                            </button>
                          ) : (
                            <span className="font-mono text-[11px] text-zinc-400">
                              {log.provider_message_id}
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="flex items-center justify-between border-t border-[#E5E7EB] px-4 py-3 text-xs text-zinc-500">
              <span>Page {logPage + 1}</span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={logPage === 0}
                  onClick={() => setLogPage((p) => Math.max(0, p - 1))}
                  className="rounded-lg border border-zinc-300 px-3 py-1 disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={logs.length < 20}
                  onClick={() => setLogPage((p) => p + 1)}
                  className="rounded-lg border border-zinc-300 px-3 py-1 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          </div>
        </div>
      ) : null}

      {/* TAB 2: TEMPLATES */}
      {tab === "templates" ? (
        <div className="space-y-4">
          <div className="rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm">
            <p className="text-xs font-semibold uppercase text-zinc-500">
              Supported Template Variables
            </p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {TEMPLATE_VARIABLES.map((v) => (
                <code
                  key={v}
                  className="rounded-md border border-red-200 bg-red-50 px-2 py-0.5 text-xs font-semibold text-red-700"
                >
                  {v}
                </code>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {templates.map((tpl) => (
              <div
                key={tpl.id}
                className="rounded-xl border border-[#E5E7EB] bg-white p-5 shadow-sm"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-[11px] font-bold uppercase tracking-wider text-[#E52424]">
                      {tpl.channel} &middot; {tpl.event_type}
                    </span>
                    <h3 className="text-sm font-bold text-[#171717]">{tpl.name}</h3>
                  </div>
                  <StatusBadge
                    label={tpl.is_active ? "ACTIVE" : "INACTIVE"}
                    tone={tpl.is_active ? "success" : "slate"}
                  />
                </div>
                <p className="mt-3 rounded-xl border border-zinc-100 bg-zinc-50 p-3 text-xs text-zinc-700">
                  {tpl.body_template}
                </p>
                <div className="mt-3 flex justify-end">
                  <button
                    type="button"
                    onClick={() => {
                      setEditingTpl(tpl);
                      setTplName(tpl.name);
                      setTplBody(tpl.body_template);
                      setTplActive(tpl.is_active);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 px-3 py-1.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    Edit Template
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {/* TAB 3: SETTINGS */}
      {tab === "settings" && cfg ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="space-y-4 rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-sm">
            <h3 className="text-base font-bold text-[#171717]">Channel &amp; Event Toggles</h3>
            {[
              { key: "sms_enabled", label: "Enable SMS Gateway Dispatch" },
              { key: "whatsapp_enabled", label: "Enable WhatsApp Business Dispatch" },
              { key: "auto_send_booking_confirm", label: "Auto-send Booking Confirmations" },
              { key: "auto_send_booking_cancel", label: "Auto-send Booking Cancellations" },
              { key: "auto_send_membership_confirm", label: "Auto-send Membership Activation" },
              { key: "auto_send_payment_confirm", label: "Auto-send Counter Payment Receipts" },
              { key: "auto_send_invoice", label: "Auto-send Invoice Notifications" },
            ].map((item) => {
              const checked = Boolean(cfg[item.key as keyof typeof cfg]);
              return (
                <label
                  key={item.key}
                  className="flex cursor-pointer items-center justify-between rounded-xl border border-[#E5E7EB] px-4 py-3 text-sm"
                >
                  <span className="font-medium text-zinc-800">{item.label}</span>
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={(e) =>
                      updateSettingsMutation.mutate({ [item.key]: e.target.checked })
                    }
                    className="h-4 w-4 rounded border-zinc-300 text-[#E52424]"
                  />
                </label>
              );
            })}
          </div>

          <div className="space-y-4 rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-sm">
            <h3 className="text-base font-bold text-[#171717]">
              Reminder Thresholds &amp; Env Credentials
            </h3>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Expiry Reminder Window (Days)
                </label>
                <input
                  type="number"
                  min={1}
                  max={60}
                  defaultValue={cfg.expiry_reminder_days}
                  onBlur={(e) =>
                    updateSettingsMutation.mutate({
                      expiry_reminder_days: Number(e.target.value || 5),
                    })
                  }
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Low Balance Threshold (Mins)
                </label>
                <input
                  type="number"
                  min={15}
                  max={1200}
                  defaultValue={cfg.low_balance_threshold_minutes}
                  onBlur={(e) =>
                    updateSettingsMutation.mutate({
                      low_balance_threshold_minutes: Number(e.target.value || 120),
                    })
                  }
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div className="space-y-2 rounded-xl border border-[#E5E7EB] bg-zinc-50 p-4 text-xs">
              <p className="font-semibold text-zinc-700">
                Provider Credentials (Environment Variables Only)
              </p>
              <div className="flex items-center justify-between">
                <span>SMS_API_KEY ({cfg.sms_provider})</span>
                <span className="inline-flex items-center gap-1 font-semibold text-emerald-700">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {cfg.sms_api_key_configured ? "Configured" : "Not Set"}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span>WHATSAPP_API_KEY ({cfg.whatsapp_provider})</span>
                <span className="inline-flex items-center gap-1 font-semibold text-emerald-700">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {cfg.whatsapp_api_key_configured ? "Configured" : "Not Set"}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span>NOTIFICATION_SENDER_ID</span>
                <span className="font-mono font-semibold text-zinc-800">{cfg.sender_id}</span>
              </div>
            </div>

            <button
              type="button"
              onClick={refreshAll}
              className="inline-flex items-center gap-2 rounded-xl border border-zinc-300 px-3.5 py-2 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Reload Status
            </button>
          </div>
        </div>
      ) : null}

      {/* Edit Template Modal */}
      {editingTpl ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-lg rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3">
              <h3 className="text-base font-bold text-[#171717]">
                Edit {editingTpl.channel} Template ({editingTpl.event_type})
              </h3>
              <button
                type="button"
                onClick={() => setEditingTpl(null)}
                className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Template Name
                </label>
                <input
                  value={tplName}
                  onChange={(e) => setTplName(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Message Body
                </label>
                <textarea
                  rows={4}
                  value={tplBody}
                  onChange={(e) => setTplBody(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
              </div>
              <label className="inline-flex cursor-pointer items-center gap-2 text-sm font-medium text-zinc-700">
                <input
                  type="checkbox"
                  checked={tplActive}
                  onChange={(e) => setTplActive(e.target.checked)}
                  className="h-4 w-4 rounded border-zinc-300 text-[#E52424]"
                />
                Template Active
              </label>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setEditingTpl(null)}
                className="rounded-xl border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() =>
                  updateTemplateMutation.mutate({
                    id: editingTpl.id,
                    payload: {
                      name: tplName.trim(),
                      body_template: tplBody.trim(),
                      is_active: tplActive,
                    },
                  })
                }
                className="rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white hover:bg-red-700"
              >
                Save Template
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {/* Send Test Notification Modal */}
      {sendOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3">
              <h3 className="text-base font-bold text-[#171717]">Send Manual Notification</h3>
              <button
                type="button"
                onClick={() => setSendOpen(false)}
                className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendMutation.mutate({
                  customer_id: sendCustomerId || undefined,
                  channel: sendChannel,
                  event_type: sendEventType,
                  recipient_phone: sendPhone.trim() || undefined,
                  custom_message: sendCustomMsg.trim() || undefined,
                });
              }}
              className="space-y-3"
            >
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Customer (Optional if phone set)
                </label>
                <Select
                  value={sendCustomerId}
                  onChange={(e) => setSendCustomerId(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">Choose customer...</option>
                  {(customersQuery.data ?? []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.full_name} ({c.mobile_number})
                    </option>
                  ))}
                </Select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Channel
                  </label>
                  <Select
                    value={sendChannel}
                    onChange={(e) => setSendChannel(e.target.value as NotificationChannel)}
                    className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="WHATSAPP">WhatsApp</option>
                    <option value="SMS">SMS</option>
                  </Select>
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Event Type
                  </label>
                  <Select
                    value={sendEventType}
                    onChange={(e) => setSendEventType(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="BOOKING_CONFIRMATION">BOOKING_CONFIRMATION</option>
                    <option value="MEMBERSHIP_EXPIRY_REMINDER">MEMBERSHIP_EXPIRY_REMINDER</option>
                    <option value="PAYMENT_CONFIRMATION">PAYMENT_CONFIRMATION</option>
                    <option value="INVOICE_NOTIFICATION">INVOICE_NOTIFICATION</option>
                  </Select>
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Override Phone (Use 0000000000 to simulate failure)
                </label>
                <input
                  value={sendPhone}
                  onChange={(e) => setSendPhone(e.target.value)}
                  placeholder="9876543210"
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Custom Message (Optional)
                </label>
                <textarea
                  rows={3}
                  value={sendCustomMsg}
                  onChange={(e) => setSendCustomMsg(e.target.value)}
                  placeholder="Leaves template formatting if empty..."
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="flex flex-col-reverse gap-2.5 border-t border-[#E5E7EB] pt-3 sm:flex-row sm:justify-end">
                <button
                  type="button"
                  onClick={() => setSendOpen(false)}
                  className="inline-flex h-10 items-center justify-center rounded-lg border border-[#E5E7EB] px-4 text-sm font-medium text-[#171717] hover:bg-[#F7F8FA]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={sendMutation.isPending}
                  className="inline-flex h-10 items-center justify-center rounded-lg bg-[#E52424] px-4 text-sm font-semibold text-white hover:bg-red-700"
                >
                  Dispatch
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}
    </div>
  );
}
