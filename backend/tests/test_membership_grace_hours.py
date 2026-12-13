from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.facility import FacilityCapacity, Sport
from app.models.membership import CustomerMembership, MembershipTransaction
from app.models.session import PlayingSession


def _login_headers(client, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_customer(client, headers, name: str, mobile: str):
    r = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"full_name": name, "mobile_number": mobile},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_plan_grace_hours_crud_and_public_projection(client, db_session: Session):
    admin_headers = _login_headers(client, "admin@kingelitearena.com", "Admin@12345")
    staff_headers = _login_headers(client, "staff@kingelitearena.com", "Staff@12345")
    badminton = db_session.scalar(select(Sport).where(Sport.slug == "badminton"))
    pickleball = db_session.scalar(select(Sport).where(Sport.slug == "pickleball"))
    assert badminton is not None and pickleball is not None

    for sport, plan_name in (
        (badminton, "Badminton Monthly Elite"),
        (pickleball, "Pickleball Monthly Elite"),
    ):
        # Create Monthly plan: ₹3,500, 30 validity days, 30 actual hours, 2 grace hours => 32 total hours
        created = client.post(
            "/api/v1/membership-plans",
            headers=admin_headers,
            json={
                "name": plan_name,
                "sport_id": str(sport.id),
                "price": 3500,
                "validity_days": 30,
                "included_hours": 30,
                "grace_hours": 2,
                "additional_hour_rate": 250,
                "is_active": True,
                "show_on_website": True,
            },
        )
        assert created.status_code == 201, created.text
        plan = created.json()
        assert Decimal(plan["price"]) == Decimal("3500.00")
        assert plan["validity_days"] == 30
        assert Decimal(plan["included_hours"]) == Decimal("30.00")
        assert plan["included_minutes"] == 1800
        assert Decimal(plan["grace_hours"]) == Decimal("2.00")
        assert plan["grace_minutes"] == 120
        assert Decimal(plan["total_available_hours"]) == Decimal("32.00")
        assert plan["total_available_minutes"] == 1920

        # Confirm GET /membership-plans and GET /membership-plans/{id} return persisted values
        listed = client.get("/api/v1/membership-plans", headers=staff_headers)
        assert listed.status_code == 200
        list_match = [p for p in listed.json() if p["id"] == plan["id"]]
        assert len(list_match) == 1
        assert Decimal(list_match[0]["included_hours"]) == Decimal("30.00")
        assert Decimal(list_match[0]["grace_hours"]) == Decimal("2.00")
        assert Decimal(list_match[0]["total_available_hours"]) == Decimal("32.00")

        fetched = client.get(f"/api/v1/membership-plans/{plan['id']}", headers=staff_headers)
        assert fetched.status_code == 200
        assert Decimal(fetched.json()["grace_hours"]) == Decimal("2.00")
        assert Decimal(fetched.json()["total_available_hours"]) == Decimal("32.00")

        # Public website endpoints expose all three values accurately
        pub_list = client.get("/api/v1/public/membership-plans")
        assert pub_list.status_code == 200
        pub_match = [p for p in pub_list.json() if p["id"] == plan["id"]]
        assert len(pub_match) == 1
        assert Decimal(str(pub_match[0]["included_hours"])) == Decimal("30.00")
        assert Decimal(str(pub_match[0]["grace_hours"])) == Decimal("2.00")
        assert Decimal(str(pub_match[0]["total_available_hours"])) == Decimal("32.00")

        pub_detail = client.get(f"/api/v1/public/membership-plans/{plan['id']}")
        assert pub_detail.status_code == 200
        assert Decimal(str(pub_detail.json()["total_available_hours"])) == Decimal("32.00")

        # Edit grace hours -> verify updated values persist on subsequent GET
        edited = client.patch(
            f"/api/v1/membership-plans/{plan['id']}",
            headers=admin_headers,
            json={"grace_hours": 3},
        )
        assert edited.status_code == 200, edited.text
        assert Decimal(edited.json()["included_hours"]) == Decimal("30.00")
        assert Decimal(edited.json()["grace_hours"]) == Decimal("3.00")
        assert Decimal(edited.json()["total_available_hours"]) == Decimal("33.00")

        refetched = client.get(f"/api/v1/membership-plans/{plan['id']}", headers=staff_headers)
        assert refetched.status_code == 200
        assert Decimal(refetched.json()["grace_hours"]) == Decimal("3.00")
        assert Decimal(refetched.json()["total_available_hours"]) == Decimal("33.00")

    # Backward compatibility: plan created without grace_hours defaults grace to 0, then can be edited to 2
    legacy = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Badminton No Grace",
            "sport_id": str(badminton.id),
            "price": 1500,
            "validity_days": 30,
            "included_hours": 10,
            "additional_hour_rate": 200,
            "is_active": True,
        },
    )
    assert legacy.status_code == 201, legacy.text
    assert legacy.json()["grace_minutes"] == 0
    assert Decimal(legacy.json()["total_available_hours"]) == Decimal("10.00")

    legacy_edited = client.patch(
        f"/api/v1/membership-plans/{legacy.json()['id']}",
        headers=admin_headers,
        json={"included_hours": 30, "grace_hours": 2},
    )
    assert legacy_edited.status_code == 200, legacy_edited.text
    assert Decimal(legacy_edited.json()["included_hours"]) == Decimal("30.00")
    assert Decimal(legacy_edited.json()["grace_hours"]) == Decimal("2.00")
    assert Decimal(legacy_edited.json()["total_available_hours"]) == Decimal("32.00")


