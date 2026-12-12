# The King Elite Arena — Sports Facility Management System

Production-oriented Sports Facility Management System for shared **Badminton** and **Pickleball** courts with flexible player entry, individual playing-hour tracking, group bookings, memberships, counter payments, overtime management, and biometric integration.

> **Core Business Model:** Shared sport-level facility capacity — bookings are **never** assigned to a `court_id`. Staff and Admins manage all bookings and counter operations internally (no customer self-booking portal).

## Architecture Overview

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, React Router, Axios, React Query, Lucide Icons, Recharts
- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, PyJWT, Argon2 (`pwdlib`)
- **Database:** PostgreSQL 16 (19 normalized tables with UUID primary keys, foreign keys, check constraints, and atomic transactions)
- **Integrations (Abstracted):**
  - Biometric fingerprint device SDK / local bridge (`app/integrations/biometric/`)
  - SMS & WhatsApp notifications (`app/integrations/notification/`)
- **Infrastructure:** Docker & Docker Compose

## Monorepo Structure

```text
.
├── backend/
│   ├── alembic/                 # PostgreSQL database migrations (all 19 tables)
│   ├── app/
│   │   ├── api/                 # FastAPI dependencies & versioned REST endpoints
│   │   ├── core/                # Settings, DB session, JWT/Argon2 security, rate limiter
│   │   ├── integrations/        # Biometric & notification provider abstractions
│   │   ├── models/              # SQLAlchemy ORM models (19 tables)
│   │   ├── repositories/        # Data-access layer
│   │   ├── schemas/             # Pydantic request/response contracts
│   │   ├── services/            # Business logic services
│   │   ├── main.py              # FastAPI application entrypoint
│   │   └── seed.py              # Idempotent development seed script
│   ├── tests/                   # Pytest suite
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/          # ProtectedRoute, ConfirmDialog, EmptyState, StatusBadge
│   │   ├── context/             # AuthContext, ToastContext
│   │   ├── features/            # Domain-specific feature modals/components
│   │   ├── hooks/               # Custom hooks (useAuth)
│   │   ├── layouts/             # AdminLayout (14-item sidebar), StaffLayout
│   │   ├── pages/               # Login, Admin & Staff dashboards, Staff Management
│   │   ├── services/            # Axios client & API services
│   │   ├── types/               # TypeScript contracts
│   │   └── utils/               # Formatting & error extraction helpers
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml
├── .env.example
└── README.md
```

## Quick Start (Docker Compose)

1. Copy `.env.example` to `.env` and update `SECRET_KEY` and passwords before production use:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL, Backend, and Frontend:
   ```bash
   docker compose up --build
   ```
3. Access the applications:
   - Frontend Portal: `http://localhost:5173`
   - Backend Swagger Docs: `http://localhost:8000/docs`
   - Health Check: `http://localhost:8000/api/v1/health`

## Local Development Setup

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Default Development Accounts (from `.env.example`)
- **Admin:** `admin@kingelitearena.com` / `Admin@12345`
- **Staff:** `staff@kingelitearena.com` / `Staff@12345`

## Database Backup Strategy

For production PostgreSQL deployments:
- Schedule automated daily logical backups with `pg_dump -Fc -d sports_facility -f backup_$(date +%F).dump` stored off-host in encrypted object storage.
- Enable PostgreSQL WAL archiving for point-in-time recovery (PITR).
- Test restore procedures regularly with `pg_restore` against a staging database before applying schema migrations.

## Incremental Build Phases

- **Phase 1 (Completed):** Monorepo setup, 19-table PostgreSQL schema & migration, JWT + Argon2 auth, login rate limiting, Admin/Staff RBAC, Staff account management, and role-protected frontend layouts.
- **Phase 2 (Completed):**
  - Customer CRUD, search by name/phone/customer ID/booking ID, duplicate mobile detection & profile reuse, controlled profile merge workflow, and 360° customer history (`/api/v1/customers`).
  - Admin-only Sports & Pricing configuration with Decimal monetary calculations, minimum billable durations, billing increments, and effective dates (`/api/v1/sports`, `/api/v1/pricing`).
  - Shared-facility Individual & Group bookings without `court_id`, concurrent `BK-YYYY-NNNNNN` reference generation via `booking_sequences`, variable participant durations, participant add/edit/remove before session start, and cancellation (`/api/v1/bookings`).
- **Phase 3 (Completed):**
  - Independent playing sessions with UTC server timestamps, `Asia/Kolkata` display, and drift-free live browser timers (`/api/v1/sessions`).
  - Pause/resume cycles preserving remaining playing allowance without counting out-of-facility time, plus admin-configurable re-entry & expiry policies.
  - Concurrency-safe sport-level shared facility occupancy (`SELECT ... FOR UPDATE` + atomic SQL updates), admin capacity overrides with mandatory reason, overtime detection, immutable attendance history, and audited manual corrections (`/api/v1/attendance`, `/api/v1/facility`).
- **Phase 4 (Completed):**
  - Sport-specific Membership Plans (`Badminton` & `Pickleball`) with historical purchase snapshot isolation (`/api/v1/membership-plans`).
  - Individual Customer Membership Wallets (`ACTIVE`, `EXPIRED`, `EXHAUSTED`, `CANCELLED`, `PENDING_PAYMENT`), strict individual ownership (no cross-customer sharing), and atomic session-deduction ledger (`SELECT ... FOR UPDATE` + `uq_membership_tx_session_deduct` partial unique index) integrated with Phase 3 check-in/check-out & overtime charging (`/api/v1/memberships`, `/api/v1/customers/{id}/memberships`).
  - Counter Payment Management supporting Cash & explicit UPI/GPay verification, idempotency-key duplicate prevention, overpayment guards, partial payments, and Admin-only audited refunds (`/api/v1/payments`).
  - Immutable Itemized Invoices (`INV-YYYY-NNNNNN`) with printable HTML view (`/api/v1/invoices`, `/api/v1/invoices/{id}/print`) and Admin Revenue & Financial Reports with Recharts visualizations (`/api/v1/reports`).
- **Phase 5 (Completed):**
  - Provider-abstracted Biometric Integration (`BiometricProvider`, `MockBiometricProvider`, `LocalBridgeBiometricProvider`) storing only opaque template references and salted SHA-256 digests (never raw fingerprint images), with registered device health tracking (`/api/v1/biometrics/devices`), Admin enrollment & deactivation (`/api/v1/biometrics/enroll`, `/identities`), verification, Staff biometric check-in/check-out + manual fallback (`/api/v1/biometrics/check-in`, `/check-out`), and immutable event logs (`/api/v1/biometrics/events`).
  - Standalone Local Biometric Device Bridge (`biometric_bridge/bridge.py`) independent of the React frontend, handling SDK disconnect/reconnect recovery, local & server-side duplicate suppression, heartbeats, and `X-Bridge-API-Key` authenticated scan event forwarding.
  - SMS & WhatsApp Notification Management (`MockSMSProvider`, `MockWhatsAppProvider`) with env-variable credentials, Admin-configurable templates & channel settings, automated non-blocking triggers (booking confirm/cancel, membership purchase, payment receipt, invoice), idempotent expiry & low-balance reminders (`/api/v1/notifications/run-reminders`), and failed delivery retry (`/api/v1/notifications/{id}/retry`).
- **Phase 6:** Physical scanner SDK hardware testing, live SMS/WhatsApp provider credentials, audit log viewer UI, and end-to-end hardening.
