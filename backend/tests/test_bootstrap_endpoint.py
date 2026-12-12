import json
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.auth import login_rate_limiter
from app.api.v1.bootstrap import bootstrap_rate_limiter
from app.core.config import settings
from app.core.database import get_db
from app.core.security import verify_password
from app.main import create_app
from app.models import Base
from app.models.auth import User
from app.models.system import AuditLog, SystemBootstrapState
from tests.conftest import ASGITestClient

STRONG_BOOTSTRAP_SECRET = "prod-bootstrap-secret-at-least-48-chars-long-9f3a7b"


@pytest.fixture()
def empty_client():
    bootstrap_rate_limiter.reset()
    login_rate_limiter.reset()
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    app = create_app()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    test_client = ASGITestClient(app)
    try:
        yield test_client, session
    finally:
        test_client.close()
        app.dependency_overrides.clear()
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
        bootstrap_rate_limiter.reset()
        login_rate_limiter.reset()


def test_bootstrap_disabled_when_secret_unset_or_weak(empty_client, monkeypatch):
    client, _ = empty_client
    payload = {
        "admin": {"email": "admin@kingelitearena.com", "password": "StrongAdmin#2026!Pass"},
        "staff": {"email": "staff@kingelitearena.com", "password": "StrongStaff#2026!Pass"},
    }

    monkeypatch.setattr(settings, "USER_BOOTSTRAP_SECRET", None)
    r_disabled = client.post("/api/v1/internal/bootstrap-users", json=payload)
    assert r_disabled.status_code == 404

    monkeypatch.setattr(settings, "USER_BOOTSTRAP_SECRET", "too-short-secret")
    r_weak = client.post(
        "/api/v1/internal/bootstrap-users",
        json=payload,
        headers={"X-Bootstrap-Secret": "too-short-secret"},
    )
    assert r_weak.status_code == 403


def test_bootstrap_unauthorized_and_rate_limited(empty_client, monkeypatch):
    client, db = empty_client
    monkeypatch.setattr(settings, "USER_BOOTSTRAP_SECRET", STRONG_BOOTSTRAP_SECRET)
    payload = {
        "admin": {"email": "admin@kingelitearena.com", "password": "StrongAdmin#2026!Pass"},
        "staff": {"email": "staff@kingelitearena.com", "password": "StrongStaff#2026!Pass"},
    }

    r_missing = client.post("/api/v1/internal/bootstrap-users", json=payload)
    assert r_missing.status_code == 401

    wrong_secret = "wrong-secret-value-that-must-not-be-logged"
    for _ in range(4):
        r_bad = client.post(
            "/api/v1/internal/bootstrap-users",
            json=payload,
            headers={"X-Bootstrap-Secret": wrong_secret},
        )
        assert r_bad.status_code == 401

    r_limited = client.post(
        "/api/v1/internal/bootstrap-users",
        json=payload,
        headers={"X-Bootstrap-Secret": wrong_secret},
    )
    assert r_limited.status_code == 429

    audits = db.scalars(
        select(AuditLog).where(AuditLog.action == "USER_BOOTSTRAP_UNAUTHORIZED")
    ).all()
    assert len(audits) == 5
    for entry in audits:
        assert wrong_secret not in json.dumps(entry.details)


