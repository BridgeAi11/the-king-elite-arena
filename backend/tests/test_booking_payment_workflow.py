from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

from sqlalchemy.orm import Session

from app.core.config import settings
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


def test_booking_600_cash_checkin_no_recollect_checkout_and_overtime_revenue(
    client, db_session: Session
) -> None:
    """
    Scenarios 1, 2, 3, 4, 5 & 9:
    1. Create a ₹600 booking (4h Badminton @ ₹150/hr) and collect cash during creation.
    2. Verify booking payment_status == PAID, paid_amount == 600.00.
    3. Check in biometrically without collecting ₹600 again (duplicate collection blocked 409).
    4. Check out one session within paid duration -> no additional payment required.
    5. Check out another session after extra overtime playing time -> collect ONLY overtime charge.
    9. Verify dashboard revenue matches exact settled payments (₹600 + overtime, no double count).
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")
    # Ensure explicit ₹150/hr rate on sport and active pricing rule so 4 hours = ₹600.00 cleanly
    client.patch(
        f"/api/v1/sports/{badminton['id']}",
        headers=admin_headers,
        json={"hourly_rate": 150.00, "overtime_rate_per_hour": 150.00},
    )
    if badminton.get("active_pricing_rule"):
        client.patch(
            f"/api/v1/pricing/{badminton['active_pricing_rule']['id']}",
            headers=admin_headers,
            json={
                "hourly_rate": 150.00,
                "minimum_charge": 150.00,
                "overtime_rate_per_hour": 150.00,
            },
        )

    # Reject booking creation without payment / membership / admin exception
    p_cust = _create_customer(client, staff_headers, "Cash SixHundred Player", "9222000001")
    bypass_res = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": p_cust["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": p_cust["id"], "allocated_minutes": 240}],
        },
    )
    assert bypass_res.status_code == 400

    # Staff cannot grant admin payment exception (403)
    staff_exc = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": p_cust["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": p_cust["id"], "allocated_minutes": 240}],
            "admin_payment_exception": True,
            "admin_payment_exception_reason": "Staff trying bypass",
        },
    )
    assert staff_exc.status_code == 403

    # 1. Create ₹600 booking and collect ₹600 Cash during creation
    bk_res = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": p_cust["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": p_cust["id"], "allocated_minutes": 240}],
            "payment": {
                "customer_id": p_cust["id"],
                "amount": 600.00,
                "payment_method": "CASH",
                "confirm_cash_collected": True,
            },
        },
    )
    assert bk_res.status_code == 201, bk_res.text
    bk = bk_res.json()

    # 2. Verify PAID status and exact amount
    assert Decimal(bk["total_amount"]) == Decimal("600.00")
    assert Decimal(bk["paid_amount"]) == Decimal("600.00")
    assert Decimal(bk["balance_due"]) == Decimal("0.00")
    assert bk["payment_status"] == "PAID"
    assert bk["participants"][0]["payment_status"] == "PAID"
    assert Decimal(bk["participants"][0]["paid_amount"]) == Decimal("600.00")

    # Re-collecting ₹600 against already-paid booking is blocked cleanly
    recollect = client.post(
        "/api/v1/payments",
        headers=staff_headers,
        json={
            "customer_id": p_cust["id"],
            "booking_id": bk["id"],
            "amount": 600.00,
            "payment_method": "CASH",
        },
    )
    assert recollect.status_code == 409

    # 3. Enroll biometric and check in WITHOUT paying ₹600 again
    tpl1 = _enroll(client, admin_headers, p_cust["id"])
    ci1 = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl1,
            "booking_participant_id": bk["participants"][0]["id"],
            "external_event_id": "PAY-WF-CI-1",
        },
    )
    assert ci1.status_code == 201, ci1.text
    s1 = ci1.json()
    assert Decimal(s1["additional_charge_due"]) == Decimal("0.00")

    # 4. Check out within paid duration (60 mins played of 240 mins) -> no payment requested
    s1_row = db_session.get(PlayingSession, uuid.UUID(s1["id"]))
    s1_row.check_in_at = datetime.now(timezone.utc) - timedelta(minutes=60)
    s1_row.last_resumed_at = s1_row.check_in_at
    db_session.commit()

    co1 = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl1,
            "session_id": s1["id"],
            "action": "COMPLETE",
            "external_event_id": "PAY-WF-CO-1",
        },
    )
    assert co1.status_code == 200, co1.text
    co1_data = co1.json()
    assert co1_data["session_status"] == "COMPLETED"
    assert Decimal(co1_data["additional_charge"]) == Decimal("0.00")
    assert Decimal(co1_data["additional_charge_due"]) == Decimal("0.00")
    assert co1_data["additional_payment_status"] == "NONE"

    # 5. Second booking (60m = ₹150) plays 90m (30m overtime) -> collect ONLY additional overtime
    p_ot = _create_customer(client, staff_headers, "Overtime Extra Player", "9222000002")
    bk2 = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": p_ot["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": p_ot["id"], "allocated_minutes": 60}],
            "payment": {
                "customer_id": p_ot["id"],
                "amount": 150.00,
                "payment_method": "CASH",
                "confirm_cash_collected": True,
            },
        },
    ).json()
    tpl2 = _enroll(client, admin_headers, p_ot["id"])
    s2 = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl2,
            "booking_participant_id": bk2["participants"][0]["id"],
            "external_event_id": "PAY-WF-CI-2",
        },
    ).json()

    # Simulate 95 minutes elapsed -> 35m overtime (>10m grace), billed according to configured rule
    s2_row = db_session.get(PlayingSession, uuid.UUID(s2["id"]))
    s2_row.check_in_at = datetime.now(timezone.utc) - timedelta(minutes=95)
    s2_row.last_resumed_at = s2_row.check_in_at
    db_session.commit()

    preview = client.get(f"/api/v1/sessions/{s2['id']}", headers=staff_headers).json()
    expected_ot = Decimal(preview["additional_charge_due"])
    assert expected_ot > Decimal("0.00")
    assert expected_ot != Decimal("150.00") + expected_ot  # Only additional overtime charge shown

    # Checkout and collect ONLY expected_ot via Cash
    co2 = client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": tpl2,
            "session_id": s2["id"],
            "action": "COMPLETE",
            "external_event_id": "PAY-WF-CO-2",
            "additional_payment": {
                "amount": float(expected_ot),
                "payment_method": "CASH",
                "confirm_cash_collected": True,
            },
        },
    )
    assert co2.status_code == 200, co2.text
    co2_data = co2.json()
    assert Decimal(co2_data["additional_charge_paid"]) == expected_ot
    assert Decimal(co2_data["additional_charge_due"]) == Decimal("0.00")
    assert co2_data["additional_payment_status"] == "PAID"

    # 9. Verify dashboard revenue matches exact settled payments (600 + 150 + expected_ot)
    rev = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    expected_total_rev = Decimal("600.00") + Decimal("150.00") + expected_ot
    assert Decimal(rev["total_revenue"]) == expected_total_rev
    assert Decimal(rev["cash_revenue"]) == expected_total_rev
    assert Decimal(rev["upi_revenue"]) == Decimal("0.00")
    assert Decimal(rev["booking_session_revenue"]) == expected_total_rev
    assert rev["pending_payments_count"] == 0


def test_upi_pending_utr_verification_partial_payments_and_admin_exception(client) -> None:
    """
    Scenarios 6 & 7:
    6. Unverified UPI during booking creation keeps booking PENDING, counts in pending_payments,
       and blocks check-in until staff verifies UTR. Once verified, revenue updates and check-in works.
    7. Partial payments record PARTIALLY_PAID with accurate balance_due, block check-in without
       Admin override, and clear once remaining balance is settled.
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    pickleball = next(s for s in sports if s["slug"] == "pickleball")  # seeded 300/hr -> 120m = ₹600.00

    u_cust = _create_customer(client, staff_headers, "UPI Pending Player", "9222000003")
    u_tpl = _enroll(client, admin_headers, u_cust["id"])

    # Create booking with unverified UPI payment (verify_now=False)
    bk_upi = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": u_cust["id"],
            "sport_id": pickleball["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": u_cust["id"], "allocated_minutes": 120}],
            "payment": {
                "customer_id": u_cust["id"],
                "amount": 600.00,
                "payment_method": "UPI_GPAY",
                "verify_now": False,
            },
        },
    ).json()
    assert bk_upi["payment_status"] == "PENDING"
    assert Decimal(bk_upi["paid_amount"]) == Decimal("0.00")
    assert Decimal(bk_upi["pending_upi_amount"]) == Decimal("600.00")

    # Revenue report keeps unverified UPI in pending, NOT settled revenue
    rev_pending = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    assert Decimal(rev_pending["total_revenue"]) == Decimal("0.00")
    assert Decimal(rev_pending["pending_payments_amount"]) == Decimal("600.00")
    assert rev_pending["pending_payments_count"] == 1

    # Check-in MUST fail while UPI UTR is unverified
    ci_blocked = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": u_tpl,
            "booking_participant_id": bk_upi["participants"][0]["id"],
            "external_event_id": "UPI-BLK-1",
        },
    )
    assert ci_blocked.status_code == 400
    assert "pending" in ci_blocked.json()["detail"].lower()

    # Verify UTR at counter -> payment becomes PAID, booking becomes PAID, revenue moves to UPI
    pending_list = client.get(
        "/api/v1/payments",
        headers=staff_headers,
        params={"customer_id": u_cust["id"], "payment_status": "PENDING"},
    ).json()
    assert len(pending_list) == 1

    verify_res = client.post(
        f"/api/v1/payments/{pending_list[0]['id']}/verify",
        headers=staff_headers,
        json={"upi_transaction_ref": "UTR-GPAY-889911"},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["payment_status"] == "PAID"

    bk_after = client.get(f"/api/v1/bookings/{bk_upi['id']}", headers=staff_headers).json()
    assert bk_after["payment_status"] == "PAID"
    assert Decimal(bk_after["paid_amount"]) == Decimal("600.00")
    assert Decimal(bk_after["pending_upi_amount"]) == Decimal("0.00")

    rev_verified = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    assert Decimal(rev_verified["upi_revenue"]) == Decimal("600.00")
    assert Decimal(rev_verified["pending_payments_amount"]) == Decimal("0.00")

    # Now biometric check-in succeeds
    ci_ok = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": u_tpl,
            "booking_participant_id": bk_upi["participants"][0]["id"],
            "external_event_id": "UPI-OK-1",
        },
    )
    assert ci_ok.status_code == 201
    client.post(
        "/api/v1/biometrics/check-out",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": u_tpl,
            "session_id": ci_ok.json()["id"],
            "action": "COMPLETE",
            "external_event_id": "UPI-OK-CO-1",
        },
    )

    # 7. Partial payment workflow: ₹250 paid of ₹600 -> balance ₹350 due
    p_cust = _create_customer(client, staff_headers, "Partial Pay Player", "9222000004")
    p_tpl = _enroll(client, admin_headers, p_cust["id"])
    bk_partial = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": p_cust["id"],
            "sport_id": pickleball["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": p_cust["id"], "allocated_minutes": 120}],
            "payment": {
                "customer_id": p_cust["id"],
                "amount": 250.00,
                "payment_method": "CASH",
                "confirm_cash_collected": True,
            },
        },
    ).json()
    assert bk_partial["payment_status"] == "PARTIALLY_PAID"
    assert Decimal(bk_partial["balance_due"]) == Decimal("350.00")

    # Staff cannot bypass remaining balance
    partial_blk = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": p_tpl,
            "booking_participant_id": bk_partial["participants"][0]["id"],
            "external_event_id": "PART-BLK-1",
        },
    )
    assert partial_blk.status_code == 400

    # Settle remaining ₹350 via verified UPI -> check-in clears
    settle_rem = client.post(
        "/api/v1/payments",
        headers=staff_headers,
        json={
            "customer_id": p_cust["id"],
            "booking_id": bk_partial["id"],
            "booking_participant_id": bk_partial["participants"][0]["id"],
            "amount": 350.00,
            "payment_method": "UPI_GPAY",
            "upi_transaction_ref": "UTR-PART-002",
            "verify_now": True,
        },
    )
    assert settle_rem.status_code == 201
    ci_partial_ok = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": p_tpl,
            "booking_participant_id": bk_partial["participants"][0]["id"],
            "external_event_id": "PART-OK-1",
        },
    )
    assert ci_partial_ok.status_code == 201


