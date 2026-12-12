from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.customer import Biometric, Customer
from app.models.payment import Payment
from app.models.session import PlayingSession
from app.models.system import AuditLog


def _login(client, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_customer(client, headers: dict, payload: dict):
    return client.post("/api/v1/customers", headers=headers, json=payload)


def test_immediate_cash_and_upi_without_utr_booking_checkout_membership_and_revenue(
    client, db_session: Session
) -> None:
    """
    Scenarios 1, 2, 3, 4, 5, 6, 10, 11, 12:
    - Booking creation Cash immediate PAID & UPI immediate PAID without UTR.
    - Check-in never recollects booking payment; check-out collects ONLY overtime via UPI without UTR.
    - Membership purchase via Cash and via UPI without mandatory UTR.
    - Revenue separation (Membership vs Normal Booking + Overtime), partial payment, refund, no duplicates.
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    # Configure Badminton ₹250/hr and ₹100/hr overtime
    rules = client.get("/api/v1/pricing", headers=staff_headers).json()
    bad_rule = next(r for r in rules if r["sport_id"] == badminton["id"] and r["is_active"])
    client.patch(
        f"/api/v1/pricing/{bad_rule['id']}",
        headers=admin_headers,
        json={"hourly_rate": 250.00, "minimum_charge": 250.00, "overtime_rate_per_hour": 100.00},
    )
    client.patch(
        f"/api/v1/sports/{badminton['id']}",
        headers=admin_headers,
        json={
            "hourly_rate": 250.00,
            "overtime_rate_per_hour": 100.00,
            "overtime_grace_minutes": 0,
            "overtime_billing_increment_minutes": 60,
        },
    )

    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "No-UTR UPI Monthly",
            "sport_id": badminton["id"],
            "price": 1500.00,
            "validity_days": 30,
            "included_hours": 15,
            "additional_hour_rate": 100.00,
            "is_active": True,
        },
    ).json()

    c_cash = _create_customer(
        client, staff_headers, {"full_name": "Cash Booker", "mobile_number": "9510000001"}
    ).json()
    c_upi = _create_customer(
        client, staff_headers, {"full_name": "UPI Booker", "mobile_number": "9510000002"}
    ).json()

    # 1. Create booking and collect Cash immediately
    bk_cash = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": c_cash["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": c_cash["id"], "allocated_minutes": 60}],
            "payment": {
                "payment_method": "CASH",
                "amount": 250.00,
                "confirm_cash_collected": True,
            },
        },
    )
    assert bk_cash.status_code == 201, bk_cash.text
    assert bk_cash.json()["payment_status"] == "PAID"

    # 2. Create booking and confirm UPI payment WITHOUT entering a UTR
    bk_upi = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": c_upi["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": c_upi["id"], "allocated_minutes": 120}],
            "payment": {
                "payment_method": "UPI_GPAY",
                "amount": 500.00,
                "confirm_upi_received": True,
            },
        },
    )
    assert bk_upi.status_code == 201, bk_upi.text
    assert bk_upi.json()["payment_status"] == "PAID"
    assert Decimal(bk_upi.json()["paid_amount"]) == Decimal("500.00")

    upi_booking_pay_list = client.get(
        "/api/v1/payments", headers=staff_headers, params={"booking_id": bk_upi.json()["id"]}
    ).json()
    assert len(upi_booking_pay_list) == 1
    upi_booking_pay = upi_booking_pay_list[0]
    assert upi_booking_pay["booking_id"] == bk_upi.json()["id"]
    assert upi_booking_pay["payment_method"] == "UPI_GPAY"
    assert upi_booking_pay["payment_status"] == "PAID"
    assert upi_booking_pay["upi_verified"] is True
    assert upi_booking_pay["upi_transaction_ref"] is None

    # 3. Check in without recollecting original booking fee; duplicate booking payment blocked
    dup_pay = client.post(
        "/api/v1/payments",
        headers=staff_headers,
        json={"customer_id": c_upi["id"], "booking_id": bk_upi.json()["id"], "amount": 500.00, "payment_method": "CASH"},
    )
    assert dup_pay.status_code == 409

    ci = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": bk_upi.json()["participants"][0]["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Desk check-in for paid UPI booking",
        },
    )
    assert ci.status_code == 201, ci.text

    # 4. Simulate 60m overtime (₹100.00) and collect ONLY additional charge via UPI without UTR
    sess_id = uuid.UUID(ci.json()["id"])
    sess_row = db_session.get(PlayingSession, sess_id)
    assert sess_row is not None
    sess_row.accumulated_active_seconds = 180 * 60
    sess_row.last_resumed_at = datetime.now(timezone.utc)
    db_session.commit()

    co = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": str(sess_id),
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Completed with overtime settled by UPI",
            "additional_payment": {
                "amount": 100.00,
                "payment_method": "UPI_GPAY",
                "confirm_upi_received": True,
            },
        },
    )
    assert co.status_code == 200, co.text
    assert co.json()["additional_payment_status"] == "PAID"

    # 5 & 6. Membership purchases using Cash AND using UPI without mandatory UTR
    ms_cash = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": c_cash["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
        },
    )
    assert ms_cash.status_code == 201, ms_cash.text
    assert ms_cash.json()["status"] == "ACTIVE"
    assert ms_cash.json()["payment_status"] == "PAID"

    ms_upi = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": c_upi["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "UPI_GPAY",
            "confirm_upi_received": True,
        },
    )
    assert ms_upi.status_code == 201, ms_upi.text
    assert ms_upi.json()["status"] == "ACTIVE"
    assert ms_upi.json()["payment_status"] == "PAID"

    # Verify revenue breakdown:
    # Membership Revenue = 1500 (Cash) + 1500 (UPI) = 3000.00
    # Normal Booking Revenue = 250 (Cash) + 500 (UPI) + 100 (Overtime UPI) = 850.00
    # Total Revenue = 3850.00
    rev = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    assert Decimal(rev["membership_revenue"]) == Decimal("3000.00")
    assert Decimal(rev["membership_cash_revenue"]) == Decimal("1500.00")
    assert Decimal(rev["membership_upi_revenue"]) == Decimal("1500.00")
    assert Decimal(rev["booking_session_revenue"]) == Decimal("850.00")
    assert Decimal(rev["booking_payment_revenue"]) == Decimal("750.00")
    assert Decimal(rev["session_overtime_revenue"]) == Decimal("100.00")
    assert Decimal(rev["total_revenue"]) == Decimal("3850.00")

    # Partial payment + partial refund check
    c_part = _create_customer(
        client, staff_headers, {"full_name": "Partial Player", "mobile_number": "9510000003"}
    ).json()
    bk_part = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": c_part["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": c_part["id"], "allocated_minutes": 120}],
            "payment": {
                "payment_method": "UPI_GPAY",
                "amount": 200.00,
                "confirm_upi_received": True,
            },
        },
    )
    assert bk_part.status_code == 201, bk_part.text
    assert bk_part.json()["payment_status"] == "PARTIALLY_PAID"
    assert Decimal(bk_part.json()["balance_due"]) == Decimal("300.00")

    part_pay = client.get(
        "/api/v1/payments", headers=staff_headers, params={"customer_id": c_part["id"]}
    ).json()[0]
    ref_res = client.post(
        f"/api/v1/payments/{part_pay['id']}/refund",
        headers=admin_headers,
        json={"refund_amount": 50.00, "reason": "Partial counter refund"},
    )
    assert ref_res.status_code == 200, ref_res.text

    rev_after = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    # Booking revenue adds 200 - 50 refund = 150 -> 850 + 150 = 1000.00; outstanding booking = 350.00
    assert Decimal(rev_after["booking_session_revenue"]) == Decimal("1000.00")
    assert Decimal(rev_after["total_revenue"]) == Decimal("4000.00")
    assert Decimal(rev_after["refunded_total"]) == Decimal("50.00")
    assert Decimal(rev_after["outstanding_booking_amount"]) == Decimal("350.00")

    # Verify PostgreSQL row count & sum matches API exactly
    pg_payments = db_session.scalars(select(Payment)).all()
    pg_total = sum(
        (
            max(Decimal("0.00"), p.amount - p.refund_amount)
            for p in pg_payments
            if p.payment_status in ("PAID", "PARTIALLY_PAID", "REFUNDED")
        ),
        Decimal("0.00"),
    )
    assert pg_total == Decimal("4000.00")


def test_optional_aadhaar_validation_masking_encryption_consent_and_access_control(
    client, db_session: Session
) -> None:
    """
    Scenarios 7, 8 & 9:
    - Customers can register & buy memberships without Aadhaar.
    - Invalid Aadhaar digits and missing consent are rejected (400).
    - Stored Aadhaar is encrypted at rest (`v1:...`), never appears plaintext in DB/logs/lists/invoices.
    - Masked display is `XXXX XXXX <last4>`.
    - Restricted Aadhaar access endpoint rejects Staff (403) and allows Admin audit-logged access.
    - Authorized users can delete optional Aadhaar cleanly.
    - Aadhaar is never linked to biometrics.
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")
    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Aadhaar Test Plan",
            "sport_id": badminton["id"],
            "price": 1200.00,
            "validity_days": 30,
            "included_hours": 10,
            "additional_hour_rate": 150.00,
            "is_active": True,
        },
    ).json()

    # 7. Register and buy membership WITHOUT Aadhaar
    c_no_id = _create_customer(
        client,
        staff_headers,
        {"full_name": "No Aadhaar Player", "mobile_number": "9520000001"},
    )
    assert c_no_id.status_code == 201, c_no_id.text
    assert c_no_id.json()["has_aadhaar"] is False
    assert c_no_id.json()["aadhaar_masked"] is None

    ms_no_id = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": c_no_id.json()["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
        },
    )
    assert ms_no_id.status_code == 201, ms_no_id.text
    assert ms_no_id.json()["status"] == "ACTIVE"
    assert ms_no_id.json()["has_aadhaar"] is False

    # 8a. Reject invalid Aadhaar (< 12 digits or non-numeric)
    bad_digits = _create_customer(
        client,
        staff_headers,
        {
            "full_name": "Bad Digits",
            "mobile_number": "9520000002",
            "aadhaar_number": "12345",
            "aadhaar_consent": True,
        },
    )
    assert bad_digits.status_code == 400

    # 8b. Reject valid 12 digits WITHOUT explicit consent
    no_consent = _create_customer(
        client,
        staff_headers,
        {
            "full_name": "No Consent",
            "mobile_number": "9520000003",
            "aadhaar_number": "234567899012",
            "aadhaar_consent": False,
        },
    )
    assert no_consent.status_code == 400

    # 8c. Register with valid 12-digit Aadhaar + explicit consent & assign membership
    full_aadhaar = "234567899012"
    c_with_id = _create_customer(
        client,
        staff_headers,
        {
            "full_name": "Aadhaar Consent Player",
            "mobile_number": "9520000004",
            "aadhaar_number": full_aadhaar,
            "aadhaar_consent": True,
        },
    )
    assert c_with_id.status_code == 201, c_with_id.text
    cust_json = c_with_id.json()
    assert cust_json["has_aadhaar"] is True
    assert cust_json["aadhaar_masked"] == "XXXX XXXX 9012"
    assert full_aadhaar not in str(cust_json)

    # Assign membership updating optional Aadhaar via spaces-formatted 12 digits
    updated_aadhaar = "987654321098"
    ms_with_id = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": cust_json["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "UPI_GPAY",
            "confirm_upi_received": True,
            "aadhaar_number": "9876 5432 1098",
            "aadhaar_consent": True,
        },
    )
    assert ms_with_id.status_code == 201, ms_with_id.text
    assert ms_with_id.json()["has_aadhaar"] is True
    assert ms_with_id.json()["aadhaar_masked"] == "XXXX XXXX 1098"
    assert updated_aadhaar not in str(ms_with_id.json())

    # 9a. Verify encrypted at rest in PostgreSQL & NOT plaintext
    cust_row = db_session.get(Customer, uuid.UUID(cust_json["id"]))
    assert cust_row is not None
    assert cust_row.aadhaar_last4 == "1098"
    assert cust_row.aadhaar_encrypted is not None
    assert cust_row.aadhaar_encrypted.startswith("v1:")
    assert updated_aadhaar not in cust_row.aadhaar_encrypted

    # 9b. Ordinary API responses (list, detail, history, invoice) NEVER expose full Aadhaar
    list_res = client.get("/api/v1/customers", headers=staff_headers)
    assert updated_aadhaar not in list_res.text and full_aadhaar not in list_res.text
    hist_res = client.get(f"/api/v1/customers/{cust_json['id']}/bookings", headers=staff_headers)
    assert hist_res.json()["customer"]["aadhaar_masked"] == "XXXX XXXX 1098"
    assert updated_aadhaar not in hist_res.text
    inv_res = client.post(
        "/api/v1/invoices",
        headers=staff_headers,
        json={"customer_id": cust_json["id"], "customer_membership_id": ms_with_id.json()["id"]},
    )
    assert inv_res.status_code == 201, inv_res.text
    assert updated_aadhaar not in inv_res.text

    # 9c. Audit logs must NEVER contain raw Aadhaar digits
    all_logs_text = " ".join(str(row.details) for row in db_session.scalars(select(AuditLog)).all())
    assert full_aadhaar not in all_logs_text
    assert updated_aadhaar not in all_logs_text

    # 9d. Aadhaar must NOT create or touch biometric templates
    bio_count = len(
        db_session.scalars(
            select(Biometric).where(Biometric.customer_id == uuid.UUID(cust_json["id"]))
        ).all()
    )
    assert bio_count == 0

    # 9e. Restricted Aadhaar inspection endpoint blocks Staff (403) and allows Admin
    staff_aadhaar_res = client.get(
        f"/api/v1/customers/{cust_json['id']}/aadhaar", headers=staff_headers
    )
    assert staff_aadhaar_res.status_code == 403
    admin_masked_res = client.get(
        f"/api/v1/customers/{cust_json['id']}/aadhaar", headers=admin_headers
    )
    assert admin_masked_res.status_code == 200
    assert admin_masked_res.json()["aadhaar_masked"] == "XXXX XXXX 1098"
    assert admin_masked_res.json()["aadhaar_number"] is None

    admin_reveal_res = client.get(
        f"/api/v1/customers/{cust_json['id']}/aadhaar",
        headers=admin_headers,
        params={"reveal": True},
    )
    assert admin_reveal_res.status_code == 200
    assert admin_reveal_res.json()["aadhaar_number"] == updated_aadhaar

    # 9f. Delete optional Aadhaar cleanly
    del_res = client.delete(
        f"/api/v1/customers/{cust_json['id']}/aadhaar",
        headers=staff_headers,
        params={"reason": "Customer requested Aadhaar deletion"},
    )
    assert del_res.status_code == 200, del_res.text
    assert del_res.json()["has_aadhaar"] is False
    assert del_res.json()["aadhaar_masked"] is None
    db_session.refresh(cust_row)
    assert cust_row.aadhaar_encrypted is None
    assert cust_row.aadhaar_last4 is None
    assert cust_row.aadhaar_consent_given is False
