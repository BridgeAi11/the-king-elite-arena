from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
import uuid

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.models import Base, Booking, BookingParticipant, Customer
from app.models.auth import User
from app.schemas.booking import (
    BookingCreate,
    BookingParticipantInput,
    BookingPaymentCollectionInput,
)
from app.seed import seed_database
from app.services.booking_service import BookingService


def _login(client, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_customer_crud_duplicate_detection_reuse_and_merge(client) -> None:
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    # Create first customer
    c1_res = client.post(
        "/api/v1/customers",
        headers=staff_headers,
        json={"full_name": "Aarav Sharma", "mobile_number": "+91 98765-43210", "email": "aarav@example.com"},
    )
    assert c1_res.status_code == 201
    c1 = c1_res.json()
    assert c1["mobile_number"] == "+919876543210"
    assert c1["customer_code"] == "CUST-00001"

    # Duplicate mobile blocked with existing customer payload
    dup_res = client.post(
        "/api/v1/customers",
        headers=staff_headers,
        json={"full_name": "Aarav Duplicate", "mobile_number": "+919876543210"},
    )
    assert dup_res.status_code == 409
    detail = dup_res.json()["detail"]
    assert detail["code"] == "DUPLICATE_MOBILE"
    assert detail["existing_customer"]["id"] == c1["id"]

    # Reuse existing profile when explicitly requested
    reuse_res = client.post(
        "/api/v1/customers",
        headers=staff_headers,
        json={
            "full_name": "Aarav Duplicate",
            "mobile_number": "+919876543210",
            "reuse_existing": True,
        },
    )
    assert reuse_res.status_code == 200
    assert reuse_res.json()["id"] == c1["id"]

    # Update customer
    upd_res = client.patch(
        f"/api/v1/customers/{c1['id']}",
        headers=staff_headers,
        json={"full_name": "Aarav K. Sharma", "notes": "Regular morning player"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["full_name"] == "Aarav K. Sharma"

    # Create second profile and merge into first
    c2 = client.post(
        "/api/v1/customers",
        headers=staff_headers,
        json={"full_name": "Aarav Alt", "mobile_number": "9876543210"},
    ).json()

    merge_res = client.post(
        "/api/v1/customers/merge",
        headers=staff_headers,
        json={
            "source_customer_id": c2["id"],
            "target_customer_id": c1["id"],
            "reason": "Same customer registered without country code",
        },
    )
    assert merge_res.status_code == 200

    c2_after = client.get(f"/api/v1/customers/{c2['id']}", headers=staff_headers).json()
    assert c2_after["status"] == "INACTIVE"
    assert c2_after["merged_into_customer_id"] == c1["id"]


def test_sports_and_pricing_rbac_and_configuration(client) -> None:
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    # Unauthenticated blocked
    assert client.get("/api/v1/sports").status_code == 401
    assert client.get("/api/v1/pricing").status_code == 401

    # Staff can read sports & pricing, but cannot mutate them
    sports_list = client.get("/api/v1/sports", headers=staff_headers)
    assert sports_list.status_code == 200
    assert len(sports_list.json()) >= 2

    staff_create_sport = client.post(
        "/api/v1/sports",
        headers=staff_headers,
        json={"name": "Squash", "hourly_rate": "400.00"},
    )
    assert staff_create_sport.status_code == 403

    staff_create_rule = client.post(
        "/api/v1/pricing",
        headers=staff_headers,
        json={
            "sport_id": sports_list.json()[0]["id"],
            "rule_name": "Unauthorized Rule",
            "hourly_rate": "100.00",
        },
    )
    assert staff_create_rule.status_code == 403

    # Admin creates new sport + updates pricing rule
    created_sport = client.post(
        "/api/v1/sports",
        headers=admin_headers,
        json={
            "name": "Table Tennis",
            "hourly_rate": "180.00",
            "overtime_rate_per_hour": "220.00",
            "min_billable_minutes": 30,
            "billing_increment_minutes": 30,
            "max_players": 8,
        },
    )
    assert created_sport.status_code == 201
    tt = created_sport.json()
    assert tt["capacity"]["max_players"] == 8

    # Admin updates Pickleball pricing rule
    pickleball = next(s for s in sports_list.json() if s["slug"] == "pickleball")
    rule_res = client.post(
        "/api/v1/pricing",
        headers=admin_headers,
        json={
            "sport_id": pickleball["id"],
            "rule_name": "Pickleball 2026 Standard",
            "hourly_rate": "200.00",
            "billing_increment_minutes": 30,
            "minimum_charge": "200.00",
            "overtime_rate_per_hour": "250.00",
            "grace_period_minutes": 10,
            "effective_from": "2026-01-01",
            "effective_to": "2026-12-31",
            "is_active": True,
        },
    )
    assert rule_res.status_code == 201
    assert Decimal(rule_res.json()["hourly_rate"]) == Decimal("200.00")


def test_individual_and_group_bookings_with_variable_durations(client, db_session: Session) -> None:
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)

    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = next(s for s in sports if s["slug"] == "badminton")

    # Configure Badminton rate explicitly to 150/hr via pricing API
    client.patch(
        f"/api/v1/pricing/{badminton['active_pricing_rule']['id']}",
        headers=admin_headers,
        json={"hourly_rate": "150.00", "minimum_charge": "150.00"},
    )

    # Register 5 players
    players = []
    for idx in range(1, 6):
        res = client.post(
            "/api/v1/customers",
            headers=staff_headers,
            json={"full_name": f"Player {idx}", "mobile_number": f"900000000{idx}"},
        )
        assert res.status_code == 201
        players.append(res.json())

    # 1. Individual booking for 4 hours (240 mins - verifies no 3-hour max limit)
    indiv_res = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": players[0]["id"],
            "sport_id": badminton["id"],
            "booking_type": "INDIVIDUAL",
            "booking_date": "2026-11-30",
            "participants": [{"customer_id": players[0]["id"], "allocated_minutes": 240}],
            "payment": {
                "payment_method": "CASH",
                "amount": 600.00,
                "confirm_cash_collected": True,
            },
        },
    )
    assert indiv_res.status_code == 201
    indiv = indiv_res.json()
    assert indiv["booking_reference"] == "BK-2026-000001"
    assert indiv["total_allocated_minutes"] == 240
    assert Decimal(indiv["total_amount"]) == Decimal("600.00")
    assert indiv["booking_status"] == "CONFIRMED"

    # 2. Group booking: 5 players with different durations: 2h, 2h, 1h, 3h, 2h = 10 player-hours
    durations = [120, 120, 60, 180, 120]
    group_res = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": players[0]["id"],
            "sport_id": badminton["id"],
            "booking_type": "GROUP",
            "booking_date": "2026-11-30",
            "participants": [
                {"customer_id": players[i]["id"], "allocated_minutes": durations[i]}
                for i in range(5)
            ],
            "payment": {
                "payment_method": "CASH",
                "amount": 1500.00,
                "confirm_cash_collected": True,
            },
        },
    )
    assert group_res.status_code == 201
    group = group_res.json()
    assert group["booking_reference"] == "BK-2026-000002"
    assert group["total_participants"] == 5
    assert group["total_allocated_minutes"] == 600
    assert Decimal(group["total_player_hours"]) == Decimal("10.00")
    # 10 player-hours * 150 = 1500.00
    assert Decimal(group["total_amount"]) == Decimal("1500.00")

    # Search customer by Booking ID
    search_by_bk = client.get(
        "/api/v1/customers",
        headers=staff_headers,
        params={"search": group["booking_reference"]},
    )
    assert search_by_bk.status_code == 200
    assert len(search_by_bk.json()) == 5

    # View customer booking history (both individual and group)
    hist_res = client.get(f"/api/v1/customers/{players[0]['id']}/bookings", headers=staff_headers)
    assert hist_res.status_code == 200
    hist = hist_res.json()
    assert len(hist["individual_bookings"]) == 1
    assert len(hist["group_bookings"]) == 1
    assert hist["total_allocated_minutes"] == 360  # 240 + 120

    # Edit pending participant duration (Player 3: 60 -> 120 mins)
    p3_row = next(p for p in group["participants"] if p["customer_id"] == players[2]["id"])
    upd_res = client.patch(
        f"/api/v1/bookings/{group['id']}",
        headers=staff_headers,
        json={
            "participant_updates": [{"participant_id": p3_row["id"], "allocated_minutes": 120}]
        },
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["total_allocated_minutes"] == 660

    # Remove Player 5 before session begins
    p5_row = next(p for p in group["participants"] if p["customer_id"] == players[4]["id"])
    rem_res = client.delete(
        f"/api/v1/bookings/{group['id']}/participants/{p5_row['id']}",
        headers=staff_headers,
    )
    assert rem_res.status_code == 200
    assert rem_res.json()["total_participants"] == 4
    assert rem_res.json()["total_allocated_minutes"] == 540

    # Re-add Player 5
    add_res = client.post(
        f"/api/v1/bookings/{group['id']}/participants",
        headers=staff_headers,
        json={"customer_id": players[4]["id"], "allocated_minutes": 90},
    )
    assert add_res.status_code == 201
    assert add_res.json()["total_participants"] == 5
    assert add_res.json()["total_allocated_minutes"] == 630

    # Cancel individual booking
    cancel_res = client.post(
        f"/api/v1/bookings/{indiv['id']}/cancel",
        headers=staff_headers,
        json={"reason": "Customer rescheduled"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["booking_status"] == "CANCELLED"
    assert cancel_res.json()["participants"][0]["participant_status"] == "CANCELLED"


def test_invalid_participant_rolls_back_booking_transaction(client, db_session: Session) -> None:
    staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)
    sports = client.get("/api/v1/sports", headers=staff_headers).json()
    badminton = sports[0]

    p1 = client.post(
        "/api/v1/customers",
        headers=staff_headers,
        json={"full_name": "Valid Player", "mobile_number": "9111111111"},
    ).json()

    before_count = len(list(db_session.scalars(select(Booking)).all()))
    before_parts = len(list(db_session.scalars(select(BookingParticipant)).all()))

    # Second participant does not exist -> entire transaction must roll back
    bad_res = client.post(
        "/api/v1/bookings",
        headers=staff_headers,
        json={
            "primary_customer_id": p1["id"],
            "sport_id": badminton["id"],
            "booking_type": "GROUP",
            "booking_date": "2026-11-30",
            "participants": [
                {"customer_id": p1["id"], "allocated_minutes": 60},
                {"customer_id": str(uuid.uuid4()), "allocated_minutes": 60},
            ],
            "payment": {
                "payment_method": "CASH",
                "amount": 150.00,
                "confirm_cash_collected": True,
            },
        },
    )
    assert bad_res.status_code == 404

    assert len(list(db_session.scalars(select(Booking)).all())) == before_count
    assert len(list(db_session.scalars(select(BookingParticipant)).all())) == before_parts


def test_concurrent_booking_reference_generation(tmp_path) -> None:
    db_file = tmp_path / "concurrent_bookings.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 30},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    SessionMaker = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    with SessionMaker() as seed_session:
        seed_database(seed_session)
        actor = seed_session.scalar(select(User).where(User.email == settings.SEED_STAFF_EMAIL))
        cust = Customer(
            customer_code="CUST-CONC-1",
            full_name="Concurrent Player",
            mobile_number="9998887776",
            status="ACTIVE",
        )
        seed_session.add(cust)
        seed_session.commit()
        actor_id = actor.id
        cust_id = cust.id

    with SessionMaker() as read_session:
        from app.models.facility import Sport

        sport_id = read_session.scalar(select(Sport.id).limit(1))

    def _create_one(_: int) -> str:
        with SessionMaker() as session:
            actor_obj = session.get(User, actor_id)
            svc = BookingService(session)
            created = svc.create_booking(
                payload=BookingCreate(
                    primary_customer_id=cust_id,
                    sport_id=sport_id,
                    booking_type="INDIVIDUAL",
                    booking_date=date(2026, 11, 30),
                    participants=[BookingParticipantInput(customer_id=cust_id, allocated_minutes=60)],
                    payment=BookingPaymentCollectionInput(
                        payment_method="CASH",
                        amount=Decimal("150.00"),
                        confirm_cash_collected=True,
                    ),
                ),
                actor=actor_obj,
            )
            return created.booking_reference

    with ThreadPoolExecutor(max_workers=6) as pool:
        refs = list(pool.map(_create_one, range(12)))

    assert len(refs) == 12
    assert len(set(refs)) == 12
    assert sorted(refs) == [f"BK-2026-{i:06d}" for i in range(1, 13)]
    engine.dispose()
