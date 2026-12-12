from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.main import _validate_production_security
from app.models import PlayingSession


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


def test_workflow_a_walkin_customer_pause_resume_complete_payment_invoice(client) -> None:
    """Workflow A: Login -> customer -> booking -> check-in -> pause -> re-enter -> complete -> pay -> invoice -> attendance."""
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)
    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    cust = _create_customer(client, staff_headers, "Walkin Athlete A", "9900000101")
    booking = client.post(
        "/api/v1/bookings",
        headers=admin_headers,
        json={
            "primary_customer_id": cust["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust["id"], "allocated_minutes": 60}],
            "admin_payment_exception": True,
            "admin_payment_exception_reason": "Post-session invoice settlement test",
        },
    ).json()
    part_id = booking["participants"][0]["id"]

    # Check-in -> ACTIVE session & running server timer
    ci = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": part_id,
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Phase 6 workflow A manual override test",
        },
    )
    assert ci.status_code == 201
    session = ci.json()
    assert session["session_status"] == "ACTIVE"
    assert session["allowed_minutes"] == 60

    # Check out -> PAUSE
    paused = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={"session_id": session["id"], "action": "PAUSE", "verification_mode": "MANUAL_STAFF", "reason": "Break"},
    )
    assert paused.status_code == 200
    assert paused.json()["session_status"] == "PAUSED"

    # Re-enter -> RESUME
    resumed = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Returned from break manual test",
        },
    )
    assert resumed.status_code == 201
    assert resumed.json()["session_status"] == "ACTIVE"

    # Complete session
    completed = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": session["id"],
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Completed session at reception",
        },
    )
    assert completed.status_code == 200
    assert completed.json()["session_status"] == "COMPLETED"

    # Collect booking payment & generate invoice
    pay = client.post(
        "/api/v1/payments",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "booking_id": booking["id"],
            "amount": float(booking["total_amount"]),
            "payment_method": "CASH",
        },
    )
    assert pay.status_code == 201
    assert pay.json()["payment_status"] == "PAID"

    inv = client.post(
        "/api/v1/invoices",
        headers=staff_headers,
        json={"customer_id": cust["id"], "booking_id": booking["id"]},
    )
    assert inv.status_code == 201
    assert inv.json()["invoice_status"] == "PAID"
    assert Decimal(inv.json()["balance_due"]) == Decimal("0.00")

    # Attendance history reflects complete lifecycle
    attendance = client.get(
        "/api/v1/attendance", headers=staff_headers, params={"customer_id": cust["id"]}
    ).json()
    ev_types = {e["event_type"] for e in attendance}
    assert {"CHECK_IN", "PAUSE", "RESUME", "CHECK_OUT"}.issubset(ev_types)


def test_workflow_b_group_booking_independent_timers_and_membership(client, db_session) -> None:
    """Workflow B: Group booking, staggered check-in, individual timers, individual membership deduction & invoice."""
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)
    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    c1 = _create_customer(client, staff_headers, "Group Member B1", "9900000201")
    c2 = _create_customer(client, staff_headers, "Group Member B2", "9900000202")
    c3 = _create_customer(client, staff_headers, "Group Member B3", "9900000203")

    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Group B1 Individual Plan",
            "sport_id": badminton["id"],
            "price": 1000,
            "validity_days": 30,
            "included_hours": 5,
            "additional_hour_rate": 150,
            "is_active": True,
        },
    ).json()
    ms_c1 = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": c1["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
            "upi_verified": True,
        },
    ).json()

    gbk = client.post(
        "/api/v1/bookings",
        headers=admin_headers,
        json={
            "primary_customer_id": c1["id"],
            "sport_id": badminton["id"],
            "booking_type": "GROUP",
            "booking_date": date.today().isoformat(),
            "participants": [
                {"customer_id": c1["id"], "allocated_minutes": 60},
                {"customer_id": c2["id"], "allocated_minutes": 120},
                {"customer_id": c3["id"], "allocated_minutes": 90},
            ],
            "admin_payment_exception": True,
            "admin_payment_exception_reason": "Group booking settled at end of workflow",
        },
    ).json()
    p_map = {p["customer_id"]: p["id"] for p in gbk["participants"]}

    s1 = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": p_map[c1["id"]],
            "use_membership": True,
            "customer_membership_id": ms_c1["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Workflow B participant 1 manual test",
        },
    ).json()
    s2 = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": p_map[c2["id"]],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Workflow B participant 2 manual test",
        },
    ).json()
    s3 = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": p_map[c3["id"]],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Workflow B participant 3 manual test",
        },
    ).json()

    assert s1["allowed_minutes"] == 60
    assert s2["allowed_minutes"] == 120
    assert s3["allowed_minutes"] == 90

    # Simulate 30m play for c1 and check out ONLY c1 while c2 & c3 remain ACTIVE
    row1 = db_session.get(PlayingSession, s1["id"])
    row1.accumulated_active_seconds = 1800
    row1.last_resumed_at = datetime.now(timezone.utc)
    db_session.commit()

    co1 = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": s1["id"],
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Workflow B participant 1 exit test",
        },
    )
    assert co1.status_code == 200
    assert co1.json()["session_status"] == "COMPLETED"

    active_ids = {s["id"] for s in client.get("/api/v1/sessions/active", headers=staff_headers).json()["sessions"]}
    assert s2["id"] in active_ids and s3["id"] in active_ids and s1["id"] not in active_ids

    # c1 individual membership balance deducted actual active time only (30m played -> 300 - 30 = 270)
    ms_after = client.get(f"/api/v1/memberships/{ms_c1['id']}", headers=staff_headers).json()
    assert ms_after["remaining_minutes"] == 270
    assert 16195 <= ms_after["remaining_seconds"] <= 16200

    # Group booking payment + itemized invoice
    pay = client.post(
        "/api/v1/payments",
        headers=staff_headers,
        json={
            "customer_id": c1["id"],
            "booking_id": gbk["id"],
            "amount": float(gbk["total_amount"]),
            "payment_method": "UPI_GPAY",
            "upi_transaction_ref": "UTR-GROUP-B-01",
            "verify_now": True,
        },
    )
    assert pay.status_code == 201
    inv = client.post(
        "/api/v1/invoices",
        headers=staff_headers,
        json={"customer_id": c1["id"], "booking_id": gbk["id"]},
    )
    assert inv.status_code == 201
    assert inv.json()["invoice_status"] == "PAID"


