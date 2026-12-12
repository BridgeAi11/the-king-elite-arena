from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import os

from fastapi import HTTPException
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.models import (
    AuditLog,
    Base,
    Customer,
    CustomerMembership,
    FacilityCapacity,
    MembershipTransaction,
    PlayingSession,
    Sport,
)
from app.models.auth import User
from app.schemas.membership import MembershipAssignRequest, MembershipPlanCreate
from app.schemas.session import CheckInRequest, CheckOutRequest
from app.seed import seed_database
from app.services.membership_service import MembershipService
from app.services.session_service import SessionService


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


def test_membership_plan_rbac_and_historical_snapshot_isolation(client) -> None:
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=admin_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    # Staff cannot create a membership plan
    forbidden_res = client.post(
        "/api/v1/membership-plans",
        headers=staff_headers,
        json={
            "name": "Unauthorized Plan",
            "sport_id": badminton["id"],
            "price": 1200,
            "validity_days": 30,
            "included_hours": 10,
            "additional_hour_rate": 120,
            "is_active": True,
        },
    )
    assert forbidden_res.status_code == 403

    # Admin creates plan
    plan_res = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Badminton Monthly 30H",
            "sport_id": badminton["id"],
            "price": 1500,
            "validity_days": 30,
            "included_hours": 30,
            "additional_hour_rate": 150,
            "description": "30 hours valid for 30 days",
            "is_active": True,
        },
    )
    assert plan_res.status_code == 201
    plan = plan_res.json()
    assert plan["included_minutes"] == 1800

    # Staff can view plans
    assert any(p["id"] == plan["id"] for p in client.get("/api/v1/membership-plans", headers=staff_headers).json())

    # Assign plan to customer
    cust = _create_customer(client, staff_headers, "Snapshot Member", "9800000001")
    assign_res = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
            "upi_verified": True,
        },
    )
    assert assign_res.status_code == 201
    membership = assign_res.json()
    assert membership["status"] == "ACTIVE"
    assert membership["payment_status"] == "PAID"
    assert Decimal(membership["plan_price"]) == Decimal("1500.00")
    assert membership["total_minutes"] == 1800

    # Admin edits plan price, name, and included hours
    patch_res = client.patch(
        f"/api/v1/membership-plans/{plan['id']}",
        headers=admin_headers,
        json={
            "name": "Badminton Monthly Revised",
            "price": 2400,
            "included_hours": 40,
            "is_active": False,
        },
    )
    assert patch_res.status_code == 200
    assert Decimal(patch_res.json()["price"]) == Decimal("2400.00")

    # Historical customer membership purchase snapshot remains unchanged
    fetched = client.get(f"/api/v1/memberships/{membership['id']}", headers=staff_headers).json()
    assert fetched["plan_name"] == "Badminton Monthly 30H"
    assert Decimal(fetched["plan_price"]) == Decimal("1500.00")
    assert fetched["total_minutes"] == 1800