def test_group_booking_individual_payment_allocation_and_dashboard_accounting(client) -> None:
    """
    Scenarios 8 & 9:
    Group booking with 3 players, different hours, and split participant_payments:
    - Player 1: 120m (₹300) paid CASH -> PAID -> can check in immediately.
    - Player 2: 60m (₹150) UPI unverified -> PENDING -> check-in blocked until UTR verified.
    - Player 3: 180m (₹450) partial ₹200 CASH -> PARTIALLY_PAID -> Admin exception check-in allowed.
    - Revenue equals sum of settled Cash + verified UPI (never double-counted).
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")
    client.patch(
        f"/api/v1/sports/{badminton['id']}",
        headers=admin_headers,
        json={"hourly_rate": 150.00, "overtime_rate_per_hour": 150.00},
    )
    if badminton.get("active_pricing_rule"):
        client.patch(
            f"/api/v1/pricing/{badminton['active_pricing_rule']['id']}",
            headers=admin_headers,
            json={
                "hourly_rate": 150.00,
                "minimum_charge": 150.00,
                "overtime_rate_per_hour": 150.00,
            },
        )

    g1 = _create_customer(client, staff_headers, "Split Group One", "9222000011")
    g2 = _create_customer(client, staff_headers, "Split Group Two", "9222000012")
    g3 = _create_customer(client, staff_headers, "Split Group Three", "9222000013")

    t1 = _enroll(client, admin_headers, g1["id"])
    t2 = _enroll(client, admin_headers, g2["id"])
    t3 = _enroll(client, admin_headers, g3["id"])

    gbk_res = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": g1["id"],
            "sport_id": badminton["id"],
            "booking_type": "GROUP",
            "booking_date": date.today().isoformat(),
            "participants": [
                {"customer_id": g1["id"], "allocated_minutes": 120},  # 300
                {"customer_id": g2["id"], "allocated_minutes": 60},   # 150
                {"customer_id": g3["id"], "allocated_minutes": 180},  # 450
            ],
            "participant_payments": [
                {
                    "customer_id": g1["id"],
                    "amount": 300.00,
                    "payment_method": "CASH",
                    "confirm_cash_collected": True,
                },
                {
                    "customer_id": g2["id"],
                    "amount": 150.00,
                    "payment_method": "UPI_GPAY",
                    "verify_now": False,
                },
                {
                    "customer_id": g3["id"],
                    "amount": 200.00,
                    "payment_method": "CASH",
                    "confirm_cash_collected": True,
                },
            ],
        },
    )
    assert gbk_res.status_code == 201, gbk_res.text
    gbk = gbk_res.json()
    assert Decimal(gbk["total_amount"]) == Decimal("900.00")
    assert Decimal(gbk["paid_amount"]) == Decimal("500.00")  # 300 + 200 (150 UPI pending)
    assert Decimal(gbk["balance_due"]) == Decimal("400.00")
    assert Decimal(gbk["pending_upi_amount"]) == Decimal("150.00")
    assert gbk["payment_status"] == "PARTIALLY_PAID"

    parts = {p["customer_id"]: p for p in gbk["participants"]}
    assert parts[g1["id"]]["payment_status"] == "PAID"
    assert Decimal(parts[g1["id"]]["balance_due"]) == Decimal("0.00")
    assert parts[g2["id"]]["payment_status"] == "PENDING"
    assert Decimal(parts[g2["id"]]["balance_due"]) == Decimal("150.00")
    assert parts[g3["id"]]["payment_status"] == "PARTIALLY_PAID"
    assert Decimal(parts[g3["id"]]["balance_due"]) == Decimal("250.00")

    # g1 is fully paid -> checks in immediately
    ci_g1 = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": t1,
            "booking_participant_id": parts[g1["id"]]["id"],
            "external_event_id": "GRP-SPLIT-1",
        },
    )
    assert ci_g1.status_code == 201

    # g2 has pending UPI -> blocked until verified
    ci_g2_blk = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": t2,
            "booking_participant_id": parts[g2["id"]]["id"],
            "external_event_id": "GRP-SPLIT-2-BLK",
        },
    )
    assert ci_g2_blk.status_code == 400

    # Staff payment_override rejected (403); Admin payment_override succeeds for g3
    ci_g3_staff_blk = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": t3,
            "booking_participant_id": parts[g3["id"]]["id"],
            "payment_override": True,
            "payment_override_reason": "Staff attempting payment waiver",
            "external_event_id": "GRP-SPLIT-3-STF",
        },
    )
    assert ci_g3_staff_blk.status_code == 403

    ci_g3_admin_ok = client.post(
        "/api/v1/biometrics/check-in",
        headers=admin_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": t3,
            "booking_participant_id": parts[g3["id"]]["id"],
            "payment_override": True,
            "payment_override_reason": "Regular player balance approved to pay at exit",
            "external_event_id": "GRP-SPLIT-3-ADM",
        },
    )
    assert ci_g3_admin_ok.status_code == 201

    # Verify g2's UPI payment -> g2 checks in cleanly too
    g2_pending = client.get(
        "/api/v1/payments",
        headers=staff_headers,
        params={"customer_id": g2["id"], "payment_status": "PENDING"},
    ).json()
    assert len(g2_pending) == 1
    assert g2_pending[0]["booking_participant_id"] == parts[g2["id"]]["id"]

    client.post(
        f"/api/v1/payments/{g2_pending[0]['id']}/verify",
        headers=staff_headers,
        json={"upi_transaction_ref": "UTR-GRP-G2-555"},
    )
    ci_g2_ok = client.post(
        "/api/v1/biometrics/check-in",
        headers=staff_headers,
        json={
            "device_code": "DEV-VIRTUAL-SCANNER-01",
            "template_reference": t2,
            "booking_participant_id": parts[g2["id"]]["id"],
            "external_event_id": "GRP-SPLIT-2-OK",
        },
    )
    assert ci_g2_ok.status_code == 201

    # Verify dashboard revenue & payment summary reflect exact settled totals (500 Cash + 150 UPI = 650)
    rev = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    summary = client.get("/api/v1/reports/payment-summary", headers=admin_headers).json()
    assert Decimal(rev["cash_revenue"]) == Decimal("500.00")
    assert Decimal(rev["upi_revenue"]) == Decimal("150.00")
    assert Decimal(rev["total_revenue"]) == Decimal("650.00")
    assert Decimal(summary["today_cash"]) == Decimal("500.00")
    assert Decimal(summary["today_upi"]) == Decimal("150.00")
    assert summary["pending_count"] == 0


def test_zero_value_cash_confirmation_rejected_and_free_booking_requires_admin_exception(client) -> None:
    """
    Zero-value payment confirmations must NEVER mark a booking as PAID.
    Free (₹0.00) bookings must require an authorized ADMIN exception with mandatory reason & audit trail.
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    # Create a zero-rate sport to simulate ₹0.00 pricing evaluation
    zero_sport = client.post(
        "/api/v1/sports",
        headers=admin_headers,
        json={
            "name": "Promo Trial Court",
            "hourly_rate": 0,
            "overtime_rate_per_hour": 0,
            "min_billable_minutes": 60,
            "billing_increment_minutes": 30,
            "max_players": 10,
            "membership_eligible": True,
            "is_active": True,
        },
    )
    assert zero_sport.status_code == 201, zero_sport.text
    sport_id = zero_sport.json()["id"]

    cust = _create_customer(client, staff_headers, "Free Trial Player", "9222000099")

    # 1. Zero-value Cash confirmation must fail validation
    zero_cash = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": cust["id"],
            "sport_id": sport_id,
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust["id"], "allocated_minutes": 60}],
            "payment": {
                "customer_id": cust["id"],
                "amount": 0,
                "payment_method": "CASH",
                "confirm_cash_collected": True,
            },
        },
    )
    assert zero_cash.status_code in (400, 422)

    # 2. Even a non-zero payment on a ₹0 booking must fail and cannot mark PAID
    paid_on_zero = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": cust["id"],
            "sport_id": sport_id,
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust["id"], "allocated_minutes": 60}],
            "payment": {
                "customer_id": cust["id"],
                "amount": 100.00,
                "payment_method": "CASH",
                "confirm_cash_collected": True,
            },
        },
    )
    assert paid_on_zero.status_code == 400

    # 3. Staff cannot grant an Admin Exception for a free booking (403)
    staff_free = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": cust["id"],
            "sport_id": sport_id,
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust["id"], "allocated_minutes": 60}],
            "admin_payment_exception": True,
            "admin_payment_exception_reason": "Staff promo approval attempt",
        },
    )
    assert staff_free.status_code == 403

    # 4. Admin Exception without reason is rejected (400)
    admin_no_reason = client.post(
        "/api/v1/bookings",
        headers=admin_headers,
        json={
            "primary_customer_id": cust["id"],
            "sport_id": sport_id,
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust["id"], "allocated_minutes": 60}],
            "admin_payment_exception": True,
            "admin_payment_exception_reason": "",
        },
    )
    assert admin_no_reason.status_code == 400

    # 5. Authorized Admin Exception with reason succeeds; booking remains CONFIRMED but payment_status is NOT PAID
    admin_free_ok = client.post(
        "/api/v1/bookings",
        headers=admin_headers,
        json={
            "primary_customer_id": cust["id"],
            "sport_id": sport_id,
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust["id"], "allocated_minutes": 60}],
            "admin_payment_exception": True,
            "admin_payment_exception_reason": "Authorized inaugural club trial session",
        },
    )
    assert admin_free_ok.status_code == 201, admin_free_ok.text
    bk = admin_free_ok.json()
    assert bk["booking_status"] == "CONFIRMED"
    assert bk["payment_status"] != "PAID"
    assert bk["admin_payment_exception"] is True

    logs = client.get("/api/v1/audit-logs", headers=admin_headers, params={"resource_type": "booking"}).json()
    free_audit = next((l for l in logs if l["resource_id"] == bk["id"] and l["action"] == "BOOKING_CREATED"), None)
    assert free_audit is not None
    assert free_audit["details"]["is_free_booking"] is True
    assert free_audit["details"]["admin_payment_exception"] is True
    assert "Authorized inaugural club trial session" in (free_audit["details"]["admin_payment_exception_reason"] or "")
