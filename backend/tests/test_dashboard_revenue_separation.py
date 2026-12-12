from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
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


def test_dashboard_revenue_separation_and_pending_upi_reconciliation(
    client, db_session: Session
) -> None:
    """
    Acceptance tests 1-8 for Dashboard Revenue Separation:
    1. Collect ₹3,000 for a membership -> Membership Revenue = ₹3,000.
    2. Collect ₹500 for a normal booking -> Booking Revenue = ₹500.
    3. Collect ₹100 overtime -> Booking Revenue = ₹600.
    4. Total Revenue = ₹3,600 (membership usage deduction adds ₹0).
    5. Add ₹200 pending UPI payment -> Revenue stays ₹3,600, Pending includes ₹200.
    6. Verify the ₹200 UPI payment -> Total Revenue becomes ₹3,800.
    7. Test membership renewal, partial payments, refunds, and date period filters.
    8. Confirm dashboard/report figures match underlying PostgreSQL Payment rows.
    """
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")
    pickleball = next(s for s in sports if s["slug"] == "pickleball")

    # Configure clean predictable overtime billing on Badminton: ₹100 overtime for any overtime slice
    rules = client.get("/api/v1/pricing", headers=staff_headers).json()
    bad_rule = next(r for r in rules if r["sport_id"] == badminton["id"] and r["is_active"])
    client.patch(
        f"/api/v1/pricing/{bad_rule['id']}",
        headers=admin_headers,
        json={
            "hourly_rate": 250.00,
            "minimum_charge": 250.00,
            "overtime_rate_per_hour": 100.00,
        },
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

    plan_res = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Badminton 3000 Gold",
            "sport_id": badminton["id"],
            "price": 3000.00,
            "validity_days": 30,
            "included_hours": 30,
            "additional_hour_rate": 100.00,
            "is_active": True,
        },
    )
    assert plan_res.status_code == 201, plan_res.text
    plan_3000 = plan_res.json()

    cust_mem = _create_customer(client, staff_headers, "Revenue Member", "9666600001")
    cust_bk = _create_customer(client, staff_headers, "Revenue Walker", "9666600002")

    # 1. Collect ₹3,000 for a membership
    ms_res = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": cust_mem["id"],
            "plan_id": plan_3000["id"],
            "start_date": date.today().isoformat(),
            "collect_payment": True,
            "payment_method": "CASH",
        },
    )
    assert ms_res.status_code == 201, ms_res.text

    rev_1 = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    assert Decimal(rev_1["membership_revenue"]) == Decimal("3000.00")
    assert Decimal(rev_1["membership_cash_revenue"]) == Decimal("3000.00")
    assert Decimal(rev_1["membership_upi_revenue"]) == Decimal("0.00")
    assert Decimal(rev_1["booking_session_revenue"]) == Decimal("0.00")
    assert Decimal(rev_1["total_revenue"]) == Decimal("3000.00")

    # Membership usage deduction must NOT change revenue
    mem_sess_res = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": cust_mem["id"],
            "sport_id": badminton["id"],
            "use_membership": True,
            "customer_membership_id": ms_res.json()["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Testing membership usage adds 0 revenue",
        },
    )
    assert mem_sess_res.status_code == 201, mem_sess_res.text
    mem_out_res = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": mem_sess_res.json()["id"],
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Completed within membership allowance",
        },
    )
    assert mem_out_res.status_code == 200, mem_out_res.text

    # 2. Collect ₹500 for a normal booking (2 hours Badminton @ ₹250/hr)
    bk_res = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": cust_bk["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust_bk["id"], "allocated_minutes": 120}],
            "payment": {
                "payment_method": "CASH",
                "amount": 500.00,
                "confirm_cash_collected": True,
            },
        },
    )
    assert bk_res.status_code == 201, bk_res.text

    rev_2 = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    assert Decimal(rev_2["membership_revenue"]) == Decimal("3000.00")
    assert Decimal(rev_2["booking_session_revenue"]) == Decimal("500.00")
    assert Decimal(rev_2["booking_payment_revenue"]) == Decimal("500.00")
    assert Decimal(rev_2["total_revenue"]) == Decimal("3500.00")

    # 3. Check in cust_bk, simulate 60 mins overtime (→ ₹100.00 overtime charge @ ₹100/hr), collect ₹100 Cash at checkout
    ci_bk = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": bk_res.json()["participants"][0]["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Checking in walk-in booking player",
        },
    )
    assert ci_bk.status_code == 201, ci_bk.text
    sess_id = uuid.UUID(ci_bk.json()["id"])
    sess_row = db_session.get(PlayingSession, sess_id)
    assert sess_row is not None
    sess_row.accumulated_active_seconds = 180 * 60
    sess_row.last_resumed_at = datetime.now(timezone.utc)
    db_session.commit()

    co_bk = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": str(sess_id),
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Completed with overtime",
            "additional_payment": {
                "amount": 100.00,
                "payment_method": "CASH",
                "confirm_cash_collected": True,
            },
        },
    )
    assert co_bk.status_code == 200, co_bk.text
    assert Decimal(co_bk.json()["additional_charge"]) == Decimal("100.00")

    # 4. Total Revenue must now equal ₹3,600 (₹3,000 Membership + ₹600 Normal Booking)
    rev_3 = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    assert Decimal(rev_3["membership_revenue"]) == Decimal("3000.00")
    assert Decimal(rev_3["booking_payment_revenue"]) == Decimal("500.00")
    assert Decimal(rev_3["session_overtime_revenue"]) == Decimal("100.00")
    assert Decimal(rev_3["booking_session_revenue"]) == Decimal("600.00")
    assert Decimal(rev_3["total_revenue"]) == Decimal("3600.00")

    # 5. Add ₹200 pending UPI booking payment (₹250 1h booking, ₹200 pending UPI + ₹50 remaining unbilled)
    cust_upi = _create_customer(client, staff_headers, "UPI Pending Player", "9666600003")
    bk_upi_res = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": cust_upi["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust_upi["id"], "allocated_minutes": 60}],
            "payment": {
                "payment_method": "UPI_GPAY",
                "amount": 200.00,
                "upi_transaction_ref": "UTR-REV-PENDING-200",
                "verify_now": False,
            },
        },
    )
    assert bk_upi_res.status_code == 201, bk_upi_res.text

    payments_list = client.get(
        "/api/v1/payments",
        headers=staff_headers,
        params={"customer_id": cust_upi["id"]},
    ).json()
    assert len(payments_list) == 1
    upi_payment_id = payments_list[0]["id"]
    assert payments_list[0]["payment_status"] == "PENDING"
    assert payments_list[0]["transaction_type"] == "BOOKING_PAYMENT"

    rev_4 = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    assert Decimal(rev_4["total_revenue"]) == Decimal("3600.00")
    assert Decimal(rev_4["membership_revenue"]) == Decimal("3000.00")
    assert Decimal(rev_4["booking_session_revenue"]) == Decimal("600.00")
    # Pending includes ₹200 pending UPI + ₹50 remaining outstanding booking balance = ₹250.00 (no double count!)
    assert Decimal(rev_4["pending_upi_amount"]) == Decimal("200.00")
    assert Decimal(rev_4["outstanding_booking_amount"]) == Decimal("50.00")
    assert Decimal(rev_4["pending_payments_amount"]) == Decimal("250.00")

    # 6. Verify the ₹200 UPI payment -> Total Revenue becomes ₹3,800 (and Booking Revenue becomes ₹800)
    verify_res = client.post(
        f"/api/v1/payments/{upi_payment_id}/verify",
        headers=staff_headers,
        json={"upi_transaction_ref": "UTR-REV-PENDING-200", "notes": "UTR confirmed"},
    )
    assert verify_res.status_code == 200, verify_res.text
    assert verify_res.json()["payment_status"] == "PAID"

    rev_5 = client.get("/api/v1/reports/revenue", headers=admin_headers).json()
    assert Decimal(rev_5["total_revenue"]) == Decimal("3800.00")
    assert Decimal(rev_5["membership_revenue"]) == Decimal("3000.00")
    assert Decimal(rev_5["booking_session_revenue"]) == Decimal("800.00")
    assert Decimal(rev_5["booking_cash_revenue"]) == Decimal("600.00")
    assert Decimal(rev_5["booking_upi_revenue"]) == Decimal("200.00")
    assert Decimal(rev_5["pending_upi_amount"]) == Decimal("0.00")
    assert Decimal(rev_5["outstanding_booking_amount"]) == Decimal("50.00")
    assert Decimal(rev_5["pending_payments_amount"]) == Decimal("50.00")

    # 7. Test membership renewal via verified UPI -> Membership Revenue increases & classifies as MEMBERSHIP_RENEWAL
    renew_plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Pickleball 1000 Starter",
            "sport_id": pickleball["id"],
            "price": 1000.00,
            "validity_days": 30,
            "included_hours": 10,
            "additional_hour_rate": 150.00,
            "is_active": True,
        },
    ).json()
    renew_ms = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": cust_mem["id"],
            "plan_id": plan_3000["id"],
            "start_date": date.today().isoformat(),
            "collect_payment": True,
            "payment_method": "UPI_GPAY",
            "upi_transaction_ref": "UTR-RENEWAL-3000",
            "upi_verified": True,
        },
    )
    assert renew_ms.status_code == 201, renew_ms.text
    pb_ms = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": cust_mem["id"],
            "plan_id": renew_plan["id"],
            "start_date": date.today().isoformat(),
            "collect_payment": True,
            "payment_method": "CASH",
        },
    )
    assert pb_ms.status_code == 201, pb_ms.text

    # Confirm renewal record stored transaction_type == MEMBERSHIP_RENEWAL
    renew_pay = client.get(
        "/api/v1/payments",
        headers=staff_headers,
        params={"customer_id": cust_mem["id"]},
    ).json()
    tx_types = {p["transaction_type"] for p in renew_pay}
    assert "MEMBERSHIP_PURCHASE" in tx_types
    assert "MEMBERSHIP_RENEWAL" in tx_types

    # Test partial refund on UPI booking payment (₹200 paid -> ₹50 partial refund => ₹150 net retained)
    refund_res = client.post(
        f"/api/v1/payments/{upi_payment_id}/refund",
        headers=admin_headers,
        json={"refund_amount": 50.00, "reason": "Partial counter adjustment"},
    )
    assert refund_res.status_code == 200, refund_res.text

    # 8. Reconcile /reports/revenue (today / week / month / all / custom) directly against PostgreSQL rows
    all_payments = db_session.scalars(select(Payment)).all()
    expected_mem = sum(
        (
            max(Decimal("0.00"), p.amount - p.refund_amount)
            for p in all_payments
            if p.payment_status in ("PAID", "PARTIALLY_PAID", "REFUNDED")
            and p.transaction_type in ("MEMBERSHIP_PURCHASE", "MEMBERSHIP_RENEWAL")
        ),
        Decimal("0.00"),
    )
    expected_bk = sum(
        (
            max(Decimal("0.00"), p.amount - p.refund_amount)
            for p in all_payments
            if p.payment_status in ("PAID", "PARTIALLY_PAID", "REFUNDED")
            and p.transaction_type in ("BOOKING_PAYMENT", "SESSION_EXTRA_CHARGE", "OVERTIME")
        ),
        Decimal("0.00"),
    )
    assert expected_mem == Decimal("7000.00")
    assert expected_bk == Decimal("750.00")

    for period in ("today", "week", "month", "all"):
        rep = client.get(
            "/api/v1/reports/revenue",
            headers=admin_headers,
            params={"period": period},
        )
        assert rep.status_code == 200, rep.text
        data = rep.json()
        assert Decimal(data["membership_revenue"]) == expected_mem
        assert Decimal(data["booking_session_revenue"]) == expected_bk
        assert Decimal(data["total_revenue"]) == expected_mem + expected_bk
        assert Decimal(data["cash_revenue"]) + Decimal(data["upi_revenue"]) == Decimal(data["total_revenue"])
        assert Decimal(data["membership_cash_revenue"]) + Decimal(data["membership_upi_revenue"]) == Decimal(
            data["membership_revenue"]
        )
        assert Decimal(data["booking_cash_revenue"]) + Decimal(data["booking_upi_revenue"]) == Decimal(
            data["booking_session_revenue"]
        )
        assert Decimal(data["refunded_total"]) == Decimal("50.00")

    # Custom future date range returns 0 settled revenue
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    future_rep = client.get(
        "/api/v1/reports/revenue",
        headers=admin_headers,
        params={"date_from": tomorrow, "date_to": tomorrow},
    ).json()
    assert Decimal(future_rep["total_revenue"]) == Decimal("0.00")
    assert Decimal(future_rep["membership_revenue"]) == Decimal("0.00")
    assert Decimal(future_rep["booking_session_revenue"]) == Decimal("0.00")
