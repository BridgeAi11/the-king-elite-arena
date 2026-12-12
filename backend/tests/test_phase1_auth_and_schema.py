from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AuditLog, Base
from app.seed import seed_database


EXPECTED_19_TABLES = {
    "users",
    "roles",
    "customers",
    "sports",
    "bookings",
    "booking_participants",
    "biometrics",
    "playing_sessions",
    "attendance_events",
    "facility_capacity",
    "membership_plans",
    "customer_memberships",
    "membership_transactions",
    "payments",
    "session_charges",
    "session_extensions",
    "pricing_rules",
    "notifications",
    "audit_logs",
}


def test_schema_contains_all_19_tables_and_enforces_domain_rules(db_session: Session) -> None:
    inspector = inspect(db_session.bind)
    tables = set(inspector.get_table_names())
    assert EXPECTED_19_TABLES.issubset(tables)

    booking_cols = {col["name"] for col in inspector.get_columns("bookings")}
    assert "court_id" not in booking_cols

    biometric_cols = {col["name"] for col in inspector.get_columns("biometrics")}
    assert "raw_image" not in biometric_cols
    assert "fingerprint_image" not in biometric_cols
    assert "template_reference" in biometric_cols


def test_seed_is_idempotent(db_session: Session) -> None:
    second_run = seed_database(db_session)
    assert second_run["created_users"] == []
    assert second_run["created_sports"] == []


def test_database_url_normalizes_render_schemes_to_psycopg3_and_preserves_sqlite() -> None:
    from sqlalchemy import create_engine
    from app.core.config import Settings, normalize_database_url

    assert (
        normalize_database_url("postgres://u:p@db.render.internal:5432/app")
        == "postgresql+psycopg://u:p@db.render.internal:5432/app"
    )
    assert (
        normalize_database_url("postgresql://u:p@db.render.internal:5432/app")
        == "postgresql+psycopg://u:p@db.render.internal:5432/app"
    )
    assert (
        normalize_database_url("postgresql+psycopg2://u:p@db.render.internal:5432/app")
        == "postgresql+psycopg://u:p@db.render.internal:5432/app"
    )
    assert (
        normalize_database_url("postgresql+psycopg://u:p@db.render.internal:5432/app")
        == "postgresql+psycopg://u:p@db.render.internal:5432/app"
    )
    assert normalize_database_url("sqlite:///./local.db") == "sqlite:///./local.db"

    render_settings = Settings(DATABASE_URL="postgresql://u:p@localhost:5432/sports_facility")
    assert render_settings.DATABASE_URL == "postgresql+psycopg://u:p@localhost:5432/sports_facility"
    eng = create_engine(render_settings.DATABASE_URL)
    assert eng.dialect.driver == "psycopg"
    eng.dispose()


def test_health_endpoint(client) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_cors_preflight_allows_localhost_5174(client) -> None:
    response = client.request(
        "OPTIONS",
        "/api/v1/auth/login",
        headers={
            "Origin": "http://localhost:5174",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,authorization",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5174"
    assert response.headers.get("access-control-allow-credentials") == "true"


def test_admin_login_me_and_logout_flow(client, db_session: Session) -> None:
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": settings.SEED_ADMIN_EMAIL, "password": settings.SEED_ADMIN_PASSWORD},
    )
    assert login_res.status_code == 200
    data = login_res.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["role"]["name"] == "ADMIN"

    token = data["access_token"]
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == settings.SEED_ADMIN_EMAIL

    logout_res = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout_res.status_code == 200

    audit_actions = list(db_session.scalars(select(AuditLog.action)).all())
    assert "AUTH_LOGIN_SUCCESS" in audit_actions
    assert "AUTH_LOGOUT" in audit_actions


def test_invalid_login_and_rate_limiting(client, db_session: Session) -> None:
    for _ in range(settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": settings.SEED_STAFF_EMAIL, "password": "WrongPassword123"},
        )
        assert res.status_code == 401

    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": settings.SEED_STAFF_EMAIL, "password": "WrongPassword123"},
    )
    assert blocked.status_code == 429

    failed_audits = list(
        db_session.scalars(select(AuditLog).where(AuditLog.action == "AUTH_LOGIN_FAILED")).all()
    )
    assert len(failed_audits) == settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS


def test_rbac_blocks_staff_from_admin_user_management(client) -> None:
    staff_login = client.post(
        "/api/v1/auth/login",
        json={"email": settings.SEED_STAFF_EMAIL, "password": settings.SEED_STAFF_PASSWORD},
    )
    assert staff_login.status_code == 200
    staff_token = staff_login.json()["access_token"]
    assert staff_login.json()["user"]["role"]["name"] == "STAFF"

    list_res = client.get("/api/v1/users", headers={"Authorization": f"Bearer {staff_token}"})
    assert list_res.status_code == 403

    create_res = client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "full_name": "Unauthorized Staff",
            "email": "unauth@kingelitearena.com",
            "password": "Password123!",
            "role_name": "STAFF",
        },
    )
    assert create_res.status_code == 403


def test_admin_can_create_update_deactivate_and_reset_staff_user(client) -> None:
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": settings.SEED_ADMIN_EMAIL, "password": settings.SEED_ADMIN_PASSWORD},
    )
    admin_token = admin_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    create_res = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "full_name": "Evening Desk Staff",
            "email": "evening.staff@kingelitearena.com",
            "phone": "9876543210",
            "password": "InitialPass@123",
            "role_name": "STAFF",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    user_id = created["id"]
    assert created["role"]["name"] == "STAFF"

    # Deactivate user -> login must fail with 403
    deactivate_res = client.patch(
        f"/api/v1/users/{user_id}",
        headers=headers,
        json={"is_active": False},
    )
    assert deactivate_res.status_code == 200
    assert deactivate_res.json()["is_active"] is False

    blocked_login = client.post(
        "/api/v1/auth/login",
        json={"email": "evening.staff@kingelitearena.com", "password": "InitialPass@123"},
    )
    assert blocked_login.status_code == 403

    # Reactivate & reset password
    client.patch(f"/api/v1/users/{user_id}", headers=headers, json={"is_active": True})
    reset_res = client.post(
        f"/api/v1/users/{user_id}/reset-password",
        headers=headers,
        json={"new_password": "ResetPass@456"},
    )
    assert reset_res.status_code == 200

    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "evening.staff@kingelitearena.com", "password": "ResetPass@456"},
    )
    assert new_login.status_code == 200