def test_membership_rules_individual_wallet_sport_isolation_expiry_and_unpaid(client) -> None:
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=admin_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")
    pickleball = next(s for s in sports if s["slug"] == "pickleball")

    bad_plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Badminton Gold 10H",
            "sport_id": badminton["id"],
            "price": 1000,
            "validity_days": 30,
            "included_hours": 10,
            "additional_hour_rate": 150,
            "is_active": True,
        },
    ).json()

    pb_plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Pickleball Starter 5H",
            "sport_id": pickleball["id"],
            "price": 900,
            "validity_days": 30,
            "included_hours": 5,
            "additional_hour_rate": 200,
            "is_active": True,
        },
    ).json()

    c1 = _create_customer(client, staff_headers, "Alice Member", "9800000011")
    c2 = _create_customer(client, staff_headers, "Bob Guest", "9800000012")

    # Customer can hold separate memberships for Badminton and Pickleball
    m_bad_unpaid = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": c1["id"],
            "plan_id": bad_plan["id"],
            "collect_payment": True,
            "payment_method": "UPI_GPAY",
            "upi_verified": False,
        },
    ).json()
    assert m_bad_unpaid["status"] == "PENDING_PAYMENT"

    m_pb_paid = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": c1["id"],
            "plan_id": pb_plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
            "upi_verified": True,
        },
    ).json()
    assert m_pb_paid["status"] == "ACTIVE"

    # Unpaid membership cannot be checked in
    unpaid_checkin = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": c1["id"],
            "sport_id": badminton["id"],
            "use_membership": True,
            "customer_membership_id": m_bad_unpaid["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Membership validation test",
        },
    )
    assert unpaid_checkin.status_code == 400

    # Verify pending UPI payment -> activates membership
    pending_payments = client.get(
        "/api/v1/payments",
        headers=staff_headers,
        params={"customer_id": c1["id"], "payment_status": "PENDING"},
    ).json()
    assert len(pending_payments) == 1
    verify_res = client.post(
        f"/api/v1/payments/{pending_payments[0]['id']}/verify",
        headers=staff_headers,
        json={"upi_transaction_ref": "UTR408900001111"},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["payment_status"] == "PAID"

    refreshed_bad = client.get(
        f"/api/v1/memberships/{m_bad_unpaid['id']}", headers=staff_headers
    ).json()
    assert refreshed_bad["status"] == "ACTIVE"

    # Group booking: Alice cannot share her Badminton membership with Bob
    group_bk = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": c1["id"],
            "sport_id": badminton["id"],
            "booking_type": "GROUP",
            "booking_date": date.today().isoformat(),
            "participants": [
                {"customer_id": c1["id"], "allocated_minutes": 60},
                {"customer_id": c2["id"], "allocated_minutes": 60},
            ],
            "payment": {
                "payment_method": "CASH",
                "amount": 500.00,
                "confirm_cash_collected": True,
            },
        },
    ).json()
    bob_part = next(p for p in group_bk["participants"] if p["customer_id"] == c2["id"])
    share_attempt = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": bob_part["id"],
            "use_membership": True,
            "customer_membership_id": m_bad_unpaid["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Cross-customer membership block test",
        },
    )
    assert share_attempt.status_code == 403

    # Wrong sport attempt: Pickleball membership cannot be used for Badminton
    wrong_sport = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": c1["id"],
            "sport_id": badminton["id"],
            "use_membership": True,
            "customer_membership_id": m_pb_paid["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Cross-sport membership block test",
        },
    )
    assert wrong_sport.status_code == 400

    # Expired membership cannot be used
    expired_ms = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": c2["id"],
            "plan_id": bad_plan["id"],
            "start_date": (date.today() - timedelta(days=45)).isoformat(),
            "collect_payment": True,
            "payment_method": "CASH",
            "upi_verified": True,
        },
    ).json()
    expired_attempt = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": c2["id"],
            "sport_id": badminton["id"],
            "use_membership": True,
            "customer_membership_id": expired_ms["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Expired membership block test",
        },
    )
    assert expired_attempt.status_code == 400


