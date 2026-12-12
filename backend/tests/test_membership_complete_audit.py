from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.membership import CustomerMembership, MembershipTransaction
from app.models.payment import Payment
from app.models.session import PlayingSession


def _login(client, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_customer(client, headers: dict, name: str, mobile: str) -> dict:
    res = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"full_name": name, "mobile_number": mobile},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _enroll(client, admin_headers: dict, customer_id: str) -> str:
    res = client.post(
        "/api/v1/biometrics/enroll",
        headers=admin_headers,
        json={
            "customer_id": customer_id,
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "finger_label": "RIGHT_INDEX",
            "consent_given": True,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["template_reference"]


def test_30h_membership_50s_pause_10m_2m_play_and_cross_screen_consistency(
    client, db_session: Session
) -> None:
    """
    Full audit scenario:
    - 30-hour membership purchase (108,000s, ₹1,500)
    - 50s active play -> pause 10m -> re-entry 2m active play -> checkout
    - Expected deduction: exact 2m 50s (170s) without rounding or minimum charge
    - Session allowed_minutes must NOT expose 30h/29h fake allocation
    - Remaining balance must match identically across Memberships, Customer History,
      Session History, Active Sessions, and Revenue Reports
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=admin_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    # Configure non-trivial minimums & billing increments to confirm memberships ignore them
    client.patch(
        f"/api/v1/sports/{badminton['id']}",
        headers=admin_headers,
        json={"min_billable_minutes": 60, "billing_increment_minutes": 30},
    )

    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Badminton 30H Audit Plan",
            "sport_id": badminton["id"],
            "price": 1500,
            "validity_days": 30,
            "included_minutes": 1800,
            "additional_hour_rate": 150,
            "is_active": True,
        },
    ).json()

    cust = _create_customer(client, staff_headers, "Audit Member One", "9444000001")
    tpl = _enroll(client, admin_headers, cust["id"])

    ms = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
        },
    ).json()
    assert ms["total_seconds"] == 108000
    assert ms["remaining_seconds"] == 108000
    assert ms["remaining_hours_display"] == "30h 0m"

    # Revenue check immediately after membership purchase: Membership=1500, Booking=0
    rev_before = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    assert Decimal(rev_before["membership_revenue"]) >= Decimal("1500.00")

    # Check in walk-in using membership
    ci = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl,
            "sport_id": badminton["id"],
            "use_membership": True,
            "customer_membership_id": ms["id"],
            "external_event_id": "AUDIT-CI-1",
        },
    )
    assert ci.status_code == 201, ci.text
    sess = ci.json()
    sess_uuid = uuid.UUID(sess["id"])
    assert sess["allowed_minutes"] == 0
    assert sess["session_mode"] == "MEMBERSHIP_OPEN"
    assert sess["is_membership_session"] is True
    assert sess["membership_plan_name"] == "Badminton 30H Audit Plan"
    assert sess["membership_remaining_seconds"] == 108000

    # Active play for 50s -> Pause
    row = db_session.get(PlayingSession, sess_uuid)
    row.accumulated_active_seconds = 50
    row.last_resumed_at = datetime.now(timezone.utc)
    db_session.commit()

    p_res = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl,
            "session_id": sess["id"],
            "action": "PAUSE",
            "external_event_id": "AUDIT-PAUSE-1",
            "reason": "Water break",
        },
    )
    assert p_res.status_code == 200, p_res.text
    paused_data = p_res.json()
    assert paused_data["session_status"] == "PAUSED"
    assert 50 <= paused_data["accumulated_active_seconds"] <= 51
    assert paused_data["membership_remaining_seconds"] == 108000 - paused_data["accumulated_active_seconds"]

    # Pin paused elapsed to 50s and pause duration to 10m (600s) -> must NOT count toward active time
    row = db_session.get(PlayingSession, sess_uuid)
    row.accumulated_active_seconds = 50
    row.paused_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    db_session.commit()

    # Re-enter -> status MUST stay ACTIVE (not premature OVERTIME) and wallet must remain untouched until final checkout
    res_ci = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl,
            "external_event_id": "AUDIT-RESUME-1",
        },
    )
    assert res_ci.status_code == 201, res_ci.text
    resumed_data = res_ci.json()
    assert resumed_data["session_status"] == "ACTIVE"
    assert resumed_data["accumulated_active_seconds"] == 50
    assert resumed_data["allowed_minutes"] == 0

    # Add 2m (120s) active play => total 170s (2m 50s)
    row = db_session.get(PlayingSession, sess_uuid)
    row.accumulated_active_seconds = 170
    row.last_resumed_at = datetime.now(timezone.utc)
    db_session.commit()

    co = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl,
            "session_id": sess["id"],
            "action": "COMPLETE",
            "external_event_id": "AUDIT-CO-1",
        },
    )
    assert co.status_code == 200, co.text
    co_data = co.json()
    assert co_data["session_status"] == "COMPLETED"
    assert co_data["allowed_minutes"] == 0
    assert co_data["session_mode"] == "MEMBERSHIP_OPEN"
    assert 170 <= co_data["accumulated_active_seconds"] <= 171
    assert co_data["overtime_minutes"] == 0
    assert Decimal(co_data["additional_charge"]) == Decimal("0.00")

    deducted = co_data["membership_deducted_seconds"]
    assert 170 <= deducted <= 171
    expected_rem_secs = 108000 - deducted
    expected_rem_mins = expected_rem_secs // 60  # 1797

    # Cross-endpoint consistency check:
    ms_detail = client.get(f"/api/v1/memberships/{ms['id']}", headers=staff_headers).json()
    ms_list = client.get("/api/v1/memberships", headers=staff_headers, params={"customer_id": cust["id"]}).json()
    cust_hist = client.get(f"/api/v1/customers/{cust['id']}/bookings", headers=staff_headers).json()
    sess_list = client.get("/api/v1/sessions", headers=staff_headers, params={"customer_id": cust["id"]}).json()

    assert ms_detail["remaining_seconds"] == expected_rem_secs
    assert ms_detail["remaining_minutes"] == expected_rem_mins
    assert ms_detail["consumed_seconds"] == deducted
    assert ms_detail["consumed_minutes"] == 1800 - expected_rem_mins
    assert ms_detail["remaining_hours_display"].startswith("29h 57m ")

    # List endpoint agrees
    assert len(ms_list) == 1
    assert ms_list[0]["remaining_seconds"] == expected_rem_secs
    assert ms_list[0]["remaining_hours_display"] == ms_detail["remaining_hours_display"]

    # Customer profile / history endpoint agrees
    assert len(cust_hist["memberships"]) == 1
    assert cust_hist["memberships"][0]["remaining_seconds"] == expected_rem_secs
    assert cust_hist["memberships"][0]["remaining_hours_display"] == ms_detail["remaining_hours_display"]
    assert cust_hist["memberships"][0]["remaining_minutes"] == expected_rem_mins

    # Session history endpoint agrees & deducted transaction delta is negative in both secs and mins
    assert len(sess_list) == 1
    assert sess_list[0]["membership_remaining_seconds"] == expected_rem_secs
    assert sess_list[0]["membership_remaining_display"] == ms_detail["remaining_hours_display"]
    assert sess_list[0]["membership_deducted_seconds"] == deducted

    tx = next(t for t in ms_detail["transactions"] if t["transaction_type"] == "DEDUCT_SESSION")
    assert tx["seconds_delta"] == -deducted
    assert tx["minutes_delta"] <= 0
    assert tx["balance_before_seconds"] == 108000
    assert tx["balance_after_seconds"] == expected_rem_secs

    # Confirm membership deduction did NOT create any payment or change revenue
    payment_count = db_session.scalar(
        select(func.count(Payment.id)).where(Payment.playing_session_id == sess_uuid)
    )
    assert payment_count == 0
    rev_after = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    assert Decimal(rev_after["membership_revenue"]) == Decimal(rev_before["membership_revenue"])
    assert Decimal(rev_after["booking_session_revenue"]) == Decimal(rev_before["booking_session_revenue"])

    # Second session later starts from 0 elapsed and deducts cleanly from remaining_seconds (no reset/duplication)
    ci2 = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl,
            "sport_id": badminton["id"],
            "use_membership": True,
            "customer_membership_id": ms["id"],
            "external_event_id": "AUDIT-CI-2",
        },
    )
    assert ci2.status_code == 201, ci2.text
    s2 = ci2.json()
    assert s2["membership_remaining_seconds"] == expected_rem_secs

    row2 = db_session.get(PlayingSession, uuid.UUID(s2["id"]))
    row2.accumulated_active_seconds = 60
    row2.last_resumed_at = datetime.now(timezone.utc)
    db_session.commit()

    co2 = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl,
            "session_id": s2["id"],
            "action": "COMPLETE",
            "external_event_id": "AUDIT-CO-2",
        },
    )
    assert co2.status_code == 200, co2.text
    ms_after_2 = client.get(f"/api/v1/memberships/{ms['id']}", headers=staff_headers).json()
    d2 = co2.json()["membership_deducted_seconds"]
    assert 60 <= d2 <= 61
    assert ms_after_2["remaining_seconds"] == expected_rem_secs - d2
    assert ms_after_2["consumed_seconds"] == deducted + d2
    assert ms_after_2["remaining_minutes"] == ms_after_2["remaining_seconds"] // 60


def test_group_membership_isolation_and_independent_timers(client, db_session: Session) -> None:
    """
    Two group booking players check in independently with separate membership wallets.
    Player 1 plays 90s; Player 2 plays 45s. Wallets remain strictly isolated.
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=admin_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Group Isolation 10H",
            "sport_id": badminton["id"],
            "price": 1000,
            "validity_days": 30,
            "included_minutes": 600,
            "additional_hour_rate": 150,
            "is_active": True,
        },
    ).json()

    p1 = _create_customer(client, staff_headers, "Group Wallet A", "9444000011")
    p2 = _create_customer(client, staff_headers, "Group Wallet B", "9444000012")
    ms1 = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={"customer_id": p1["id"], "plan_id": plan["id"], "collect_payment": True, "payment_method": "CASH"},
    ).json()
    ms2 = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={"customer_id": p2["id"], "plan_id": plan["id"], "collect_payment": True, "payment_method": "CASH"},
    ).json()

    bk = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": p1["id"],
            "sport_id": badminton["id"],
            "booking_type": "GROUP",
            "booking_date": date.today().isoformat(),
            "participants": [
                {"customer_id": p1["id"], "allocated_minutes": 60},
                {"customer_id": p2["id"], "allocated_minutes": 90},
            ],
            "payment": {"payment_method": "CASH", "amount": 500.00, "confirm_cash_collected": True},
        },
    ).json()
    part1 = next(x for x in bk["participants"] if x["customer_id"] == p1["id"])
    part2 = next(x for x in bk["participants"] if x["customer_id"] == p2["id"])

    # Cross-sharing P1's wallet for P2 must be rejected
    cross_err = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": part2["id"],
            "use_membership": True,
            "customer_membership_id": ms1["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Group isolation check",
        },
    )
    assert cross_err.status_code == 403

    ci1 = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": part1["id"],
            "use_membership": True,
            "customer_membership_id": ms1["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Group member 1 entry",
        },
    ).json()
    ci2 = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": part2["id"],
            "use_membership": True,
            "customer_membership_id": ms2["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Group member 2 entry",
        },
    ).json()

    # Check out P1 after 90s; P2 remains ACTIVE
    r1 = db_session.get(PlayingSession, uuid.UUID(ci1["id"]))
    r1.accumulated_active_seconds = 90
    r1.last_resumed_at = datetime.now(timezone.utc)
    db_session.commit()

    co1 = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={"session_id": ci1["id"], "action": "COMPLETE", "verification_mode": "MANUAL_STAFF", "reason": "P1 out"},
    )
    assert co1.status_code == 200

    ms1_mid = client.get(f"/api/v1/memberships/{ms1['id']}", headers=staff_headers).json()
    ms2_mid = client.get(f"/api/v1/memberships/{ms2['id']}", headers=staff_headers).json()
    assert 90 <= ms1_mid["consumed_seconds"] <= 91
    assert ms2_mid["consumed_seconds"] == 0
    assert ms2_mid["remaining_seconds"] == 36000

    # Check out P2 after 45s
    r2 = db_session.get(PlayingSession, uuid.UUID(ci2["id"]))
    r2.accumulated_active_seconds = 45
    r2.last_resumed_at = datetime.now(timezone.utc)
    db_session.commit()

    co2 = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={"session_id": ci2["id"], "action": "COMPLETE", "verification_mode": "MANUAL_STAFF", "reason": "P2 out"},
    )
    assert co2.status_code == 200

    ms1_end = client.get(f"/api/v1/memberships/{ms1['id']}", headers=staff_headers).json()
    ms2_end = client.get(f"/api/v1/memberships/{ms2['id']}", headers=staff_headers).json()
    assert ms1_end["consumed_seconds"] == ms1_mid["consumed_seconds"]
    assert 45 <= ms2_end["consumed_seconds"] <= 46