def test_grace_hours_deducted_only_after_actual_exhausted_then_overtime(
    client, db_session: Session
):
    admin_headers = _login_headers(client, "admin@kingelitearena.com", "Admin@12345")
    staff_headers = _login_headers(client, "staff@kingelitearena.com", "Staff@12345")
    badminton = db_session.scalar(select(Sport).where(Sport.slug == "badminton"))
    assert badminton is not None

    # Plan with 5 minutes actual + 10 minutes grace = 15 minutes total
    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Grace Order Test Plan",
            "sport_id": str(badminton.id),
            "price": 1000,
            "validity_days": 30,
            "included_minutes": 5,
            "grace_minutes": 10,
            "additional_hour_rate": 300,
            "is_active": True,
        },
    ).json()

    customer = _create_customer(client, staff_headers, "Grace Player", "9898981122")
    mem_res = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": customer["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
        },
    )
    assert mem_res.status_code == 201, mem_res.text
    mem = mem_res.json()
    assert mem["total_minutes"] == 5
    assert mem["grace_total_minutes"] == 10
    assert mem["total_available_minutes"] == 15
    assert mem["remaining_seconds"] == 300
    assert mem["grace_remaining_seconds"] == 600
    assert mem["total_remaining_seconds"] == 900
    tx_types = {t["transaction_type"] for t in mem["transactions"]}
    assert "CREDIT_PURCHASE" in tx_types
    assert "CREDIT_GRACE" in tx_types

    # Session 1: Play 3 minutes -> deducts ONLY from Actual balance (grace untouched)
    s1 = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": customer["id"],
            "sport_id": str(badminton.id),
            "use_membership": True,
            "customer_membership_id": mem["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Session 1 actual deduction check",
        },
    )
    assert s1.status_code == 201, s1.text
    s1_id = s1.json()["id"]
    row1 = db_session.get(PlayingSession, s1_id)
    assert row1 is not None
    t1 = datetime.now(timezone.utc) - timedelta(seconds=180)
    row1.check_in_at = t1
    row1.last_resumed_at = t1
    db_session.commit()

    out1 = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": s1_id,
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Done session 1",
        },
    )
    assert out1.status_code == 200, out1.text
    assert Decimal(out1.json()["additional_charge"]) == Decimal("0.00")

    m1 = client.get(f"/api/v1/memberships/{mem['id']}", headers=staff_headers).json()
    assert m1["status"] == "ACTIVE"
    assert m1["remaining_seconds"] == 120
    assert m1["consumed_seconds"] == 180
    assert m1["grace_remaining_seconds"] == 600
    assert m1["grace_consumed_seconds"] == 0

    # Session 2: Play 5 minutes -> exhausts remaining 2m actual AND uses 3m grace (no overtime charge!)
    s2 = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": customer["id"],
            "sport_id": str(badminton.id),
            "use_membership": True,
            "customer_membership_id": mem["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Session 2 actual->grace rollover",
        },
    )
    assert s2.status_code == 201, s2.text
    s2_id = s2.json()["id"]
    row2 = db_session.get(PlayingSession, s2_id)
    assert row2 is not None
    t2 = datetime.now(timezone.utc) - timedelta(seconds=300)
    row2.check_in_at = t2
    row2.last_resumed_at = t2
    db_session.commit()

    out2 = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": s2_id,
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Done session 2",
        },
    )
    assert out2.status_code == 200, out2.text
    assert Decimal(out2.json()["additional_charge"]) == Decimal("0.00")
    assert out2.json()["membership_actual_deducted_seconds"] == 120
    assert out2.json()["membership_grace_deducted_seconds"] == 180

    m2 = client.get(f"/api/v1/memberships/{mem['id']}", headers=staff_headers).json()
    assert m2["status"] == "ACTIVE"
    assert m2["remaining_seconds"] == 0
    assert m2["consumed_seconds"] == 300
    assert m2["grace_remaining_seconds"] == 420
    assert m2["grace_consumed_seconds"] == 180

    # Session 3: Customer with 0 actual and 7m (420s) grace left checks in and plays 20m ->
    # 7m consumes remaining grace -> exhausted -> 13m overtime billed (> 10m grace period)!
    s3 = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": customer["id"],
            "sport_id": str(badminton.id),
            "use_membership": True,
            "customer_membership_id": mem["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Session 3 grace exhaustion + overtime",
        },
    )
    assert s3.status_code == 201, s3.text
    s3_id = s3.json()["id"]
    row3 = db_session.get(PlayingSession, s3_id)
    assert row3 is not None
    t3 = datetime.now(timezone.utc) - timedelta(seconds=1200)
    row3.check_in_at = t3
    row3.last_resumed_at = t3
    db_session.commit()

    out3 = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": s3_id,
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Done session 3",
        },
    )
    assert out3.status_code == 200, out3.text
    out3_data = out3.json()
    assert out3_data["overtime_minutes"] == 13
    assert Decimal(out3_data["additional_charge"]) > Decimal("0.00")

    m3 = client.get(f"/api/v1/memberships/{mem['id']}", headers=staff_headers).json()
    assert m3["status"] == "EXHAUSTED"
    assert m3["remaining_seconds"] == 0
    assert m3["grace_remaining_seconds"] == 0
    assert m3["grace_consumed_seconds"] == 600

    # Verify separate transaction history records for actual vs grace consumption
    s2_txs = db_session.scalars(
        select(MembershipTransaction).where(MembershipTransaction.playing_session_id == row2.id)
    ).all()
    assert {t.transaction_type for t in s2_txs} == {"DEDUCT_SESSION", "DEDUCT_GRACE"}