def test_membership_session_deduction_pause_overtime_and_exhaustion(client, db_session: Session) -> None:
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=admin_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    # Configure plan with 60 included minutes and overtime rate ₹150/hr
    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Badminton 1H Micro",
            "sport_id": badminton["id"],
            "price": 120,
            "validity_days": 15,
            "included_minutes": 60,
            "additional_hour_rate": 150,
            "is_active": True,
        },
    ).json()

    cust = _create_customer(client, staff_headers, "Overtime Player", "9800000021")
    membership = client.post(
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

    # Check in walk-in using membership wallet
    checkin_res = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "sport_id": badminton["id"],
            "use_membership": True,
            "customer_membership_id": membership["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Walk-in membership check-in test",
        },
    )
    assert checkin_res.status_code == 201
    session_data = checkin_res.json()
    assert session_data["customer_membership_id"] == membership["id"]

    # Pause & Resume to ensure paused time works cleanly with membership session
    pause_res = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": session_data["id"],
            "action": "PAUSE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Water break",
        },
    )
    assert pause_res.status_code == 200
    assert pause_res.json()["session_status"] == "PAUSED"

    resume_res = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Resume after break test",
        },
    )
    assert resume_res.status_code == 201
    assert resume_res.json()["session_status"] == "ACTIVE"

    # Simulate 90 active minutes played (60 covered by membership + 30 min overtime)
    sess_row = db_session.get(PlayingSession, session_data["id"])
    sess_row.accumulated_active_seconds = 5400
    sess_row.last_resumed_at = datetime.now(timezone.utc)
    db_session.commit()

    # Session must NOT be auto-closed while customer is active
    active_ids = [s["id"] for s in client.get("/api/v1/sessions/active", headers=staff_headers).json()["sessions"]]
    assert session_data["id"] in active_ids

    # Complete checkout -> atomic deduction + EXHAUSTED + overtime charge
    complete_res = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": session_data["id"],
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Membership exit completed test",
        },
    )
    assert complete_res.status_code == 200
    completed = complete_res.json()
    assert completed["session_status"] == "COMPLETED"
    assert completed["overtime_minutes"] == 30
    assert Decimal(completed["additional_charge"]) > Decimal("0.00")

    updated_ms = client.get(f"/api/v1/memberships/{membership['id']}", headers=staff_headers).json()
    assert updated_ms["remaining_minutes"] == 0
    assert updated_ms["consumed_minutes"] == 60
    assert updated_ms["status"] == "EXHAUSTED"
    assert any(tx["transaction_type"] == "DEDUCT_SESSION" and tx["minutes_delta"] == -60 for tx in updated_ms["transactions"])

    # Exhausted membership cannot start another session
    blocked = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "sport_id": badminton["id"],
            "use_membership": True,
            "customer_membership_id": membership["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Exhausted membership block test",
        },
    )
    assert blocked.status_code == 400


