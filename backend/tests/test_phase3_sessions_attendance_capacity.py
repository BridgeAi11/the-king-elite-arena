from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.models import (
    AttendanceEvent,
    Base,
    Booking,
    Customer,
    FacilityCapacity,
    PlayingSession,
    Sport,
)
from app.models.auth import User
from app.schemas.booking import (
    BookingCreate,
    BookingParticipantInput,
    BookingPaymentCollectionInput,
)
from app.schemas.session import CheckInRequest
from app.seed import seed_database
from app.services.booking_service import BookingService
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


def test_group_staggered_checkin_independent_timers_and_ist_timezone(client) -> None:
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)
    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    p1 = _create_customer(client, staff_headers, "Player One", "9100000001")
    p2 = _create_customer(client, staff_headers, "Player Two", "9100000002")
    p3 = _create_customer(client, staff_headers, "Player Three", "9100000003")

    booking = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": p1["id"],
            "sport_id": badminton["id"],
            "booking_type": "GROUP",
            "booking_date": "2026-11-30",
            "participants": [
                {"customer_id": p1["id"], "allocated_minutes": 120},
                {"customer_id": p2["id"], "allocated_minutes": 60},
                {"customer_id": p3["id"], "allocated_minutes": 180},
            ],
            "payment": {
                "payment_method": "CASH",
                "amount": 1500.00,
                "confirm_cash_collected": True,
            },
        },
    ).json()

    # Booking creation must not start any timer or session
    assert client.get("/api/v1/sessions/active", headers=staff_headers).json()["sessions"] == []

    # Player 1 checks in -> booking becomes PARTIALLY_STARTED
    part1 = next(p for p in booking["participants"] if p["customer_id"] == p1["id"])
    s1_res = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": part1["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Phase 3 group participant manual desk test",
        },
    )
    assert s1_res.status_code == 201
    s1 = s1_res.json()
    assert s1["allowed_minutes"] == 120
    assert "+05:30" in s1["check_in_at_ist"]
    assert "+05:30" in s1["expected_end_at_ist"]

    bk_mid = client.get(f"/api/v1/bookings/{booking['id']}", headers=staff_headers).json()
    assert bk_mid["booking_status"] == "PARTIALLY_STARTED"

    # Duplicate check-in for Player 1 must be blocked with 409
    dup_res = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": p1["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Duplicate check-in test",
        },
    )
    assert dup_res.status_code == 409

    # Player 2 checks in via Biometric Dev/Test Adapter using customer code
    s2_res = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": p2["id"],
            "biometric_token": p2["customer_code"],
            "verification_mode": "BIOMETRIC",
        },
    )
    assert s2_res.status_code == 201
    assert s2_res.json()["allowed_minutes"] == 60

    # Player 3 checks in -> all participants started -> IN_PROGRESS
    part3 = next(p for p in booking["participants"] if p["customer_id"] == p3["id"])
    s3_res = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": part3["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Phase 3 player 3 manual desk test",
        },
    )
    assert s3_res.status_code == 201

    bk_full = client.get(f"/api/v1/bookings/{booking['id']}", headers=staff_headers).json()
    assert bk_full["booking_status"] == "IN_PROGRESS"

    occ = client.get("/api/v1/facility/occupancy", headers=staff_headers).json()
    bad_occ = next(s for s in occ["sports"] if s["sport_slug"] == "badminton")
    assert bad_occ["current_occupancy"] == 3