def test_group_booking_maintains_independent_actual_and_grace_balances(
    client, db_session: Session
):
    admin_headers = _login_headers(client, "admin@kingelitearena.com", "Admin@12345")
    staff_headers = _login_headers(client, "staff@kingelitearena.com", "Staff@12345")
    badminton = db_session.scalar(select(Sport).where(Sport.slug == "badminton"))
    assert badminton is not None
    cap = db_session.scalar(select(FacilityCapacity).where(FacilityCapacity.sport_id == badminton.id))
    assert cap is not None
    cap.max_players = 20
    db_session.commit()

    plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Group Grace Plan",
            "sport_id": str(badminton.id),
            "price": 2000,
            "validity_days": 30,
            "included_minutes": 2,
            "grace_minutes": 4,
            "additional_hour_rate": 300,
            "is_active": True,
        },
    ).json()

    p1 = _create_customer(client, staff_headers, "Group Player One", "9876500011")
    p2 = _create_customer(client, staff_headers, "Group Player Two", "9876500022")

    m1 = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": p1["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
        },
    ).json()
    m2 = client.post(
        "/api/v1/memberships",
        headers=staff_headers,
        json={
            "customer_id": p2["id"],
            "plan_id": plan["id"],
            "collect_payment": True,
            "payment_method": "CASH",
        },
    ).json()

    gb = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "booking_type": "GROUP",
            "sport_id": str(badminton.id),
            "primary_customer_id": p1["id"],
            "booking_date": datetime.now(timezone.utc).date().isoformat(),
            "participants": [
                {"customer_id": p1["id"], "allocated_minutes": 60},
                {"customer_id": p2["id"], "allocated_minutes": 60},
            ],
            "payment": {
                "customer_id": p1["id"],
                "amount": float(badminton.hourly_rate) * 2,
                "payment_method": "CASH",
                "confirm_cash_collected": True,
            },
        },
    )
    assert gb.status_code == 201, gb.text
    parts = {item["customer_id"]: item for item in gb.json()["participants"]}

    # Player 1 checks in with their membership; Player 2 attempts Player 1's membership -> blocked (403)
    cross = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": p2["id"],
            "booking_participant_id": parts[p2["id"]]["id"],
            "use_membership": True,
            "customer_membership_id": m1["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Cross membership guard check",
        },
    )
    assert cross.status_code == 403

    # Player 1 checks in with m1, plays 4m -> deducts 2m actual + 2m grace ONLY from m1 (m2 untouched!)
    c1 = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": p1["id"],
            "booking_participant_id": parts[p1["id"]]["id"],
            "use_membership": True,
            "customer_membership_id": m1["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Group player 1 membership check-in",
        },
    )
    assert c1.status_code == 201, c1.text
    s1_id = c1.json()["id"]
    s1_row = db_session.get(PlayingSession, s1_id)
    assert s1_row is not None
    t = datetime.now(timezone.utc) - timedelta(seconds=240)
    s1_row.check_in_at = t
    s1_row.last_resumed_at = t
    db_session.commit()

    out = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": s1_id,
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Group player 1 checkout",
        },
    )
    assert out.status_code == 200, out.text

    m1_after = client.get(f"/api/v1/memberships/{m1['id']}", headers=staff_headers).json()
    m2_after = client.get(f"/api/v1/memberships/{m2['id']}", headers=staff_headers).json()
    assert m1_after["remaining_seconds"] == 0
    assert m1_after["grace_remaining_seconds"] == 120
    assert m2_after["remaining_seconds"] == 120
    assert m2_after["grace_remaining_seconds"] == 240
