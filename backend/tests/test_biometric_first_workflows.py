from datetime import date, datetime, timedelta, timezone
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.session import PlayingSession
from app.models.system import AuditLog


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


def test_booking_without_biometric_and_biometric_first_lifecycle(client, db_session: Session) -> None:
    """
    Acceptance Scenarios 1, 2, 3, 7 & 9:
    1. Create booking without biometric registration even when scanner is disconnected.
    2. Enforce biometric verification as default; reject omitted token; complete biometric check-in.
    3. Require biometric verification on normal check-out; verify timer stop & occupancy decrement.
    7 & 9. Verify full audit trail and accurate occupancy.
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    # Disconnect scanner before booking creation -> booking creation must NEVER be blocked
    devices = client.get("/api/v1/biometrics/devices", headers=admin_headers).json()
    scanner = next(d for d in devices if d["device_code"] == "DEV-VIRTUAL-SCANNER-01")
    client.patch(
        f"/api/v1/biometrics/devices/{scanner['id']}",
        headers=admin_headers,
        json={"status": "DISCONNECTED", "last_error_message": "Simulated pre-booking disconnect"},
    )

    cust = _create_customer(client, staff_headers, "Arjun Biometric", "9111000001")
    assert cust["biometric_status"] in ("NOT_REGISTERED", "NONE")

    bk_res = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": cust["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust["id"], "allocated_minutes": 90}],
            "payment": {
                "payment_method": "CASH",
                "amount": 375.00,
                "confirm_cash_collected": True,
            },
        },
    )
    assert bk_res.status_code == 201, bk_res.text
    booking = bk_res.json()
    part_id = booking["participants"][0]["id"]

    # Booking creation did not start any timer
    assert client.get("/api/v1/sessions/active", headers=staff_headers).json()["sessions"] == []

    # Default /sessions/check-in without verification_mode or biometric_token must fail (400 BIOMETRIC required)
    omitted_ci = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={"booking_participant_id": part_id},
    )
    assert omitted_ci.status_code == 400
    assert "biometric" in omitted_ci.json()["detail"].lower()

    # Bring scanner back online and enroll customer's fingerprint
    client.patch(
        f"/api/v1/biometrics/devices/{scanner['id']}",
        headers=admin_headers,
        json={"status": "ONLINE", "last_error_message": ""},
    )
    enroll = client.post(
        "/api/v1/biometrics/enroll",
        headers=admin_headers,
        json={
            "customer_id": cust["id"],
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "finger_label": "RIGHT_INDEX",
            "consent_given": True,
        },
    )
    assert enroll.status_code == 201, enroll.text
    tpl_ref = enroll.json()["template_reference"]

    # Biometric check-in starts independent timer & increments Badminton occupancy
    ci_res = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl_ref,
            "booking_participant_id": part_id,
            "external_event_id": "BIO-FIRST-CI-01",
        },
    )
    assert ci_res.status_code == 201, ci_res.text
    sess = ci_res.json()
    assert sess["session_status"] == "ACTIVE"
    assert sess["allowed_minutes"] == 90

    # Duplicate active check-in rejected
    dup_ci = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl_ref,
            "external_event_id": "BIO-FIRST-CI-DUP",
        },
    )
    assert dup_ci.status_code == 409

    occ_mid = next(
        s for s in client.get("/api/v1/facility/occupancy", headers=staff_headers).json()["sports"]
        if s["sport_id"] == badminton["id"]
    )
    assert occ_mid["current_occupancy"] == 1

    # Normal /sessions/check-out without biometric_token or manual override must fail (400)
    omitted_co = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={"session_id": sess["id"], "action": "COMPLETE"},
    )
    assert omitted_co.status_code == 400

    # Advance active playing time by 45 minutes and complete via biometric verification
    sess_row = db_session.get(PlayingSession, uuid.UUID(sess["id"]))
    sess_row.check_in_at = datetime.now(timezone.utc) - timedelta(minutes=45)
    sess_row.last_resumed_at = sess_row.check_in_at
    db_session.commit()

    co_res = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl_ref,
            "session_id": sess["id"],
            "action": "COMPLETE",
            "external_event_id": "BIO-FIRST-CO-01",
        },
    )
    assert co_res.status_code == 200, co_res.text
    co_data = co_res.json()
    assert co_data["session_status"] == "COMPLETED"
    assert co_data["consumed_minutes"] >= 45

    occ_after = next(
        s for s in client.get("/api/v1/facility/occupancy", headers=staff_headers).json()["sports"]
        if s["sport_id"] == badminton["id"]
    )
    assert occ_after["current_occupancy"] == 0

    # Verify audit trail + attendance trail recorded BIOMETRIC accurately
    att = client.get(f"/api/v1/attendance/{cust['id']}", headers=staff_headers).json()
    assert len(att) == 2
    assert all(ev["verification_mode"] == "BIOMETRIC" for ev in att)

    audits = db_session.scalars(
        select(AuditLog)
        .where(AuditLog.resource_id == sess["id"])
        .order_by(AuditLog.created_at.asc())
    ).all()
    actions = {a.action: a for a in audits}
    assert actions["SESSION_CHECKED_IN"].details["verification_method"] == "BIOMETRIC"
    assert actions["SESSION_CHECKED_IN"].details["manual_override"] is False
    assert actions["SESSION_CHECKED_IN"].details["biometric_verification_result"] == "MATCHED"
    assert actions["SESSION_COMPLETED"].details["verification_method"] == "BIOMETRIC"
    assert actions["SESSION_COMPLETED"].details["consumed_minutes"] >= 45


def test_scanner_disconnected_and_mismatch_controlled_manual_overrides(client, db_session: Session) -> None:
    """
    Acceptance Scenarios 4, 5, 6, 7 & 9:
    4. Scanner disconnected -> biometric fails 503; manual without reason rejected 400; manual with reason succeeds & marks MANUAL OVERRIDE.
    5. Fingerprint mismatch -> unknown scan rejected 404; authorized manual check-in with reason succeeds.
    6. Manual check-out without reason rejected 400; with reason succeeds & calculates duration.
    7 & 9. Audit trail marks MANUAL OVERRIDE without pretending biometric verification; occupancy accurate.
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    pickleball = next(s for s in sports if s["slug"] == "pickleball")

    devices = client.get("/api/v1/biometrics/devices", headers=admin_headers).json()
    scanner = next(d for d in devices if d["device_code"] == "DEV-VIRTUAL-SCANNER-01")

    p1 = _create_customer(client, staff_headers, "Offline Override Player", "9111000002")
    p2 = _create_customer(client, staff_headers, "Mismatch Override Player", "9111000003")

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
            ],
            "payment": {
                "payment_method": "CASH",
                "amount": 600.00,
                "confirm_cash_collected": True,
            },
        },
    ).json()
    part_map = {p["customer_id"]: p["id"] for p in bk["participants"]}

    # Case 4: Scanner Disconnected
    client.patch(
        f"/api/v1/biometrics/devices/{scanner['id']}",
        headers=admin_headers,
        json={"status": "DISCONNECTED", "last_error_message": "USB sensor cable loose"},
    )
    offline_ci = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": part_map[p1["id"]],
            "verification_mode": "BIOMETRIC",
            "biometric_token": p1["customer_code"],
            "device_id": "DEV-VIRTUAL-SCANNER-01",
        },
    )
    assert offline_ci.status_code == 503

    # Manual override WITHOUT reason must be rejected (400)
    no_reason_ci = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": part_map[p1["id"]],
            "verification_mode": "MANUAL_STAFF",
        },
    )
    assert no_reason_ci.status_code == 400

    # Authorized Manual Check-In with mandatory reason succeeds
    manual_ci = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "customer_id": p1["id"],
            "booking_participant_id": part_map[p1["id"]],
            "manual_fallback": True,
            "fallback_reason": "Scanner disconnected at reception",
            "external_event_id": "MAN-CI-OFFLINE-01",
        },
    )
    assert manual_ci.status_code == 201, manual_ci.text
    s1 = manual_ci.json()

    # Case 5: Scanner online, fingerprint mismatch -> unknown scan rejected -> manual check-in with reason
    client.patch(
        f"/api/v1/biometrics/devices/{scanner['id']}",
        headers=admin_headers,
        json={"status": "ONLINE", "last_error_message": ""},
    )
    mismatch = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": "MOCK-TPL-UNMATCHED-999",
            "booking_participant_id": part_map[p2["id"]],
            "external_event_id": "BIO-MISMATCH-01",
        },
    )
    assert mismatch.status_code == 404

    mismatch_manual = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": part_map[p2["id"]],
            "verification_mode": "MANUAL_STAFF",
            "manual_override": True,
            "manual_override_reason": "Fingerprint capture failed due to injured finger",
        },
    )
    assert mismatch_manual.status_code == 201, mismatch_manual.text
    s2 = mismatch_manual.json()

    occ_both = next(
        s for s in client.get("/api/v1/facility/occupancy", headers=staff_headers).json()["sports"]
        if s["sport_id"] == pickleball["id"]
    )
    assert occ_both["current_occupancy"] == 2

    # Case 6: Manual check-out without reason rejected, with reason computes playing duration accurately
    no_reason_co = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={"session_id": s1["id"], "action": "COMPLETE", "verification_mode": "MANUAL_STAFF"},
    )
    assert no_reason_co.status_code == 400

    s1_row = db_session.get(PlayingSession, uuid.UUID(s1["id"]))
    s1_row.check_in_at = datetime.now(timezone.utc) - timedelta(minutes=30)
    s1_row.last_resumed_at = s1_row.check_in_at
    db_session.commit()

    manual_co = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "session_id": s1["id"],
            "customer_id": p1["id"],
            "action": "COMPLETE",
            "manual_fallback": True,
            "fallback_reason": "Customer biometric bandage override",
            "external_event_id": "MAN-CO-01",
        },
    )
    assert manual_co.status_code == 200, manual_co.text
    assert manual_co.json()["session_status"] == "COMPLETED"
    assert manual_co.json()["consumed_minutes"] >= 30

    occ_one = next(
        s for s in client.get("/api/v1/facility/occupancy", headers=staff_headers).json()["sports"]
        if s["sport_id"] == pickleball["id"]
    )
    assert occ_one["current_occupancy"] == 1

    # Verify AuditLog marks MANUAL OVERRIDE truthfully and never claims biometric match
    s1_audits = {
        a.action: a
        for a in db_session.scalars(
            select(AuditLog).where(AuditLog.resource_id == s1["id"])
        ).all()
    }
    ci_details = s1_audits["SESSION_CHECKED_IN"].details
    assert ci_details["verification_method"] == "MANUAL"
    assert ci_details["manual_override"] is True
    assert ci_details["manual_override_label"] == "MANUAL OVERRIDE"
    assert "Scanner disconnected" in ci_details["manual_override_reason"]
    assert ci_details["biometric_verification_result"] is None
    assert ci_details["recorded_by_staff_id"] is not None

    co_details = s1_audits["SESSION_COMPLETED"].details
    assert co_details["verification_method"] == "MANUAL"
    assert co_details["manual_override"] is True
    assert co_details["manual_override_label"] == "MANUAL OVERRIDE"
    assert co_details["biometric_verification_result"] is None

    # Clean up remaining session s2
    client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": s2["id"],
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Cleanup participant 2 session",
        },
    )


