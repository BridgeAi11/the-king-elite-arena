"""Safe production user inspection, duplicate-free bootstrap, and Argon2 password reset CLI."""

from __future__ import annotations

import argparse
from getpass import getpass
import os
import sys
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.auth import Role, User
from app.repositories.audit_repository import AuditRepository
from app.seed import DEFAULT_ROLES

WEAK_DEV_PASSWORDS = {"Admin@12345", "Staff@12345", "password", "12345678", "changeme"}


def _hash_scheme(password_hash: str) -> str:
    if "$" in password_hash:
        parts = password_hash.split("$")
        if len(parts) > 1 and parts[1]:
            return parts[1]
    return "unknown"


def _validate_password(password: str, *, min_length: int = 12, allow_weak: bool = False) -> None:
    if not allow_weak and password in WEAK_DEV_PASSWORDS:
        raise ValueError("Refusing weak default/development password in production.")
    if len(password) < min_length or len(password) > 128:
        raise ValueError(f"Password must be between {min_length} and 128 characters.")


def ensure_roles(db: Session) -> Dict[str, Role]:
    """Ensure ADMIN and STAFF roles exist while preserving existing role permissions."""
    roles_by_name: Dict[str, Role] = {}
    for role_data in DEFAULT_ROLES:
        role = db.scalar(select(Role).where(Role.name == role_data["name"]))
        if role is None:
            role = Role(**role_data)
            db.add(role)
            db.flush()
        roles_by_name[role.name] = role
    return roles_by_name


def inspect_auth_accounts(db: Session) -> Dict[str, Any]:
    """Return non-sensitive Admin/Staff inventory without exposing password hashes or secrets."""
    roles = list(db.scalars(select(Role).order_by(Role.name.asc())).all())
    users = list(
        db.scalars(select(User).options(joinedload(User.role)).order_by(User.created_at.asc())).all()
    )

    admin_accounts: List[Dict[str, Any]] = []
    staff_accounts: List[Dict[str, Any]] = []
    for user in users:
        role_name = user.role.name if user.role else "UNKNOWN"
        item = {
            "email": user.email,
            "full_name": user.full_name,
            "role": role_name,
            "is_active": user.is_active,
            "hash_algorithm": _hash_scheme(user.password_hash),
        }
        if role_name == "ADMIN":
            admin_accounts.append(item)
        elif role_name == "STAFF":
            staff_accounts.append(item)

    return {
        "roles": [
            {"name": role.name, "permission_groups": sorted((role.permissions or {}).keys())}
            for role in roles
        ],
        "admin_accounts": admin_accounts,
        "staff_accounts": staff_accounts,
        "has_active_admin": any(acc["is_active"] for acc in admin_accounts),
        "has_active_staff": any(acc["is_active"] for acc in staff_accounts),
    }


def bootstrap_accounts(
    db: Session,
    *,
    admin_email: str,
    admin_name: str,
    admin_password: str,
    staff_email: str,
    staff_name: str,
    staff_password: str,
    allow_weak_passwords: bool = False,
) -> Dict[str, List[str]]:
    """Create missing Admin and/or Staff account using Argon2 without duplicating existing users."""
    roles_by_name = ensure_roles(db)
    audit = AuditRepository(db)

    normalized_admin_email = admin_email.lower().strip()
    normalized_staff_email = staff_email.lower().strip()
    if normalized_admin_email == normalized_staff_email:
        raise ValueError("Admin and Staff email addresses must be distinct.")

    existing_admins = list(
        db.scalars(select(User).join(User.role).where(Role.name == "ADMIN")).all()
    )
    existing_staff = list(
        db.scalars(select(User).join(User.role).where(Role.name == "STAFF")).all()
    )

    created: List[str] = []
    skipped: List[str] = []

    if existing_admins or db.scalar(select(User).where(User.email == normalized_admin_email)) is not None:
        skipped.append("ADMIN (already exists)")
    else:
        _validate_password(
            admin_password,
            min_length=8 if allow_weak_passwords else 12,
            allow_weak=allow_weak_passwords,
        )
        admin_user = User(
            full_name=admin_name.strip(),
            email=normalized_admin_email,
            password_hash=hash_password(admin_password),
            role_id=roles_by_name["ADMIN"].id,
            is_active=True,
        )
        db.add(admin_user)
        db.flush()
        audit.create(
            action="USER_CREATED",
            resource_type="user",
            resource_id=str(admin_user.id),
            actor_user_id=None,
            actor_role="SYSTEM_CLI",
            details={"email": admin_user.email, "role": "ADMIN", "source": "manage_users.bootstrap"},
        )
        created.append(admin_user.email)

    if existing_staff or db.scalar(select(User).where(User.email == normalized_staff_email)) is not None:
        skipped.append("STAFF (already exists)")
    else:
        _validate_password(
            staff_password,
            min_length=8 if allow_weak_passwords else 12,
            allow_weak=allow_weak_passwords,
        )
        staff_user = User(
            full_name=staff_name.strip(),
            email=normalized_staff_email,
            password_hash=hash_password(staff_password),
            role_id=roles_by_name["STAFF"].id,
            is_active=True,
        )
        db.add(staff_user)
        db.flush()
        audit.create(
            action="USER_CREATED",
            resource_type="user",
            resource_id=str(staff_user.id),
            actor_user_id=None,
            actor_role="SYSTEM_CLI",
            details={"email": staff_user.email, "role": "STAFF", "source": "manage_users.bootstrap"},
        )
        created.append(staff_user.email)

    db.commit()
    return {"created": created, "skipped": skipped}


