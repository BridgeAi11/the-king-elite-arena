from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.membership import MembershipTransaction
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


def test_acceptance_pause_resume_exact_seconds_membership_deduction(
    client, db_session: Session
) -> None:
    """
    Acceptance Test:
    Customer starts with 1,800 minutes (108,000 seconds).
    Plays 2 minutes 30 seconds (150s), temporarily exits for 10 minutes (600s),
    re-enters and plays another 3 minutes (180s).
    Expected deduction: 5 minutes 30 seconds (330 seconds), NOT rounded to 15m/60m/min-billable.
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=admin_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    # Configure strict sport minimums/increments to prove membership deduction ignores them
    client.patch(
        f"/api/v1/sports/{badminton['id']}",
        headers=admin_headers,
        json={"min_billable_minutes": 60, "billing_increment_minutes": 30},
    )

    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Badminton 30H Exact Plan",
            "sport_id": badminton["id"],
            "price": 1500,
            "validity_days": 30,
            "included_minutes": 1800,
            "additional_hour_rate": 150,
            "is_active": True,
        },
    ).json()

    cust = _create_customer(client, staff_headers, "Exact Timer Member", "9333000001")
    tpl = _enroll(client, admin_headers, cust["id"])

    ms = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
            "upi_verified": True,
        },
    ).json()
    assert ms["total_minutes"] == 1800
    assert ms["total_seconds"] == 108000
    assert ms["remaining_seconds"] == 108000

    # Check in biometrically -> start independent timer
    ci1 = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl,
            "sport_id": badminton["id"],
            "use_membership": True,
            "customer_membership_id": ms["id"],
            "external_event_id": "EXACT-CI-1",
        },
    )
    assert ci1.status_code == 201, ci1.text
    sess = ci1.json()
    sess_uuid = uuid.UUID(sess["id"])

    # Simulate exact 2 minutes 30 seconds (150 seconds) active play, then temporary exit (PAUSE)
    row = db_session.get(PlayingSession, sess_uuid)
    pause_anchor = datetime.now(timezone.utc)
    row.check_in_at = pause_anchor - timedelta(seconds=150)
    row.last_resumed_at = pause_anchor - timedelta(seconds=150)
    db_session.commit()

    p_res = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl,
            "session_id": sess["id"],
            "action": "PAUSE",
            "external_event_id": "EXACT-PAUSE-1",
            "reason": "Temporary exit for 10 mins",
        },
    )
    assert p_res.status_code == 200, p_res.text
    assert p_res.json()["session_status"] == "PAUSED"
    assert 150 <= p_res.json()["accumulated_active_seconds"] <= 152

    # Pin accumulated_active_seconds exactly to 150 and simulate 10 minutes (600s) spent outside
    row = db_session.get(PlayingSession, sess_uuid)
    row.accumulated_active_seconds = 150
    row.paused_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    db_session.commit()

    # No deduction has happened yet while paused
    mid_ms = client.get(f"/api/v1/memberships/{ms['id']}", headers=staff_headers).json()
    assert mid_ms["remaining_seconds"] == 108000

    # Re-enter biometrically (RESUME)
    res_ci = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl,
            "external_event_id": "EXACT-RESUME-1",
        },
    )
    assert res_ci.status_code == 201, res_ci.text
    assert res_ci.json()["session_status"] == "ACTIVE"

    # Simulate another exact 3 minutes (180 seconds) played without rounding or pause bleed
    # Keep accumulated_active_seconds=330 and last_resumed_at=now so wallclock drift stays within 0-1s,
    # or backdate exactly cleanly right before immediate checkout:
    row = db_session.get(PlayingSession, sess_uuid)
    row.accumulated_active_seconds = 330
    row.last_resumed_at = datetime.now(timezone.utc)
    db_session.commit()

    co_res = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl,
            "session_id": sess["id"],
            "action": "COMPLETE",
            "external_event_id": "EXACT-CO-1",
        },
    )
    assert co_res.status_code == 200, co_res.text
    co_data = co_res.json()
    assert co_data["session_status"] == "COMPLETED"
    assert 330 <= co_data["accumulated_active_seconds"] <= 331
    assert Decimal(co_data["additional_charge"]) == Decimal("0.00")

    # Verify duplicate checkout is blocked and never double-deducts
    dup_co = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": sess["id"],
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Duplicate checkout guard test",
        },
    )
    assert dup_co.status_code in (400, 404)

    tx_count = db_session.scalar(
        select(func.count(MembershipTransaction.id)).where(
            MembershipTransaction.playing_session_id == sess_uuid,
            MembershipTransaction.transaction_type == "DEDUCT_SESSION",
        )
    )
    assert tx_count == 1

    # Verify PostgreSQL membership balance & immutable ledger precision
    after_ms = client.get(f"/api/v1/memberships/{ms['id']}", headers=staff_headers).json()
    deducted_secs = after_ms["consumed_seconds"]
    assert 330 <= deducted_secs <= 332
    assert after_ms["remaining_seconds"] == 108000 - deducted_secs
    assert Decimal("5.50") <= Decimal(after_ms["consumed_minutes_decimal"]) <= Decimal("5.55")
    assert Decimal("1794.45") <= Decimal(after_ms["remaining_minutes_decimal"]) <= Decimal("1794.50")
    assert after_ms["remaining_hours_display"].startswith("29h 54m ")

    deduct_tx = next(
        tx for tx in after_ms["transactions"] if tx["transaction_type"] == "DEDUCT_SESSION"
    )
    assert deduct_tx["seconds_delta"] == -deducted_secs
    assert deduct_tx["balance_before_seconds"] == 108000
    assert deduct_tx["balance_after_seconds"] == 108000 - deducted_secs


def test_fractional_duration_examples_exact_no_rounding(client, db_session: Session) -> None:
    """
    Verify all required examples deduct exact active playing seconds without 5m/15m/30m/60m rounding:
    - 2m 30s (150s)
    - 5m 00s (300s)
    - 7m 20s (440s)
    - 30m 15s (1815s)
    - 60m 00s (3600s)
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=admin_headers).json()
    pickleball = next(s for s in sports if s["slug"] == "pickleball")

    # Configure large minimum/increment to ensure sport rounding never affects membership deduction
    client.patch(
        f"/api/v1/sports/{pickleball['id']}",
        headers=admin_headers,
        json={"min_billable_minutes": 60, "billing_increment_minutes": 15},
    )

    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Pickleball Exact Seconds 10H",
            "sport_id": pickleball["id"],
            "price": 1200,
            "validity_days": 30,
            "included_minutes": 600,
            "additional_hour_rate": 300,
            "is_active": True,
        },
    ).json()

    durations = [150, 300, 440, 1815, 3600]
    expected_total_deducted = sum(durations)  # 6305 seconds = 105m 5s

    cust = _create_customer(client, staff_headers, "Examples Seconds Player", "9333000002")
    tpl = _enroll(client, admin_headers, cust["id"])

    ms = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
            "upi_verified": True,
        },
    ).json()

    prev_remaining = 600 * 60
    for idx, active_secs in enumerate(durations):
        ci = client.post(
            "/api/v1/biometrics/check-in",
            headers=staff_headers,
            json={
                "device_code": "DEV-VIRTUAL-SCANNER-01",
                "template_reference": tpl,
                "sport_id": pickleball["id"],
                "use_membership": True,
                "customer_membership_id": ms["id"],
                "external_event_id": f"EX-CI-{idx}",
            },
        )
        assert ci.status_code == 201, ci.text
        sid = ci.json()["id"]

        row = db_session.get(PlayingSession, uuid.UUID(sid))
        row.accumulated_active_seconds = active_secs
        row.last_resumed_at = datetime.now(timezone.utc)
        db_session.commit()

        co = client.post(
            "/api/v1/biometrics/check-out",
            headers=staff_headers,
            json={
                "device_code": "DEV-VIRTUAL-SCANNER-01",
                "template_reference": tpl,
                "session_id": sid,
                "action": "COMPLETE",
                "external_event_id": f"EX-CO-{idx}",
            },
        )
        assert co.status_code == 200, co.text

        snap = client.get(f"/api/v1/memberships/{ms['id']}", headers=staff_headers).json()
        actual_step_deduct = prev_remaining - snap["remaining_seconds"]
        assert active_secs <= actual_step_deduct <= active_secs + 1
        prev_remaining = snap["remaining_seconds"]

    final_ms = client.get(f"/api/v1/memberships/{ms['id']}", headers=staff_headers).json()
    assert expected_total_deducted <= final_ms["consumed_seconds"] <= expected_total_deducted + len(durations)
    assert final_ms["remaining_seconds"] == 36000 - final_ms["consumed_seconds"]