def test_group_participants_independent_timers_and_membership_balances_audit(client, db_session: Session) -> None:
    """
    Acceptance Scenario 8 & 7:
    Group booking participants with mixed biometric/manual check-ins keep independent timers
    and individual sport-specific membership balances, fully audited in audit_logs.
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=admin_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Bio-First Group Plan",
            "sport_id": badminton["id"],
            "price": 500,
            "validity_days": 30,
            "included_minutes": 180,
            "additional_hour_rate": 150,
            "is_active": True,
        },
    ).json()

    g1 = _create_customer(client, staff_headers, "Group Member One", "9111000011")
    g2 = _create_customer(client, staff_headers, "Group Member Two", "9111000012")

    ms1 = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": g1["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
            "upi_verified": True,
        },
    ).json()
    ms2 = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": g2["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
            "upi_verified": True,
        },
    ).json()

    e1 = client.post(
        "/api/v1/biometrics/enroll",
        headers=admin_headers,
        json={"customer_id": g1["id"], "finger_label": "RIGHT_THUMB", "consent_given": True},
    ).json()
    e2 = client.post(
        "/api/v1/biometrics/enroll",
        headers=admin_headers,
        json={"customer_id": g2["id"], "finger_label": "RIGHT_INDEX", "consent_given": True},
    ).json()

    gbk = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": g1["id"],
            "sport_id": badminton["id"],
            "booking_type": "GROUP",
            "booking_date": date.today().isoformat(),
            "participants": [
                {"customer_id": g1["id"], "allocated_minutes": 60},
                {"customer_id": g2["id"], "allocated_minutes": 120},
            ],
            "covered_by_membership": True,
        },
    ).json()
    p_map = {p["customer_id"]: p["id"] for p in gbk["participants"]}

    s1 = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": e1["template_reference"],
            "booking_participant_id": p_map[g1["id"]],
            "use_membership": True,
            "customer_membership_id": ms1["id"],
            "external_event_id": "GRP-BIO-CI-1",
        },
    ).json()
    s2 = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": e2["template_reference"],
            "booking_participant_id": p_map[g2["id"]],
            "use_membership": True,
            "customer_membership_id": ms2["id"],
            "external_event_id": "GRP-BIO-CI-2",
        },
    ).json()

    assert s1["allowed_minutes"] == 60
    assert s2["allowed_minutes"] == 120

    # Simulate 60 min play for g1 only -> check out g1 via biometric; g2 remains active
    row1 = db_session.get(PlayingSession, uuid.UUID(s1["id"]))
    row1.accumulated_active_seconds = 3600
    row1.last_resumed_at = datetime.now(timezone.utc)
    db_session.commit()

    co1 = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": e1["template_reference"],
            "session_id": s1["id"],
            "action": "COMPLETE",
            "external_event_id": "GRP-BIO-CO-1",
        },
    )
    assert co1.status_code == 200

    ms1_after = client.get(f"/api/v1/memberships/{ms1['id']}", headers=staff_headers).json()
    ms2_after = client.get(f"/api/v1/memberships/{ms2['id']}", headers=staff_headers).json()
    assert ms1_after["remaining_minutes"] == 120
    assert ms2_after["remaining_minutes"] == 180

    # Verify g1 AuditLog captured exact membership balance delta
    co1_audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.resource_id == s1["id"],
            AuditLog.action == "SESSION_COMPLETED",
        )
    )
    assert co1_audit.details["membership_balance_change"]["deducted_minutes"] == 60
    assert co1_audit.details["membership_balance_change"]["balance_before_minutes"] == 180
    assert co1_audit.details["membership_balance_change"]["balance_after_minutes"] == 120
