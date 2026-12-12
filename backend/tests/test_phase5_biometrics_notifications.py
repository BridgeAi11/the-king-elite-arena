from datetime import date, timedelta
import os
import sys

from fastapi import HTTPException
from sqlalchemy import func, inspect, select

from app.core.config import settings
from app.models import (
    AuditLog,
    Biometric,
    BiometricDevice,
    BiometricEvent,
    Notification,
)

# Ensure project root is importable for standalone biometric_bridge package
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from biometric_bridge.bridge import LocalBiometricBridge, MockSDKAdapter  # noqa: E402


def _login(client, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_customer(client, headers: dict, name: str, mobile: str) -> dict:
    res = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"full_name": name, "mobile_number": mobile},
    )
    assert res.status_code == 201
    return res.json()


def test_phase5_schema_rbac_biometric_enroll_verify_and_deactivate(client, db_session) -> None:
    inspector = inspect(db_session.bind)
    tables = set(inspector.get_table_names())
    assert {
        "biometric_devices",
        "biometric_events",
        "notification_templates",
        "notification_settings",
    }.issubset(tables)

    # Confirm no raw fingerprint image column exists
    bio_cols = {c["name"] for c in inspector.get_columns("biometrics")}
    assert "raw_image" not in bio_cols
    assert "template_reference" in bio_cols

    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    cust = _create_customer(client, staff_headers, "Biometric Athlete", "9811100001")

    # Staff/Admin RBAC checks on admin-only biometric endpoints
    assert (
        client.post(
            "/api/v1/biometrics/devices",
            headers=staff_headers,
            json={"device_code": "STAFF-TRY-01", "name": "Blocked"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/biometrics/enroll",
            headers=staff_headers,
            json={
                "customer_id": cust["id"],
                "device_code": "DEV-VIRTUAL-SCANNER-01",
                "finger_label": "RIGHT_INDEX",
                "consent_given": True,
            },
        ).status_code
        == 403
    )

    # Admin enrolls mock biometric identity with explicit consent
    enroll_res = client.post(
        "/api/v1/biometrics/enroll",
        headers=admin_headers,
        json={
            "customer_id": cust["id"],
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "finger_label": "RIGHT_INDEX",
            "consent_given": True,
        },
    )
    assert enroll_res.status_code == 201
    bio = enroll_res.json()
    assert bio["status"] == "ACTIVE"
    assert bio["template_reference"].startswith("MOCK-TPL-")
    assert bio["has_template_hash"] is True
    assert "template_hash" not in bio

    # Staff performs fingerprint verification simulation
    verify_ok = client.post(
        "/api/v1/biometrics/verify",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": bio["template_reference"],
        },
    )
    assert verify_ok.status_code == 200
    assert verify_ok.json()["matched"] is True
    assert verify_ok.json()["verification_result"] == "MATCHED"
    assert verify_ok.json()["customer_id"] == cust["id"]

    # Unknown biometric identity
    verify_unknown = client.post(
        "/api/v1/biometrics/verify",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": "UNKNOWN-FINGER-TOKEN-999",
        },
    )
    assert verify_unknown.status_code == 200
    assert verify_unknown.json()["matched"] is False
    assert verify_unknown.json()["verification_result"] == "UNKNOWN_IDENTITY"

    # Admin deactivates biometric identity -> Staff blocked from deactivating
    assert (
        client.post(
            f"/api/v1/biometrics/identities/{bio['id']}/deactivate",
            headers=staff_headers,
            json={"reason": "Should fail"},
        ).status_code
        == 403
    )
    deact = client.post(
        f"/api/v1/biometrics/identities/{bio['id']}/deactivate",
        headers=admin_headers,
        json={"reason": "Customer requested removal"},
    )
    assert deact.status_code == 200
    assert deact.json()["status"] == "REVOKED"

    # Deactivated template no longer matches
    verify_after = client.post(
        "/api/v1/biometrics/verify",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": bio["template_reference"],
        },
    )
    assert verify_after.json()["matched"] is False
    assert verify_after.json()["verification_result"] == "UNKNOWN_IDENTITY"