def test_payments_idempotency_upi_partial_refund_and_invoices_reports(client, db_session: Session) -> None:
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=admin_headers).json()
    pickleball = next(s for s in sports if s["slug"] == "pickleball")
    cust = _create_customer(client, staff_headers, "Billing Customer", "9800000031")

    booking = client.post(
        "/api/v1/bookings",
        headers=admin_headers,
        json={
            "primary_customer_id": cust["id"],
            "sport_id": pickleball["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": date.today().isoformat(),
            "participants": [{"customer_id": cust["id"], "allocated_minutes": 120}],
            "admin_payment_exception": True,
            "admin_payment_exception_reason": "Consolidated invoice payment test",
        },
    ).json()

    # Generate invoice with discount and additional fee
    inv_res = client.post(
        "/api/v1/invoices",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "booking_id": booking["id"],
            "sport_id": pickleball["id"],
            "discount_amount": 50,
            "additional_items": [
                {
                    "item_type": "ADDITIONAL_FEE",
                    "description": "Paddle Rental",
                    "quantity": 1,
                    "unit_price": 100,
                }
            ],
            "notes": "Counter itemized bill",
        },
    )
    assert inv_res.status_code == 201
    invoice = inv_res.json()
    original_total = Decimal(invoice["total_amount"])
    assert original_total > Decimal("0.00")

    # Modifying sport hourly rate afterwards must NOT alter historical invoice snapshot
    client.patch(
        f"/api/v1/sports/{pickleball['id']}",
        headers=admin_headers,
        json={"hourly_rate": 999},
    )
    fetched_inv = client.get(f"/api/v1/invoices/{invoice['id']}", headers=staff_headers).json()
    assert Decimal(fetched_inv["total_amount"]) == original_total

    # Printable invoice HTML endpoint works
    print_res = client.get(f"/api/v1/invoices/{invoice['id']}/print", headers=staff_headers)
    assert print_res.status_code == 200
    assert invoice["invoice_number"] in print_res.text
    assert "Billing Customer" in print_res.text

    # Partial Cash payment with idempotency key
    first_half = (original_total / Decimal(2)).quantize(Decimal("0.01"))
    second_half = original_total - first_half
    p1 = client.post(
        "/api/v1/payments",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "invoice_id": invoice["id"],
            "amount": float(first_half),
            "payment_method": "CASH",
            "idempotency_key": "IDEMP-CASH-001",
        },
    )
    assert p1.status_code == 201
    assert p1.json()["payment_status"] == "PAID"

    # Retrying exact same idempotency_key is blocked instead of double-charging
    p1_retry = client.post(
        "/api/v1/payments",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "invoice_id": invoice["id"],
            "amount": float(first_half),
            "payment_method": "CASH",
            "idempotency_key": "IDEMP-CASH-001",
        },
    )
    assert p1_retry.status_code == 409

    inv_mid = client.get(f"/api/v1/invoices/{invoice['id']}", headers=staff_headers).json()
    assert inv_mid["invoice_status"] == "PARTIALLY_PAID"

    # Overpayment check
    overpay = client.post(
        "/api/v1/payments",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "invoice_id": invoice["id"],
            "amount": float(second_half + Decimal("10.00")),
            "payment_method": "CASH",
        },
    )
    assert overpay.status_code == 400

    # Remaining half via verified UPI / GPay
    p2 = client.post(
        "/api/v1/payments",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "invoice_id": invoice["id"],
            "amount": float(second_half),
            "payment_method": "UPI_GPAY",
            "upi_transaction_ref": "UTR550011223344",
            "verify_now": True,
        },
    )
    assert p2.status_code == 201
    assert p2.json()["payment_status"] == "PAID"

    # Duplicate UPI transaction ref is rejected
    dup_upi = client.post(
        "/api/v1/payments",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "amount": 50,
            "payment_method": "UPI_GPAY",
            "upi_transaction_ref": "UTR550011223344",
            "verify_now": True,
        },
    )
    assert dup_upi.status_code == 409

    inv_paid = client.get(f"/api/v1/invoices/{invoice['id']}", headers=staff_headers).json()
    assert inv_paid["invoice_status"] == "PAID"
    assert Decimal(inv_paid["balance_due"]) == Decimal("0.00")

    # Staff cannot refund (403); Admin can refund + audit logged
    staff_refund = client.post(
        f"/api/v1/payments/{p2.json()['id']}/refund",
        headers=staff_headers,
        json={"reason": "Customer requested cancellation"},
    )
    assert staff_refund.status_code == 403

    admin_refund = client.post(
        f"/api/v1/payments/{p2.json()['id']}/refund",
        headers=admin_headers,
        json={"reason": "Counter refund approved"},
    )
    assert admin_refund.status_code == 200
    assert admin_refund.json()["payment_status"] == "REFUNDED"
    assert db_session.scalar(select(func.count(AuditLog.id)).where(AuditLog.action == "PAYMENT_REFUNDED")) >= 1

    # Reports RBAC and numbers
    assert client.get("/api/v1/reports/revenue", headers=staff_headers).status_code == 403
    rev_res = client.get("/api/v1/reports/revenue", headers=admin_headers)
    assert rev_res.status_code == 200
    assert Decimal(rev_res.json()["cash_revenue"]) == first_half
    assert Decimal(rev_res.json()["refunded_total"]) == second_half

    assert client.get("/api/v1/reports/membership-summary", headers=staff_headers).status_code == 200
    assert client.get("/api/v1/reports/payment-summary", headers=staff_headers).status_code == 200