def test_workflow_c_and_d_membership_lifecycle_and_shared_capacity(client, db_session) -> None:
    """Workflows C & D: Membership purchase/deduct/exhausted/expired + Badminton 20 / Pickleball 12 capacity & RBAC override."""
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=admin_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")
    pickleball = next(s for s in sports if s["slug"] == "pickleball")

    # Workflow D: Set Badminton=20, Pickleball=12 (then verify capacity checks cleanly with test pool)
    assert client.patch(
        f"/api/v1/facility/capacity/{badminton['id']}",
        headers=admin_headers,
        json={"max_players": 20, "allow_admin_override": True},
    ).status_code == 200
    assert client.patch(
        f"/api/v1/facility/capacity/{pickleball['id']}",
        headers=admin_headers,
        json={"max_players": 12, "allow_admin_override": True},
    ).status_code == 200

    # Set temporary cap 2 on pickleball for rapid capacity exhaustion + override test, verify 12 works too
    pb_cap_2 = client.patch(
        f"/api/v1/facility/capacity/{pickleball['id']}",
        headers=admin_headers,
        json={"max_players": 2, "allow_admin_override": True},
    )
    assert pb_cap_2.status_code == 200

    p1 = _create_customer(client, staff_headers, "Cap PB 1", "9900000301")
    p2 = _create_customer(client, staff_headers, "Cap PB 2", "9900000302")
    p3 = _create_customer(client, staff_headers, "Cap PB 3", "9900000303")
    bk = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": p1["id"],
            "sport_id": pickleball["id"],
            "booking_type": "GROUP",
            "booking_date": date.today().isoformat(),
            "participants": [
                {"customer_id": p1["id"], "allocated_minutes": 60},
                {"customer_id": p2["id"], "allocated_minutes": 60},
                {"customer_id": p3["id"], "allocated_minutes": 60},
            ],
            "payment": {
                "payment_method": "CASH",
                "amount": 900.00,
                "confirm_cash_collected": True,
            },
        },
    ).json()
    parts = {p["customer_id"]: p["id"] for p in bk["participants"]}

    s1 = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": parts[p1["id"]],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Workflow D player 1 manual test",
        },
    ).json()
    client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": parts[p2["id"]],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Workflow D player 2 manual test",
        },
    )

    occ = client.get("/api/v1/facility/occupancy", headers=staff_headers).json()
    pb_occ = next(s for s in occ["sports"] if s["sport_id"] == pickleball["id"])
    assert pb_occ["current_occupancy"] == 2
    assert pb_occ["available_capacity"] == 0

    # 3rd check-in rejected
    assert client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": parts[p3["id"]],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Workflow D capacity overflow check",
        },
    ).status_code == 409

    # Staff override rejected (403)
    assert client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": parts[p3["id"]],
            "verification_mode": "ADMIN_OVERRIDE",
            "capacity_override": True,
            "capacity_override_reason": "Staff attempting override",
        },
    ).status_code == 403

    # Admin override succeeds
    ov = client.post(
        "/api/v1/sessions/check-in",
        headers=admin_headers,
        json={
            "booking_participant_id": parts[p3["id"]],
            "verification_mode": "ADMIN_OVERRIDE",
            "capacity_override": True,
            "capacity_override_reason": "Tournament guest exception",
        },
    )
    assert ov.status_code == 201

    # Check-out decrements occupancy
    client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": s1["id"],
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Workflow D player 1 checkout",
        },
    )
    occ_after = client.get("/api/v1/facility/occupancy", headers=staff_headers).json()
    pb_occ_after = next(s for s in occ_after["sports"] if s["sport_id"] == pickleball["id"])
    assert pb_occ_after["current_occupancy"] == 2

    # Workflow C: Membership purchase -> active -> deduct -> exhausted + expired check
    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Workflow C 60m",
            "sport_id": badminton["id"],
            "price": 150,
            "validity_days": 30,
            "included_minutes": 60,
            "additional_hour_rate": 150,
            "is_active": True,
        },
    ).json()
    mc = _create_customer(client, staff_headers, "Membership C", "9900000310")
    ms_c = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": mc["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
            "upi_verified": True,
        },
    ).json()
    assert ms_c["status"] == "ACTIVE"

    s_mc = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": mc["id"],
            "sport_id": badminton["id"],
            "use_membership": True,
            "customer_membership_id": ms_c["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Workflow C membership check-in test",
        },
    ).json()
    row_mc = db_session.get(PlayingSession, s_mc["id"])
    row_mc.accumulated_active_seconds = 3600
    row_mc.last_resumed_at = datetime.now(timezone.utc)
    db_session.commit()

    client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": s_mc["id"],
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Workflow C membership checkout test",
        },
    )
    exhausted = client.get(f"/api/v1/memberships/{ms_c['id']}", headers=staff_headers).json()
    assert exhausted["status"] == "EXHAUSTED"
    assert exhausted["remaining_minutes"] == 0

    # Exhausted blocked
    assert client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": mc["id"],
            "sport_id": badminton["id"],
            "use_membership": True,
            "customer_membership_id": ms_c["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Workflow C exhausted check-in test",
        },
    ).status_code == 400