def test_bootstrap_creates_missing_accounts_once_with_argon2_and_hides_secrets(empty_client, monkeypatch):
    client, db = empty_client
    monkeypatch.setattr(settings, "USER_BOOTSTRAP_SECRET", STRONG_BOOTSTRAP_SECRET)

    openapi = client.get("/openapi.json")
    assert "/api/v1/internal/bootstrap-users" not in openapi.text

    admin_pw = "ProdAdminStrong#2026!"
    staff_pw = "ProdStaffStrong#2026!"
    res = client.post(
        "/api/v1/internal/bootstrap-users",
        json={
            "admin": {
                "email": "arena.admin@kingelitearena.com",
                "full_name": "Arena Principal Admin",
                "password": admin_pw,
            },
            "staff": {
                "email": "arena.staff@kingelitearena.com",
                "full_name": "Arena Desk Staff",
                "password": staff_pw,
            },
        },
        headers={"X-Bootstrap-Secret": STRONG_BOOTSTRAP_SECRET},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "completed"
    assert body["permanently_disabled"] is True
    assert body["admin"] == {
        "email": "arena.admin@kingelitearena.com",
        "role": "ADMIN",
        "action": "created",
        "is_active": True,
    }
    assert body["staff"] == {
        "email": "arena.staff@kingelitearena.com",
        "role": "STAFF",
        "action": "created",
        "is_active": True,
    }
    raw_text = res.text
    assert admin_pw not in raw_text
    assert staff_pw not in raw_text
    assert "argon2" not in raw_text
    assert "password_hash" not in raw_text

    admin_user = db.scalar(select(User).where(User.email == "arena.admin@kingelitearena.com"))
    staff_user = db.scalar(select(User).where(User.email == "arena.staff@kingelitearena.com"))
    assert admin_user is not None and admin_user.password_hash.startswith("$argon2id$")
    assert staff_user is not None and staff_user.password_hash.startswith("$argon2id$")
    assert verify_password(admin_pw, admin_user.password_hash)
    assert verify_password(staff_pw, staff_user.password_hash)

    # Confirm actual JWT login & RBAC preservation
    login_admin = client.post(
        "/api/v1/auth/login",
        json={"email": "arena.admin@kingelitearena.com", "password": admin_pw},
    )
    assert login_admin.status_code == 200
    admin_token = login_admin.json()["access_token"]
    assert (
        client.get("/api/v1/users", headers={"Authorization": f"Bearer {admin_token}"}).status_code
        == 200
    )

    login_staff = client.post(
        "/api/v1/auth/login",
        json={"email": "arena.staff@kingelitearena.com", "password": staff_pw},
    )
    assert login_staff.status_code == 200
    staff_token = login_staff.json()["access_token"]
    assert (
        client.get("/api/v1/users", headers={"Authorization": f"Bearer {staff_token}"}).status_code
        == 403
    )

    # Second attempt MUST be permanently blocked with 410 Gone
    replay = client.post(
        "/api/v1/internal/bootstrap-users",
        json={
            "admin": {"email": "arena.admin@kingelitearena.com", "password": "AnotherStrong#2026!"},
        },
        headers={"X-Bootstrap-Secret": STRONG_BOOTSTRAP_SECRET},
    )
    assert replay.status_code == 410

    lock = db.scalar(select(SystemBootstrapState))
    assert lock is not None
    audits = db.scalars(select(AuditLog)).all()
    all_audit_json = json.dumps([a.details for a in audits])
    assert admin_pw not in all_audit_json
    assert staff_pw not in all_audit_json
    assert "$argon2" not in all_audit_json


def test_bootstrap_resets_seeded_accounts_and_prevents_duplicates(client, db_session: Session, monkeypatch):
    bootstrap_rate_limiter.reset()
    monkeypatch.setattr(settings, "USER_BOOTSTRAP_SECRET", STRONG_BOOTSTRAP_SECRET)

    # Attempting to pass a different ADMIN email when admin@kingelitearena.com already exists -> 409 + rollback
    conflict = client.post(
        "/api/v1/internal/bootstrap-users",
        json={
            "admin": {"email": "different-admin@kingelitearena.com", "password": "StrongAdmin#2026!Pass"},
            "staff": {"email": "staff@kingelitearena.com", "password": "StrongStaff#2026!Pass"},
        },
        headers={"X-Bootstrap-Secret": STRONG_BOOTSTRAP_SECRET},
    )
    assert conflict.status_code == 409
    assert db_session.scalar(select(SystemBootstrapState)) is None
    assert len(db_session.scalars(select(User)).all()) == 2

    # Attempting role confusion (existing STAFF email under admin) -> 409 + rollback
    role_mismatch = client.post(
        "/api/v1/internal/bootstrap-users",
        json={
            "admin": {"email": "staff@kingelitearena.com", "password": "StrongAdmin#2026!Pass"},
        },
        headers={"X-Bootstrap-Secret": STRONG_BOOTSTRAP_SECRET},
    )
    assert role_mismatch.status_code == 409
    assert db_session.scalar(select(SystemBootstrapState)) is None

    # Supplying the existing seeded emails rotates both passwords cleanly once
    new_admin_pw = "RotatedProdAdmin#2026!"
    new_staff_pw = "RotatedProdStaff#2026!"
    ok = client.post(
        "/api/v1/internal/bootstrap-users",
        json={
            "admin": {"email": "admin@kingelitearena.com", "password": new_admin_pw},
            "staff": {"email": "staff@kingelitearena.com", "password": new_staff_pw},
        },
        headers={"X-Bootstrap-Secret": STRONG_BOOTSTRAP_SECRET},
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["admin"]["action"] == "password_reset"
    assert data["staff"]["action"] == "password_reset"
    assert len(db_session.scalars(select(User)).all()) == 2

    # Old dev passwords no longer work; new Argon2 passwords do
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "admin@kingelitearena.com", "password": settings.SEED_ADMIN_PASSWORD},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "admin@kingelitearena.com", "password": new_admin_pw},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "staff@kingelitearena.com", "password": new_staff_pw},
        ).status_code
        == 200
    )

    # Subsequent attempt permanently blocked
    replay = client.post(
        "/api/v1/internal/bootstrap-users",
        json={
            "admin": {"email": "admin@kingelitearena.com", "password": "AnotherNewAdmin#2026!"},
        },
        headers={"X-Bootstrap-Secret": STRONG_BOOTSTRAP_SECRET},
    )
    assert replay.status_code == 410