def test_biometric_checkin_checkout_duplicates_disconnect_and_manual_fallback(client) -> None:
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    cust = _create_customer(client, staff_headers, "Scanner Player", "9811100002")
    bk = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": cust["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust["id"], "allocated_minutes": 120}],
            "payment": {
                "payment_method": "CASH",
                "amount": 500.00,
                "confirm_cash_collected": True,
            },
        },
    ).json()
    part_id = bk["participants"][0]["id"]

    enroll = client.post(
        "/api/v1/biometrics/enroll",
        headers=admin_headers,
        json={
            "customer_id": cust["id"],
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "finger_label": "RIGHT_THUMB",
            "consent_given": True,
        },
    ).json()

    # Successful biometric check-in via Phase 3 session integration
    ci_res = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": enroll["template_reference"],
            "booking_participant_id": part_id,
            "external_event_id": "EVT-CI-1001",
        },
    )
    assert ci_res.status_code == 201
    session_data = ci_res.json()
    assert session_data["session_status"] == "ACTIVE"

    # Duplicate external_event_id blocked (idempotency)
    dup_evt = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": enroll["template_reference"],
            "booking_participant_id": part_id,
            "external_event_id": "EVT-CI-1001",
        },
    )
    assert dup_evt.status_code == 409

    # Duplicate active check-in even with new external_event_id is rejected
    dup_active = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": enroll["template_reference"],
            "external_event_id": "EVT-CI-1002",
        },
    )
    assert dup_active.status_code == 409

    # Simulate device disconnection
    dev = next(
        d
        for d in client.get("/api/v1/biometrics/devices", headers=admin_headers).json()
        if d["device_code"] == "DEV-VIRTUAL-SCANNER-01"
    )
    client.patch(
        f"/api/v1/biometrics/devices/{dev['id']}",
        headers=admin_headers,
        json={"status": "DISCONNECTED", "last_error_message": "USB cable unplugged"},
    )
    health = client.get(f"/api/v1/biometrics/devices/{dev['id']}/health", headers=staff_headers).json()
    assert health["online"] is False

    # Biometric check-out fails gracefully with 503 + fallback guidance while disconnected
    offline_co = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": enroll["template_reference"],
            "action": "COMPLETE",
        },
    )
    assert offline_co.status_code == 503

    # Manual Check-Out Fallback succeeds & logs MANUAL_FALLBACK event
    fallback_co = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "customer_id": cust["id"],
            "session_id": session_data["id"],
            "action": "COMPLETE",
            "manual_fallback": True,
            "fallback_reason": "Scanner USB unplugged at desk",
            "external_event_id": "EVT-FB-2001",
        },
    )
    assert fallback_co.status_code == 200
    assert fallback_co.json()["session_status"] == "COMPLETED"

    # Duplicate check-out after completion prevented cleanly (404)
    dup_co = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "customer_id": cust["id"],
            "action": "COMPLETE",
            "manual_fallback": True,
            "fallback_reason": "Retry check-out",
            "external_event_id": "EVT-FB-2002",
        },
    )
    assert dup_co.status_code == 404

    events = client.get("/api/v1/biometrics/events", headers=staff_headers).json()
    assert any(e["verification_result"] == "DEVICE_OFFLINE" for e in events)
    assert any(e["event_type"] == "MANUAL_FALLBACK" for e in events)