def test_multiple_pause_resume_cycles_and_overtime_detection(client, db_session: Session) -> None:
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)
    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    cust = _create_customer(client, staff_headers, "Pause Player", "9200000001")
    booking = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": cust["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": "2026-11-30",
            "participants": [{"customer_id": cust["id"], "allocated_minutes": 120}],
            "payment": {
                "payment_method": "CASH",
                "amount": 500.00,
                "confirm_cash_collected": True,
            },
        },
    ).json()

    s_res = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": booking["participants"][0]["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Phase 3 pause/resume lifecycle test",
        },
    )
    assert s_res.status_code == 201
    session_id = s_res.json()["id"]

    # Simulate 60 minutes played, then pause
    import uuid

    sess_uuid = uuid.UUID(session_id)
    sess_obj = db_session.get(PlayingSession, sess_uuid)
    sess_obj.check_in_at = datetime.now(timezone.utc) - timedelta(minutes=60)
    sess_obj.last_resumed_at = sess_obj.check_in_at
    db_session.commit()

    p1_res = client.post(
        f"/api/v1/sessions/{session_id}/pause",
        headers=staff_headers,
        json={"reason": "Water break outside"},
    )
    assert p1_res.status_code == 200
    assert p1_res.json()["session_status"] == "PAUSED"
    assert 3590 <= p1_res.json()["accumulated_active_seconds"] <= 3610
    assert 3590 <= p1_res.json()["remaining_seconds"] <= 3610

    # Occupancy freed while paused
    occ = client.get("/api/v1/facility/occupancy", headers=staff_headers).json()
    assert occ["total_active_players"] == 0

    # Simulate 30 minutes spent outside (must NOT count as playing time)
    sess_obj = db_session.get(PlayingSession, sess_uuid)
    sess_obj.paused_at = datetime.now(timezone.utc) - timedelta(minutes=30)
    db_session.commit()

    r1_res = client.post(f"/api/v1/sessions/{session_id}/resume", headers=staff_headers)
    assert r1_res.status_code == 200
    assert r1_res.json()["session_status"] == "ACTIVE"
    assert 3590 <= r1_res.json()["remaining_seconds"] <= 3610
    assert r1_res.json()["total_paused_seconds"] >= 1800

    # Second pause/resume cycle via check-out action="PAUSE" and re-entry check-in
    c_pause = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "action": "PAUSE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Second break",
        },
    )
    assert c_pause.status_code == 200
    assert c_pause.json()["session_status"] == "PAUSED"

    r2_res = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "customer_id": cust["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Player returned after second break",
        },
    )
    assert r2_res.status_code == 201
    assert r2_res.json()["session_status"] == "ACTIVE"

    # Simulate session exceeding 120m allowed -> 150m total elapsed (30m overtime)
    sess_obj = db_session.get(PlayingSession, sess_uuid)
    sess_obj.accumulated_active_seconds = 90 * 60
    sess_obj.last_resumed_at = datetime.now(timezone.utc) - timedelta(minutes=60)
    db_session.commit()

    active_list = client.get("/api/v1/sessions/active", headers=staff_headers).json()["sessions"]
    assert len(active_list) == 1
    assert active_list[0]["session_status"] == "OVERTIME"
    assert active_list[0]["overtime_minutes"] >= 30
    assert Decimal(active_list[0]["additional_charge"]) > Decimal("0.00")

    # Complete on checkout -> session finalized & booking becomes COMPLETED
    done_res = client.post(
        "/api/v1/sessions/check-out",
        headers=staff_headers,
        json={
            "session_id": session_id,
            "action": "COMPLETE",
            "verification_mode": "MANUAL_STAFF",
            "reason": "Session completed at reception desk",
        },
    )
    assert done_res.status_code == 200
    assert done_res.json()["session_status"] == "COMPLETED"
    assert done_res.json()["overtime_minutes"] >= 30

    bk_done = client.get(f"/api/v1/bookings/{booking['id']}", headers=staff_headers).json()
    assert bk_done["booking_status"] == "COMPLETED"

    # Verify attendance history preserved all cycles
    att = client.get(f"/api/v1/attendance/{cust['id']}", headers=staff_headers).json()
    event_types = [e["event_type"] for e in att]
    assert "CHECK_IN" in event_types
    assert event_types.count("PAUSE") == 2
    assert event_types.count("RESUME") == 2
    assert event_types.count("CHECK_OUT") == 2