def reset_account_password(
    db: Session,
    *,
    email: str,
    new_password: str,
    activate: bool = False,
    allow_weak_passwords: bool = False,
) -> User:
    """Securely rotate password for an existing Admin or Staff user using Argon2."""
    normalized_email = email.lower().strip()
    user = db.scalar(
        select(User).options(joinedload(User.role)).where(User.email == normalized_email)
    )
    if user is None:
        raise ValueError(f"No user found with email '{normalized_email}'.")

    _validate_password(
        new_password,
        min_length=8 if allow_weak_passwords else 12,
        allow_weak=allow_weak_passwords,
    )
    user.password_hash = hash_password(new_password)
    if activate:
        user.is_active = True

    AuditRepository(db).create(
        action="USER_PASSWORD_RESET",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=None,
        actor_role="SYSTEM_CLI",
        details={
            "target_email": user.email,
            "role": user.role.name if user.role else "UNKNOWN",
            "method": "cli_reset",
            "activated": activate,
        },
    )
    db.commit()
    return user


def _prompt_password(label: str, env_var: str) -> str:
    env_val = os.getenv(env_var)
    if env_val is not None:
        return env_val
    first = getpass(f"Enter password for {label}: ")
    confirm = getpass(f"Confirm password for {label}: ")
    if first != confirm:
        raise ValueError("Passwords do not match.")
    return first


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.manage_users",
        description="Inspect or safely manage Admin and Staff accounts without exposing hashes.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("check", help="Verify Admin and Staff accounts exist without exposing secrets.")

    boot_parser = subparsers.add_parser(
        "bootstrap",
        help="Create missing Admin and/or Staff account using Argon2 without duplicating users.",
    )
    boot_parser.add_argument("--admin-email", default=settings.SEED_ADMIN_EMAIL)
    boot_parser.add_argument("--admin-name", default=settings.SEED_ADMIN_NAME)
    boot_parser.add_argument("--staff-email", default=settings.SEED_STAFF_EMAIL)
    boot_parser.add_argument("--staff-name", default=settings.SEED_STAFF_NAME)
    boot_parser.add_argument("--allow-weak-passwords", action="store_true")

    reset_parser = subparsers.add_parser(
        "reset-password",
        help="Rotate password for an existing Admin or Staff user using Argon2.",
    )
    reset_parser.add_argument("--email", required=True)
    reset_parser.add_argument("--activate", action="store_true")
    reset_parser.add_argument("--allow-weak-passwords", action="store_true")

    args = parser.parse_args(argv)

    with SessionLocal() as db:
        if args.command == "check":
            summary = inspect_auth_accounts(db)
            print("Roles:", [r["name"] for r in summary["roles"]])
            print("Admin accounts:", summary["admin_accounts"])
            print("Staff accounts:", summary["staff_accounts"])
            print(
                f"Status: active_admin={summary['has_active_admin']} active_staff={summary['has_active_staff']}"
            )
            return 0 if (summary["has_active_admin"] and summary["has_active_staff"]) else 2

        if args.command == "bootstrap":
            summary = inspect_auth_accounts(db)
            admin_pw = ""
            staff_pw = ""
            if not summary["admin_accounts"]:
                admin_pw = _prompt_password("Admin", "SEED_ADMIN_PASSWORD")
            if not summary["staff_accounts"]:
                staff_pw = _prompt_password("Staff", "SEED_STAFF_PASSWORD")
            result = bootstrap_accounts(
                db,
                admin_email=args.admin_email,
                admin_name=args.admin_name,
                admin_password=admin_pw,
                staff_email=args.staff_email,
                staff_name=args.staff_name,
                staff_password=staff_pw,
                allow_weak_passwords=args.allow_weak_passwords,
            )
            print(f"Bootstrap complete: created={result['created']}, skipped={result['skipped']}")
            return 0

        if args.command == "reset-password":
            new_pw = _prompt_password(args.email, "NEW_PASSWORD")
            user = reset_account_password(
                db,
                email=args.email,
                new_password=new_pw,
                activate=args.activate,
                allow_weak_passwords=args.allow_weak_passwords,
            )
            print(
                f"Password reset complete for {user.email} (role={user.role.name if user.role else 'UNKNOWN'}, "
                f"active={user.is_active}, scheme={_hash_scheme(user.password_hash)})"
            )
            return 0

    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
