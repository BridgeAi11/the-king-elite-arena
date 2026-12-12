import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  Cpu,
  Fingerprint,
  History,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  UserPlus,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { biometricService } from "../../services/biometricService";
import { customerService } from "../../services/customerService";
import { useToast } from "../../context/ToastContext";
import { extractApiError, formatDateTime } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import type { BiometricDevice, DeviceStatus } from "../../types/phase5";
import { Select } from "../../components/ui/Select";

const DEVICE_TONE: Record<string, "success" | "danger" | "amber" | "slate"> = {
  ONLINE: "success",
  OFFLINE: "danger",
  DISCONNECTED: "danger",
  MAINTENANCE: "amber",
  INACTIVE: "slate",
};

const RESULT_TONE: Record<string, "success" | "danger" | "amber" | "indigo" | "slate"> = {
  MATCHED: "success",
  SUCCESS: "success",
  UNKNOWN_IDENTITY: "amber",
  DEVICE_OFFLINE: "danger",
  DUPLICATE_EVENT: "indigo",
  REJECTED: "danger",
  ERROR: "danger",
};

export function BiometricsAdminPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<"devices" | "enrollment" | "events">("devices");
  const [identitySearch, setIdentitySearch] = useState("");
  const [identityStatusFilter, setIdentityStatusFilter] = useState("");
  const [eventSearch, setEventSearch] = useState("");
  const [eventTypeFilter, setEventTypeFilter] = useState("");
  const [eventResultFilter, setEventResultFilter] = useState("");
  const [eventPage, setEventPage] = useState(0);

  // Device Registration Modal
  const [deviceModalOpen, setDeviceModalOpen] = useState(false);
  const [deviceCode, setDeviceCode] = useState("");
  const [deviceName, setDeviceName] = useState("");
  const [providerName, setProviderName] = useState("mock");
  const [bridgeUrl, setBridgeUrl] = useState("http://localhost:8090");
  const [locationLabel, setLocationLabel] = useState("");

  // Enrollment Modal
  const [enrollOpen, setEnrollOpen] = useState(false);
  const [enrollCustomerId, setEnrollCustomerId] = useState("");
  const [enrollDeviceCode, setEnrollDeviceCode] = useState("DEV-VIRTUAL-SCANNER-01");
  const [fingerLabel, setFingerLabel] = useState<
   "RIGHT_THUMB" | "RIGHT_INDEX" | "LEFT_THUMB" | "LEFT_INDEX" | "OTHER"
  >("RIGHT_INDEX");
  const [consentGiven, setConsentGiven] = useState(false);
  const [simulatedTemplateRef, setSimulatedTemplateRef] = useState("");

  const devicesQuery = useQuery({
    queryKey: ["biometric-devices"],
    queryFn: () => biometricService.listDevices(false),
  });

  const identitiesQuery = useQuery({
    queryKey: ["biometric-identities", identitySearch, identityStatusFilter],
    queryFn: () =>
      biometricService.listIdentities({
        search: identitySearch.trim() || undefined,
        status: (identityStatusFilter as "ACTIVE" | "REVOKED") || undefined,
      }),
    enabled: tab === "enrollment" || enrollOpen,
  });

  const eventsQuery = useQuery({
    queryKey: ["biometric-events", eventSearch, eventTypeFilter, eventResultFilter, eventPage],
    queryFn: () =>
      biometricService.listEvents({
        search: eventSearch.trim() || undefined,
        event_type: eventTypeFilter || undefined,
        verification_result: eventResultFilter || undefined,
        limit: 20,
        offset: eventPage * 20,
      }),
    enabled: tab === "events",
  });

  const customersQuery = useQuery({
    queryKey: ["customers", "biometric-enroll"],
    queryFn: () => customerService.listCustomers({ status: "ACTIVE" }),
    enabled: enrollOpen,
  });

  const refreshAll = () => {
    queryClient.invalidateQueries({ queryKey: ["biometric-devices"] });
    queryClient.invalidateQueries({ queryKey: ["biometric-identities"] });
    queryClient.invalidateQueries({ queryKey: ["biometric-events"] });
  };

  const registerDeviceMutation = useMutation({
    mutationFn: biometricService.registerDevice,
    onSuccess: (dev) => {
      refreshAll();
      showToast(`Registered device ${dev.device_code}.`, "success");
      setDeviceModalOpen(false);
    },
    onError: (err) => showToast(extractApiError(err, "Device registration failed."), "error"),
  });

  const toggleStatusMutation = useMutation({
    mutationFn: ({ device, nextStatus }: { device: BiometricDevice; nextStatus: DeviceStatus }) =>
      biometricService.updateDevice(device.id, { status: nextStatus }),
    onSuccess: (dev) => {
      refreshAll();
      showToast(`Device ${dev.device_code} marked ${dev.status}.`, "success");
    },
    onError: (err) => showToast(extractApiError(err, "Failed to update device status."), "error"),
  });

  const healthMutation = useMutation({
    mutationFn: biometricService.checkDeviceHealth,
    onSuccess: (res) => {
      refreshAll();
      showToast(
        `${res.device_code}: ${res.online ? "ONLINE" : `OFFLINE (${res.error_message || res.status})`}`,
        res.online ? "success" : "error"
      );
    },
    onError: (err) => showToast(extractApiError(err, "Health check failed."), "error"),
  });

  const enrollMutation = useMutation({
    mutationFn: biometricService.enrollIdentity,
    onSuccess: (idRec) => {
      refreshAll();
      showToast(
        `Enrolled ${idRec.customer_name} (${idRec.finger_label}) -> ${idRec.template_reference}`,
       "success"
      );
      setEnrollOpen(false);
    },
    onError: (err) => showToast(extractApiError(err, "Biometric enrollment failed."), "error"),
  });

  const deactivateMutation = useMutation({
    mutationFn: ({ id }: { id: string }) =>
      biometricService.deactivateIdentity(id, "Deactivated from Admin Biometric Console"),
    onSuccess: () => {
      refreshAll();
      showToast("Biometric identity deactivated.", "success");
    },
    onError: (err) => showToast(extractApiError(err, "Failed to deactivate identity."), "error"),
  });

  const devices = devicesQuery.data ?? [];
  const identities = identitiesQuery.data ?? [];
  const events = eventsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-[#171717]">Biometric Integration &amp; Devices</h2>
          <p className="text-sm text-zinc-500">
            Vendor-agnostic provider architecture, local device bridge monitoring, template
            enrollment, and audit events.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={refreshAll}
            className="inline-flex items-center gap-2 rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
          <button
            type="button"
            onClick={() => {
              setDeviceCode("");
              setDeviceName("");
              setProviderName("mock");
              setBridgeUrl("http://localhost:8090");
              setLocationLabel("");
              setDeviceModalOpen(true);
            }}
            className="inline-flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2 text-sm font-semibold text-red-700 hover:bg-red-100"
          >
            <Plus className="h-4 w-4" />
            Register Device
          </button>
          <button
            type="button"
            onClick={() => {
              setEnrollCustomerId("");
              setEnrollDeviceCode(devices[0]?.device_code ?? "DEV-VIRTUAL-SCANNER-01");
              setFingerLabel("RIGHT_INDEX");
              setConsentGiven(false);
              setSimulatedTemplateRef("");
              setEnrollOpen(true);
            }}
            className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700"
          >
            <UserPlus className="h-4 w-4" />
            Enroll Customer
          </button>
        </div>
      </div>

      {/* Security & Privacy Notice */}
      <div className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50/70 px-4 py-3 text-xs text-emerald-900">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
        <div>
          <span className="font-semibold">Template-Only Security Model:</span> Raw fingerprint images
          are never captured or stored. Only vendor-agnostic template references, salted SHA-256
          hashes, explicit customer consent, and device bridge events are recorded.
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 overflow-x-auto border-b border-[#E5E7EB] pb-1 no-scrollbar">
        {[
          { key: "devices", label: "Biometric Devices", icon: Cpu },
          { key: "enrollment", label: "Customer Enrollment", icon: Fingerprint },
          { key: "events", label: "Biometric Event History", icon: History },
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

      {/* TAB 1: DEVICES */}
      {tab === "devices" ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {devicesQuery.isLoading ? (
            <div className="col-span-full rounded-xl border border-[#E5E7EB] bg-white p-8 text-center text-sm text-zinc-500">
              Loading biometric devices...
            </div>
          ) : devices.length === 0 ? (
            <div className="col-span-full rounded-xl border border-dashed border-[#E5E7EB] bg-white p-10 text-center text-sm text-zinc-500">
              No biometric devices registered yet.
            </div>
          ) : (
            devices.map((dev) => (
              <div
                key={dev.id}
                className="rounded-xl border border-[#E5E7EB] bg-white p-5 shadow-sm"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div
                      className={`rounded-xl p-2.5 ${
                        dev.status === "ONLINE"
                          ? "bg-emerald-50 text-emerald-600"
                          : "bg-rose-50 text-rose-600"
                      }`}
                    >
                      {dev.status === "ONLINE" ? (
                        <Wifi className="h-5 w-5" />
                      ) : (
                        <WifiOff className="h-5 w-5" />
                      )}
                    </div>
                    <div>
                      <h3 className="text-sm font-bold text-[#171717]">{dev.name}</h3>
                      <p className="font-mono text-xs text-zinc-500">{dev.device_code}</p>
                    </div>
                  </div>
                  <StatusBadge label={dev.status} tone={DEVICE_TONE[dev.status] ?? "slate"} />
                </div>

                <div className="mt-4 grid grid-cols-2 gap-2 text-xs text-[#525252]">
                  <div>
                    <span className="font-semibold text-zinc-500">Provider:</span>{" "}
                    <span className="uppercase">{dev.provider_name}</span>
                  </div>
                  <div>
                    <span className="font-semibold text-zinc-500">Location:</span>{" "}
                    {dev.location_label || "Unassigned"}
                  </div>
                  <div className="col-span-2">
                    <span className="font-semibold text-zinc-500">Last Heartbeat:</span>{" "}
                    {formatDateTime(dev.last_heartbeat_at)}
                  </div>
                  {dev.last_error_message ? (
                    <div className="col-span-2 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-rose-700">
                      {dev.last_error_message}
                    </div>
                  ) : null}
                </div>

                <div className="mt-4 flex flex-wrap justify-end gap-2 border-t border-zinc-100 pt-3">
                  <button
                    type="button"
                    onClick={() => healthMutation.mutate(dev.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-zinc-300 px-3 py-1.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
                  >
                    <Activity className="h-3.5 w-3.5" />
                    Check Health
                  </button>
                  {dev.status === "ONLINE" ? (
                    <button
                      type="button"
                      onClick={() =>
                        toggleStatusMutation.mutate({ device: dev, nextStatus: "DISCONNECTED" })
                      }
                      className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                    >
                      Simulate Disconnect
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() =>
                        toggleStatusMutation.mutate({ device: dev, nextStatus: "ONLINE" })
                      }
                      className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                    >
                      Mark Online
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      ) : null}

      {/* TAB 2: ENROLLMENT */}
      {tab === "enrollment" ? (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm sm:grid-cols-3">
            <div className="relative sm:col-span-2">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
              <input
                type="text"
                value={identitySearch}
                onChange={(e) => setIdentitySearch(e.target.value)}
                placeholder="Search customer, template ref, or device..."
                className="w-full rounded-xl border border-zinc-300 py-2 pl-9 pr-3 text-sm"
              />
            </div>
            <Select
              value={identityStatusFilter}
              onChange={(e) => setIdentityStatusFilter(e.target.value)}
              className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All Statuses</option>
              <option value="ACTIVE">ACTIVE</option>
              <option value="REVOKED">REVOKED</option>
            </Select>
          </div>

          <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
            {identitiesQuery.isLoading ? (
              <div className="p-8 text-center text-sm text-zinc-500">Loading identities...</div>
            ) : identities.length === 0 ? (
              <div className="p-10 text-center text-sm text-zinc-500">
                No biometric identities found. Click &ldquo;Enroll Customer&rdquo; to register a
                customer template.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
                  <thead className="bg-zinc-50 text-xs font-semibold uppercase text-zinc-500">
                    <tr>
                      <th className="px-4 py-3">Customer</th>
                      <th className="px-4 py-3">Finger &amp; Device</th>
                      <th className="px-4 py-3">Template Reference</th>
                      <th className="px-4 py-3">Consent</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {identities.map((rec) => (
                      <tr key={rec.id} className="hover:bg-zinc-50/70">
                        <td className="px-4 py-3">
                          <p className="font-semibold text-[#171717]">{rec.customer_name}</p>
                          <p className="text-xs text-zinc-500">
                            {rec.customer_code} &middot; {rec.mobile_number}
                          </p>
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <p className="font-semibold text-zinc-800">{rec.finger_label || "—"}</p>
                          <p className="font-mono text-zinc-500">
                            {rec.device_id || "—"} ({rec.provider_name})
                          </p>
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-zinc-700">
                          {rec.template_reference}
                        </td>
                        <td className="px-4 py-3 text-xs text-[#525252]">
                          {rec.consent_given ? "Consented" : "Missing"} ({rec.consent_type})
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge
                            label={rec.status}
                            tone={rec.status === "ACTIVE" ? "success" : "danger"}
                          />
                        </td>
                        <td className="px-4 py-3 text-right">
                          {rec.status === "ACTIVE" ? (
                            <button
                              type="button"
                              onClick={() => {
                                if (
                                  window.confirm(
                                    `Deactivate biometric template for ${rec.customer_name}?`
                                  )
                                ) {
                                  deactivateMutation.mutate({ id: rec.id });
                                }
                              }}
                              className="rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                            >
                              Deactivate
                            </button>
                          ) : (
                            <span className="text-xs text-zinc-400">
                              Revoked {formatDateTime(rec.revoked_at)}
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      ) : null}

      {/* TAB 3: EVENTS */}
      {tab === "events" ? (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm sm:grid-cols-4">
            <div className="relative sm:col-span-2">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
              <input
                type="text"
                value={eventSearch}
                onChange={(e) => {
                  setEventSearch(e.target.value);
                  setEventPage(0);
                }}
                placeholder="Search device, customer, template ref, external event ID..."
                className="w-full rounded-xl border border-zinc-300 py-2 pl-9 pr-3 text-sm"
              />
            </div>
            <Select
              value={eventTypeFilter}
              onChange={(e) => {
                setEventTypeFilter(e.target.value);
                setEventPage(0);
              }}
              className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All Event Types</option>
              <option value="ENROLL">ENROLL</option>
              <option value="VERIFY">VERIFY</option>
              <option value="CHECK_IN">CHECK_IN</option>
              <option value="CHECK_OUT">CHECK_OUT</option>
              <option value="MANUAL_FALLBACK">MANUAL_FALLBACK</option>
              <option value="DEVICE_HEARTBEAT">DEVICE_HEARTBEAT</option>
              <option value="DEVICE_ERROR">DEVICE_ERROR</option>
            </Select>
            <Select
              value={eventResultFilter}
              onChange={(e) => {
                setEventResultFilter(e.target.value);
                setEventPage(0);
              }}
              className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All Results</option>
              <option value="MATCHED">MATCHED</option>
              <option value="SUCCESS">SUCCESS</option>
              <option value="UNKNOWN_IDENTITY">UNKNOWN_IDENTITY</option>
              <option value="DEVICE_OFFLINE">DEVICE_OFFLINE</option>
              <option value="REJECTED">REJECTED</option>
            </Select>
          </div>

          <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
            {eventsQuery.isLoading ? (
              <div className="p-8 text-center text-sm text-zinc-500">Loading events...</div>
            ) : events.length === 0 ? (
              <div className="p-10 text-center text-sm text-zinc-500">
                No biometric events match your filter criteria.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
                  <thead className="bg-zinc-50 text-xs font-semibold uppercase text-zinc-500">
                    <tr>
                      <th className="px-4 py-3">Timestamp</th>
                      <th className="px-4 py-3">Device &amp; Type</th>
                      <th className="px-4 py-3">Customer / Template</th>
                      <th className="px-4 py-3">Result</th>
                      <th className="px-4 py-3">Action / Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {events.map((ev) => (
                      <tr key={ev.id} className="hover:bg-zinc-50/70">
                        <td className="px-4 py-3 text-xs text-[#525252]">
                          {formatDateTime(ev.event_timestamp)}
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <p className="font-mono font-semibold text-[#171717]">
                            {ev.device_code || "—"}
                          </p>
                          <p className="text-zinc-500">{ev.event_type}</p>
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <p className="font-semibold text-[#171717]">
                            {ev.customer_name || "Unmatched / System"}
                          </p>
                          <p className="font-mono text-zinc-500">
                            {ev.template_reference || "—"}
                          </p>
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge
                            label={ev.verification_result}
                            tone={RESULT_TONE[ev.verification_result] ?? "slate"}
                          />
                        </td>
                        <td className="px-4 py-3 text-xs text-[#525252]">
                          <p>{ev.processed_action || "—"}</p>
                          {ev.error_message ? (
                            <p className="text-rose-600">{ev.error_message}</p>
                          ) : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="flex items-center justify-between border-t border-[#E5E7EB] px-4 py-3 text-xs text-zinc-500">
              <span>Page {eventPage + 1}</span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={eventPage === 0}
                  onClick={() => setEventPage((p) => Math.max(0, p - 1))}
                  className="rounded-lg border border-zinc-300 px-3 py-1 disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={events.length < 20}
                  onClick={() => setEventPage((p) => p + 1)}
                  className="rounded-lg border border-zinc-300 px-3 py-1 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          </div>
        </div>
      ) : null}

      {/* Register Device Modal */}
      {deviceModalOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3">
              <h3 className="text-base font-bold text-[#171717]">Register Biometric Device</h3>
              <button
                type="button"
                onClick={() => setDeviceModalOpen(false)}
                className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                registerDeviceMutation.mutate({
                  device_code: deviceCode.trim(),
                  name: deviceName.trim(),
                  provider_name: providerName,
                  bridge_url: bridgeUrl.trim() || undefined,
                  location_label: locationLabel.trim() || undefined,
                  status: "ONLINE",
                });
              }}
              className="space-y-3"
            >
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Device Code *
                </label>
                <input
                  required
                  value={deviceCode}
                  onChange={(e) => setDeviceCode(e.target.value)}
                  placeholder="BIO-GATE-02"
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 font-mono text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Device Name *
                </label>
                <input
                  required
                  value={deviceName}
                  onChange={(e) => setDeviceName(e.target.value)}
                  placeholder="Badminton Court Entry Scanner"
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Provider
                  </label>
                  <Select
                    value={providerName}
                    onChange={(e) => setProviderName(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="mock">Mock Provider (Dev)</option>
                    <option value="local_bridge">Local Device Bridge</option>
                  </Select>
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Location
                  </label>
                  <input
                    value={locationLabel}
                    onChange={(e) => setLocationLabel(e.target.value)}
                    placeholder="Main Reception"
                    className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>
              {providerName === "local_bridge" ? (
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Bridge URL
                  </label>
                  <input
                    value={bridgeUrl}
                    onChange={(e) => setBridgeUrl(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                  />
                </div>
              ) : null}
              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setDeviceModalOpen(false)}
                  className="rounded-xl border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={registerDeviceMutation.isPending}
                  className="rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
                >
                  Register
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}

      {/* Enroll Customer Modal */}
      {enrollOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3">
              <h3 className="text-base font-bold text-[#171717]">Enroll Customer Biometric</h3>
              <button
                type="button"
                onClick={() => setEnrollOpen(false)}
                className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!consentGiven) {
                  showToast("Customer consent is mandatory before biometric enrollment.", "error");
                  return;
                }
                enrollMutation.mutate({
                  customer_id: enrollCustomerId,
                  device_code: enrollDeviceCode,
                  finger_label: fingerLabel,
                  consent_given: consentGiven,
                  simulated_template_ref: simulatedTemplateRef.trim() || undefined,
                });
              }}
              className="space-y-3"
            >
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Customer *
                </label>
                <Select
                  required
                  value={enrollCustomerId}
                  onChange={(e) => setEnrollCustomerId(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">Select active customer...</option>
                  {(customersQuery.data ?? []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.full_name} ({c.customer_code} &middot; {c.mobile_number})
                    </option>
                  ))}
                </Select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Scanner Device *
                  </label>
                  <Select
                    value={enrollDeviceCode}
                    onChange={(e) => setEnrollDeviceCode(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                  >
                    {devices.map((d) => (
                      <option key={d.id} value={d.device_code}>
                        {d.device_code} ({d.status})
                      </option>
                    ))}
                  </Select>
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Finger Label
                  </label>
                  <Select
                    value={fingerLabel}
                    onChange={(e) => setFingerLabel(e.target.value as typeof fingerLabel)}
                    className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="RIGHT_INDEX">Right Index</option>
                    <option value="RIGHT_THUMB">Right Thumb</option>
                    <option value="LEFT_INDEX">Left Index</option>
                    <option value="LEFT_THUMB">Left Thumb</option>
                    <option value="OTHER">Other</option>
                  </Select>
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Custom Mock Template Ref (Optional)
                </label>
                <input
                  value={simulatedTemplateRef}
                  onChange={(e) => setSimulatedTemplateRef(e.target.value)}
                  placeholder="Auto-generated secure mock reference if blank"
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 font-mono text-xs"
                />
              </div>
              <label className="flex cursor-pointer items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <input
                  type="checkbox"
                  checked={consentGiven}
                  onChange={(e) => setConsentGiven(e.target.checked)}
                  className="mt-0.5 h-4 w-4 rounded border-amber-300 text-[#E52424]"
                />
                <span>
                  <AlertTriangle className="mr-1 inline h-3.5 w-3.5 text-amber-700" />
                  Customer has explicitly consented to secure template reference enrollment (no raw
                  images stored).
                </span>
              </label>

              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setEnrollOpen(false)}
                  className="rounded-xl border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={enrollMutation.isPending}
                  className="rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
                >
                  {enrollMutation.isPending ? "Enrolling..." : "Enroll Identity"}
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}
    </div>
  );
}