def test_standalone_local_biometric_bridge_flow_disconnect_and_dedup(client) -> None:
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    pickleball = next(s for s in sports if s["slug"] == "pickleball")
    cust = _create_customer(client, staff_headers, "Bridge Player", "9811100003")

    client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": cust["id"],
            "sport_id": pickleball["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust["id"], "allocated_minutes": 60}],
            "payment": {
                "payment_method": "CASH",
                "amount": 300.00,
                "confirm_cash_collected": True,
            },
        },
    )

    enroll = client.post(
        "/api/v1/biometrics/enroll",
        headers=admin_headers,
        json={
            "customer_id": cust["id"],
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "finger_label": "LEFT_INDEX",
            "consent_given": True,
        },
    ).json()

    # Wire LocalBiometricBridge to in-process ASGI test client via adapter wrapper
    class _BridgeClientShim:
        def post(self, path: str, headers: dict, json: dict):
            return client.post(f"/api/v1{path}", headers=headers, json=json)

    sdk = MockSDKAdapter(device_code="DEV-VIRTUAL-SCANNER-01")
    bridge = LocalBiometricBridge(
        bridge_api_key=settings.BIOMETRIC_BRIDGE_API_KEY,
        sdk=sdk,
        device_code="DEV-VIRTUAL-SCANNER-01",
        http_client=_BridgeClientShim(),  # type: ignore[arg-type]
    )

    # Connect & heartbeat via bridge key auth
    assert bridge.ensure_connected() is True
    scan = sdk.queue_simulated_scan(
        template_reference=enroll["template_reference"],
        action="CHECK_IN",
        external_event_id="BRG-EVT-9001",
    )
    out = bridge.poll_once()
    assert out is not None
    assert out["action"] == "CHECK_IN"
    assert out["session"]["session_status"] == "ACTIVE"

    # Replay same external event -> suppressed locally without duplicate backend call
    dup_out = bridge.process_scan(scan)
    assert dup_out["duplicate_suppressed_locally"] is True

    # Simulate SDK disconnection -> bridge handles error gracefully and reports DISCONNECTED
    sdk.disconnect()
    assert bridge.ensure_connected() is True  # reconnects cleanly
    sdk.disconnect()
    # Force ConnectionError inside poll_scan directly without ensure_connected resetting
    sdk._connected = True

    def _broken_poll():
        raise ConnectionError("Simulated USB power drop")

    sdk.poll_scan = _broken_poll  # type: ignore[method-assign]
    assert bridge.poll_once() is None
    assert len(bridge.error_log) == 1

    # Restore device ONLINE and perform biometric check-out through bridge
    devices = client.get("/api/v1/biometrics/devices", headers=staff_headers).json()
    dev = next(d for d in devices if d["device_code"] == "DEV-VIRTUAL-SCANNER-01")
    assert dev["status"] == "DISCONNECTED"

    bridge.send_heartbeat(status_value="ONLINE")
    sdk2 = MockSDKAdapter(device_code="DEV-VIRTUAL-SCANNER-01")
    sdk2.connect()
    bridge2 = LocalBiometricBridge(
        bridge_api_key=settings.BIOMETRIC_BRIDGE_API_KEY,
        sdk=sdk2,
        device_code="DEV-VIRTUAL-SCANNER-01",
        http_client=_BridgeClientShim(),  # type: ignore[arg-type]
    )
    sdk2.queue_simulated_scan(
        template_reference=enroll["template_reference"],
        action="CHECK_OUT",
        external_event_id="BRG-EVT-9002",
    )
    co_out = bridge2.poll_once()
    assert co_out is not None
    assert co_out["action"] == "CHECK_OUT"
    assert co_out["session"]["session_status"] == "COMPLETED"