def test_concurrent_membership_session_deduction_is_atomic(tmp_path) -> None:
    """Two concurrent checkout threads attempting to deduct the same session deduct exactly once."""
    test_db_url = os.getenv("TEST_DATABASE_URL")
    if test_db_url:
        engine = create_engine(test_db_url, pool_pre_ping=True, future=True)
        Base.metadata.drop_all(bind=engine)
    else:
        db_file = tmp_path / "phase4_conc.db"
        engine = create_engine(
            f"sqlite:///{db_file}",
            connect_args={"check_same_thread": False},
            future=True,
        )

    Base.metadata.create_all(bind=engine)
    SessionMaker = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    try:
        with SessionMaker() as s:
            seed_database(s)
            admin = s.scalar(select(User).where(User.email == settings.SEED_ADMIN_EMAIL))
            staff = s.scalar(select(User).where(User.email == settings.SEED_STAFF_EMAIL))
            badminton = s.scalar(select(Sport).where(Sport.slug == "badminton"))
            cap = s.scalar(select(FacilityCapacity).where(FacilityCapacity.sport_id == badminton.id))
            cap.max_players = 20

            plan = MembershipService(s).create_plan(
                payload=MembershipPlanCreate(
                    name="Concurrent 5H",
                    sport_id=badminton.id,
                    price=Decimal("500.00"),
                    validity_days=30,
                    included_minutes=300,
                    additional_hour_rate=Decimal("150.00"),
                    description="Concurrency test",
                    is_active=True,
                ),
                actor=admin,
            )

            cust = Customer(
                customer_code="CUST-CONC-P4",
                full_name="Race Test Member",
                mobile_number="9777700001",
                status="ACTIVE",
            )
            s.add(cust)
            s.flush()

            assigned = MembershipService(s).assign_membership(
                payload=MembershipAssignRequest(
                    customer_id=cust.id,
                    plan_id=plan.id,
                    collect_payment=True,
                    payment_method="CASH",
                    upi_verified=True,
                ),
                actor=staff,
            )

            checked_in = SessionService(s).check_in(
                payload=CheckInRequest(
                    customer_id=cust.id,
                    sport_id=badminton.id,
                    use_membership=True,
                    customer_membership_id=assigned.id,
                    verification_mode="MANUAL_STAFF",
                    manual_override_reason="Concurrency checkout test setup",
                ),
                actor=staff,
            )
            sess_row = s.get(PlayingSession, checked_in.id)
            sess_row.accumulated_active_seconds = 3600
            sess_row.last_resumed_at = datetime.now(timezone.utc)
            s.commit()

            session_id = checked_in.id
            membership_id = assigned.id
            staff_id = staff.id

        def _checkout_worker(_: int) -> str:
            with SessionMaker() as worker_db:
                worker_actor = worker_db.get(User, staff_id)
                try:
                    SessionService(worker_db).check_out(
                        payload=CheckOutRequest(
                            session_id=session_id,
                            action="COMPLETE",
                            verification_mode="MANUAL_STAFF",
                            reason="Concurrency race checkout test",
                        ),
                        actor=worker_actor,
                    )
                    return "OK"
                except HTTPException as exc:
                    return f"HTTP:{exc.status_code}"
                except Exception as exc:
                    return f"EXC:{type(exc).__name__}"

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(_checkout_worker, [1, 2]))

        assert results.count("OK") == 1
        assert len(results) == 2

        with SessionMaker() as verify_db:
            wallet = verify_db.get(CustomerMembership, membership_id)
            tx_count = verify_db.scalar(
                select(func.count(MembershipTransaction.id)).where(
                    MembershipTransaction.playing_session_id == session_id,
                    MembershipTransaction.transaction_type == "DEDUCT_SESSION",
                )
            )
            assert wallet.consumed_minutes == 60
            assert wallet.remaining_minutes == 240
            assert tx_count == 1
    finally:
        if test_db_url:
            Base.metadata.drop_all(bind=engine)
        engine.dispose()
