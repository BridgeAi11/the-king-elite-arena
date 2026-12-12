import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import verify_password
from app.manage_users import (
    bootstrap_accounts,
    inspect_auth_accounts,
    reset_account_password,
)
from app.models import Base
from app.models.auth import User
from app.models.system import AuditLog


@pytest.fixture()
def empty_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_bootstrap_creates_argon2_accounts_without_duplicates(empty_db):
    before = inspect_auth_accounts(empty_db)
    assert before["has_active_admin"] is False
    assert before["has_active_staff"] is False

    # Weak dev default passwords are rejected when allow_weak_passwords=False
    with pytest.raises(ValueError, match="weak default"):
        bootstrap_accounts(
            empty_db,
            admin_email="admin@kingelitearena.com",
            admin_name="Facility Admin",
            admin_password="Admin@12345",
            staff_email="staff@kingelitearena.com",
            staff_name="Front Desk Staff",
            staff_password="Staff@12345",
        )
    empty_db.rollback()

    res1 = bootstrap_accounts(
        empty_db,
        admin_email="admin@kingelitearena.com",
        admin_name="Facility Admin",
        admin_password="StrongAdmin#2026!Pass",
        staff_email="staff@kingelitearena.com",
        staff_name="Front Desk Staff",
        staff_password="StrongStaff#2026!Pass",
    )
    assert res1["created"] == ["admin@kingelitearena.com", "staff@kingelitearena.com"]
    assert res1["skipped"] == []

    summary = inspect_auth_accounts(empty_db)
    assert summary["has_active_admin"] is True
    assert summary["has_active_staff"] is True
    assert summary["admin_accounts"][0]["hash_algorithm"] == "argon2id"
    assert summary["staff_accounts"][0]["hash_algorithm"] == "argon2id"
    assert "password_hash" not in summary["admin_accounts"][0]

    # Re-running bootstrap with different emails still prevents duplicate ADMIN/STAFF creation
    res2 = bootstrap_accounts(
        empty_db,
        admin_email="other-admin@kingelitearena.com",
        admin_name="Second Admin",
        admin_password="AnotherStrongAdmin#2026",
        staff_email="other-staff@kingelitearena.com",
        staff_name="Second Staff",
        staff_password="AnotherStrongStaff#2026",
    )
    assert res2["created"] == []
    assert len(res2["skipped"]) == 2
    assert len(empty_db.scalars(select(User)).all()) == 2


def test_reset_account_password_uses_argon2_and_audits(empty_db):
    bootstrap_accounts(
        empty_db,
        admin_email="admin@kingelitearena.com",
        admin_name="Facility Admin",
        admin_password="InitialAdmin#2026!Pass",
        staff_email="staff@kingelitearena.com",
        staff_name="Front Desk Staff",
        staff_password="InitialStaff#2026!Pass",
    )

    admin = empty_db.scalar(select(User).where(User.email == "admin@kingelitearena.com"))
    assert admin is not None
    admin.is_active = False
    empty_db.commit()

    updated = reset_account_password(
        empty_db,
        email="ADMIN@KingEliteArena.com ",
        new_password="RotatedAdmin#2026!Pass",
        activate=True,
    )
    assert updated.is_active is True
    assert updated.password_hash.startswith("$argon2id$")
    assert verify_password("RotatedAdmin#2026!Pass", updated.password_hash) is True
    assert verify_password("InitialAdmin#2026!Pass", updated.password_hash) is False

    audit = empty_db.scalar(
        select(AuditLog).where(AuditLog.action == "USER_PASSWORD_RESET")
    )
    assert audit is not None
    assert audit.details["target_email"] == "admin@kingelitearena.com"
    assert audit.details["activated"] is True