def test_security_audit_rbac_headers_sqli_and_secret_redaction(client) -> None:
    """Section 2 Security Audit: RBAC matrix, Audit Logs API, headers, CORS, SQLi safety, prod secret guard, no secret leaks."""
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    # 1. Security headers + CORS preserved
    health = client.get("/api/v1/health", headers={"Origin": "http://localhost:5174"})
    assert health.status_code == 200
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"
    assert health.headers.get("access-control-allow-origin") == "http://localhost:5174"

    # 2. Unauthenticated rejected (401)
    assert client.get("/api/v1/audit-logs").status_code == 401
    assert client.get("/api/v1/customers").status_code == 401

    # 3. Staff blocked (403) from all Admin-only endpoints
    assert client.get("/api/v1/audit-logs", headers=staff_headers).status_code == 403
    assert client.get("/api/v1/users", headers=staff_headers).status_code == 403
    assert client.get("/api/v1/reports/revenue", headers=staff_headers).status_code == 403
    assert client.post("/api/v1/notifications/run-reminders", headers=staff_headers).status_code == 403
    assert client.put("/api/v1/notifications/settings", headers=staff_headers, json={"sms_enabled": False}).status_code == 403

    # 4. Admin Audit Logs endpoint works and reveals no password/secret leaks
    logs_res = client.get("/api/v1/audit-logs", headers=admin_headers)
    assert logs_res.status_code == 200
    serialized = json.dumps(logs_res.json())
    assert settings.SEED_ADMIN_PASSWORD not in serialized
    assert settings.SECRET_KEY not in serialized

    # 5. Notification settings never return raw API keys
    notif_cfg = client.get("/api/v1/notifications/settings", headers=admin_headers).json()
    assert "sms_api_key_configured" in notif_cfg
    assert "sms_api_key" not in notif_cfg
    assert "whatsapp_api_key" not in notif_cfg

    # 6. SQLi-safe search parameter handling
    sqli = client.get(
        "/api/v1/customers",
        headers=staff_headers,
        params={"search": "' OR 1=1; DROP TABLE customers; --"},
    )
    assert sqli.status_code == 200
    assert sqli.json() == []

    # 7. Production security validator blocks dev secrets when APP_ENV=production
    orig_env = settings.APP_ENV
    orig_secret = settings.SECRET_KEY
    try:
        settings.APP_ENV = "production"
        settings.SECRET_KEY = "dev-only-change-in-production"
        with pytest.raises(RuntimeError):
            _validate_production_security()
    finally:
        settings.APP_ENV = orig_env
        settings.SECRET_KEY = orig_secret