def test_manual_correction_and_capacity_override_rbac(client) -> None:
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    pickleball = next(s for s in sports if s["slug"] == "pickleball")

    # Staff cannot update capacity
    assert (
        client.patch(
            f"/api/v1/facility/capacity/{pickleball['id']}",
            headers=staff_headers,
            json={"max_players": 1},
        ).status_code
        == 403
    )

    # Admin sets Pickleball max_players = 1
    cap_upd = client.patch(
        f"/api/v1/facility/capacity/{pickleball['id']}",
        headers=admin_headers,
        json={"max_players": 1, "allow_admin_override": True},
    )
    assert cap_upd.status_code == 200
    assert cap_upd.json()["max_players"] == 1

    c1 = _create_customer(client, staff_headers, "Cap One", "9300000001")
    c2 = _create_customer(client, staff_headers, "Cap Two", "9300000002")

    bk = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": c1["id"],
            "sport_id": pickleball["id"],
            "booking_type": "GROUP",
            "booking_date": "2026-11-30",
            "participants": [
                {"customer_id": c1["id"], "allocated_minutes": 60},
                {"customer_id": c2["id"], "allocated_minutes": 60},
            ],
            "payment": {
                "payment_method": "CASH",
                "amount": 600.00,
                "confirm_cash_collected": True,
            },
        },
    ).json()

    p1 = next(p for p in bk["participants"] if p["customer_id"] == c1["id"])
    p2 = next(p for p in bk["participants"] if p["customer_id"] == c2["id"])

    # First player admitted
    s1 = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": p1["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Phase 3 capacity test player 1",
        },
    )
    assert s1.status_code == 201

    # Second player rejected due to capacity
    s2_fail = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": p2["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Phase 3 capacity test player 2",
        },
    )
    assert s2_fail.status_code == 409

    # Staff cannot override capacity
    staff_override = client.post(
        "/api/v1/sessions/check-in",
        headers=staff_headers,
        json={
            "booking_participant_id": p2["id"],
            "verification_mode": "MANUAL_STAFF",
            "manual_override_reason": "Staff trying override",
            "capacity_override": True,
            "capacity_override_reason": "Staff trying override",
        },
    )
    assert staff_override.status_code == 403

    # Admin overrides capacity with mandatory reason
    admin_override = client.post(
        "/api/v1/facility/capacity/override",
        headers=admin_headers,
        json={
            "sport_id": pickleball["id"],
            "customer_id": c2["id"],
            "booking_participant_id": p2["id"],
            "reason": "VIP tournament practice approval",
        },
    )
    assert admin_override.status_code == 201, admin_override.text
    assert admin_override.json()["capacity_override_used"] is True

    # Manual correction: record missed checkout 90 mins after check-in
    s1_id = s1.json()["id"]
    check_in_dt = datetime.fromisoformat(s1.json()["check_in_at"])
    corrected_out = (check_in_dt + timedelta(minutes=90)).isoformat()
    corr_res = client.post(
        f"/api/v1/sessions/{s1_id}/correct",
        headers=staff_headers,
        json={
            "correction_type": "CORRECT_CHECK_OUT",
            "corrected_timestamp": corrected_out,
            "reason": "Player forgot to scan out at exit",
        },
    )
    assert corr_res.status_code == 200
    assert corr_res.json()["session_status"] == "COMPLETED"
    assert corr_res.json()["consumed_minutes"] == 90

    # Attendance history still has original CHECK_IN plus MANUAL_CORRECTION
    att_s1 = client.get("/api/v1/attendance", headers=staff_headers, params={"session_id": s1_id}).json()
    assert {e["event_type"] for e in att_s1} >= {"CHECK_IN", "MANUAL_CORRECTION"}


def test_concurrent_checkins_enforce_atomic_capacity(tmp_path) -> None:
    db_file = tmp_path / "concurrent_capacity.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 30},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    SessionMaker = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    customer_ids = []
    with SessionMaker() as seed_session:
        seed_database(seed_session)
        actor = seed_session.scalar(select(User).where(User.email == settings.SEED_STAFF_EMAIL))
        sport = seed_session.scalar(select(Sport).where(Sport.slug == "pickleball"))
        cap = seed_session.scalar(select(FacilityCapacity).where(FacilityCapacity.sport_id == sport.id))
        cap.max_players = 3
        cap.current_occupancy = 0

        for idx in range(1, 7):
            c = Customer(
                customer_code=f"CUST-CAP-{idx}",
                full_name=f"Cap Player {idx}",
                mobile_number=f"955550000{idx}",
                status="ACTIVE",
            )
            seed_session.add(c)
            seed_session.flush()
            customer_ids.append(c.id)

        bk_svc = BookingService(seed_session)
        created_bk = bk_svc.create_booking(
            payload=BookingCreate(
                primary_customer_id=customer_ids[0],
                sport_id=sport.id,
                booking_type="GROUP",
                booking_date=date(2026, 11, 30),
                participants=[
                    BookingParticipantInput(customer_id=cid, allocated_minutes=60)
                    for cid in customer_ids
                ],
                payment=BookingPaymentCollectionInput(
                    payment_method="CASH",
                    amount=Decimal("1800.00"),
                    confirm_cash_collected=True,
                ),
            ),
            actor=actor,
        )
        participant_ids = [p.id for p in created_bk.participants]
        actor_id = actor.id
        sport_id = sport.id

    def _try_checkin(part_id) -> str:
        with SessionMaker() as session:
            actor_obj = session.get(User, actor_id)
            svc = SessionService(session)
            try:
                svc.check_in(
                    payload=CheckInRequest(
                        booking_participant_id=part_id,
                        verification_mode="MANUAL_STAFF",
                        manual_override_reason="Concurrency atomic capacity test",
                    ),
                    actor=actor_obj,
                )
                return "OK"
            except HTTPException as exc:
                return f"ERR:{exc.status_code}"

    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(_try_checkin, participant_ids))

    assert outcomes.count("OK") == 3
    assert outcomes.count("ERR:409") == 3

    with SessionMaker() as verify_session:
        cap_after = verify_session.scalar(
            select(FacilityCapacity).where(FacilityCapacity.sport_id == sport_id)
        )
        assert cap_after.current_occupancy == 3
    engine.dispose()