def test_notifications_booking_membership_payment_idempotency_retry_and_rbac(
    client, db_session
) -> None:
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    # RBAC checks: Staff cannot update settings, templates, or run-reminders batch
    assert (
        client.put(
            "/api/v1/notifications/settings",
            headers=staff_headers,
            json={"sms_enabled": False},
        ).status_code
        == 403
    )
    assert (
        client.post("/api/v1/notifications/run-reminders", headers=staff_headers).status_code == 403
    )
    templates = client.get("/api/v1/notifications/templates", headers=admin_headers).json()
    assert len(templates) >= 14
    assert (
        client.patch(
            f"/api/v1/notifications/templates/{templates[0]['id']}",
            headers=staff_headers,
            json={"name": "Blocked"},
        ).status_code
        == 403
    )

    sports = client.get("/api/v1/sports", headers=admin_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")
    cust = _create_customer(client, staff_headers, "Notify Customer", "9822200001")

    # 1. Booking confirmation & cancellation notifications
    bk = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": cust["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust["id"], "allocated_minutes": 60}],
            "payment": {
                "payment_method": "CASH",
                "amount": 250.00,
                "confirm_cash_collected": True,
            },
        },
    ).json()

    logs_after_bk = client.get(
        "/api/v1/notifications/logs",
        headers=staff_headers,
        params={"customer_id": cust["id"]},
    ).json()
    assert any(l["event_type"] == "BOOKING_CONFIRMATION" and l["status"] == "SENT" for l in logs_after_bk)

    client.post(
        f"/api/v1/bookings/{bk['id']}/cancel",
        headers=staff_headers,
        json={"reason": "Weather"},
    )
    logs_after_cancel = client.get(
        "/api/v1/notifications/logs",
        headers=staff_headers,
        params={"customer_id": cust["id"]},
    ).json()
    assert any(l["event_type"] == "BOOKING_CANCELLATION" and l["status"] == "SENT" for l in logs_after_cancel)

    # 2. Membership purchase + expiry/low-balance reminders + idempotency
    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Expiring 1H Pack",
            "sport_id": badminton["id"],
            "price": 200,
            "validity_days": 2,
            "included_minutes": 60,
            "additional_hour_rate": 150,
            "is_active": True,
        },
    ).json()

    ms = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "plan_id": plan["id"],
            "start_date": date.today().isoformat(),
            "collect_payment": True,
            "payment_method": "CASH",
            "upi_verified": True,
        },
    ).json()
    assert ms["status"] == "ACTIVE"

    rem_run_1 = client.post("/api/v1/notifications/run-reminders", headers=admin_headers).json()
    assert rem_run_1["expiry_reminders_sent"] >= 2  # SMS + WhatsApp
    assert rem_run_1["low_balance_alerts_sent"] >= 2

    # Second run must skip duplicates (idempotency)
    rem_run_2 = client.post("/api/v1/notifications/run-reminders", headers=admin_headers).json()
    assert rem_run_2["expiry_reminders_sent"] == 0
    assert rem_run_2["low_balance_alerts_sent"] == 0
    assert rem_run_2["skipped_duplicates"] >= 2

    # 3. Payment & Invoice notifications + explicit idempotency key deduplication
    pay = client.post(
        "/api/v1/payments",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "booking_id": bk["id"],
            "amount": 100,
            "payment_method": "CASH",
        },
    )
    # (bk was cancelled so payment on cancelled booking returns 400; do direct payment)
    direct_pay = client.post(
        "/api/v1/payments",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "amount": 150,
            "payment_method": "CASH",
        },
    )
    assert direct_pay.status_code == 201
    pay_logs = client.get(
        "/api/v1/notifications/logs",
        headers=staff_headers,
        params={"customer_id": cust["id"], "event_type": "PAYMENT_CONFIRMATION"},
    ).json()
    # 2 from booking-creation CASH payment (SMS+WhatsApp) + 2 from direct_pay (SMS+WhatsApp)
    direct_pay_logs = [log for log in pay_logs if log["booking_id"] is None]
    assert len(direct_pay_logs) == 2
    assert len(pay_logs) == 4

    # Explicit idempotency on manual /notifications/send
    manual_1 = client.post(
        "/api/v1/notifications/send",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "channel": "SMS",
            "event_type": "PAYMENT_CONFIRMATION",
            "variables": {"payment_amount": "150", "payment_method": "CASH", "receipt_number": "R1"},
            "idempotency_key": "NOTIF-IDEMP-01",
        },
    )
    manual_2 = client.post(
        "/api/v1/notifications/send",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "channel": "SMS",
            "event_type": "PAYMENT_CONFIRMATION",
            "variables": {"payment_amount": "150", "payment_method": "CASH", "receipt_number": "R1"},
            "idempotency_key": "NOTIF-IDEMP-01",
        },
    )
    assert manual_1.status_code == 201
    assert manual_2.status_code == 201
    assert manual_1.json()["id"] == manual_2.json()["id"]

    # 4. Simulated delivery failure + Retry recovery
    failed_send = client.post(
        "/api/v1/notifications/send",
        headers=staff_headers,
        json={
            "channel": "SMS",
            "event_type": "PAYMENT_CONFIRMATION",
            "recipient_phone": "0000000000",
            "custom_message": "Hi Test, simulated failure test",
        },
    )
    assert failed_send.status_code == 201
    failed_log = failed_send.json()
    assert failed_log["status"] == "FAILED"

    retry_res = client.post(
        f"/api/v1/notifications/{failed_log['id']}/retry",
        headers=staff_headers,
        json={"override_phone": "9822200099"},
    )
    assert retry_res.status_code == 200
    retried = retry_res.json()
    assert retried["status"] == "SENT"
    assert retried["retry_count"] == 1
    assert retried["recipient_phone"] == "9822200099"
    assert (
        db_session.scalar(
            select(func.count(AuditLog.id)).where(AuditLog.action == "NOTIFICATION_RETRIED")
        )
        >= 1
    )
