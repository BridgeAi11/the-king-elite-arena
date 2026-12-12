# The King Elite Arena – Production Deployment, Security & Hardware Readiness Guide

## 1. Pre-Deployment Checklist
- Copy `.env.prod.example` to `.env.prod` and generate strong secrets for `SECRET_KEY`, `POSTGRES_PASSWORD`, and `BIOMETRIC_BRIDGE_API_KEY`.
- **Do NOT use development seed credentials (`Admin@12345` / `Staff@12345`) in production.** Create initial Admin/Staff accounts and rotate passwords immediately via `/api/v1/auth/change-password`.
- Configure explicit `CORS_ORIGINS` (HTTPS origins only) and terminate TLS/HTTPS at a reverse proxy (Caddy/Nginx/Cloudflare) in front of ports `8000` and `8080`.
- Keep PostgreSQL port `5432` closed to public networks (`docker-compose.prod.yml` binds only internal Docker networking).

## 2. Production Startup & Database Migration Procedure
```bash
# Validate compose configuration
docker compose --env-file .env.prod -f docker-compose.prod.yml config

# Build & start production containers (runs alembic upgrade head before uvicorn starts)
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build

# Verify migrations and health
docker exec sfm_backend_prod alembic current
docker compose -f docker-compose.prod.yml ps
```
> When upgrading later: take a PostgreSQL backup first (`scripts/backup_postgres.sh`), pull code, then run `docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build` (which executes `alembic upgrade head` automatically).

## 3. PostgreSQL Backup & Restore
- **Linux/macOS Backup:** `./scripts/backup_postgres.sh`
- **Windows PowerShell Backup:**
  ```powershell
  New-Item -ItemType Directory -Force backups | Out-Null
  docker exec sfm_postgres_prod pg_dump -Fc -U sfm_app -d sports_facility | Set-Content -AsByteStream backups\sports_facility_$(Get-Date -Format yyyyMMdd_HHmmss).dump
  ```
- **Restore (Linux/macOS):** `./scripts/restore_postgres.sh backups/<file>.dump`
- **Schedule daily off-host encrypted backups** and enable PostgreSQL WAL archiving for point-in-time recovery.

## 4. Real Biometric Hardware Integration Readiness
- **Provider Interface:** `backend/app/integrations/biometric/base.py` (`BiometricProvider`: `enroll`, `identify`, `check_device_health`).
- **Vendor SDK Integration:** Subclass `biometric_bridge/bridge.py:SDKAdapter` (`connect`, `disconnect`, `is_connected`, `capture_enrollment`, `poll_scan`) for the target fingerprint SDK (ZKTeco, SecuGen, Mantra, etc.). **Store only opaque template references and salted hashes — never store raw fingerprint images.**
- **Local Bridge Installation & Auth:** Install Python 3.12 + vendor SDK DLL/driver on the front-desk Windows/Linux host, set `BACKEND_API_BASE_URL`, `BIOMETRIC_BRIDGE_API_KEY`, and `BIOMETRIC_DEVICE_CODE`, and run `python -m biometric_bridge.bridge`. Authenticate bridge requests via `X-Bridge-API-Key`.
- **Health Monitoring & Fallback:** Bridge reports heartbeats to `/api/v1/biometrics/devices/heartbeat`; if a scanner disconnects, backend flags `DEVICE_OFFLINE` (`503`) and front-desk Staff switch to Manual Check-In/Check-Out Fallback with mandatory audit reason.
- **Physical Testing Procedure (Before Live Pilot):** Register physical `device_code` in `/admin/biometrics`, start `biometric_bridge`, confirm `ONLINE` heartbeat, enroll 2 test users with consent, verify live check-in/check-out, unplug scanner USB to confirm `DISCONNECTED` alert + manual fallback, reconnect scanner and confirm automatic recovery. *(Note: Not yet verified on physical hardware until tested with the actual target scanner.)*

## 5. Connecting Real SMS / WhatsApp Providers
- Implement `NotificationProvider` (`backend/app/integrations/notification/base.py`) for your chosen provider (e.g., Twilio, MSG91, Meta Cloud WhatsApp API) and wire it into `get_notification_provider()`.
- Supply API credentials strictly via environment variables (`SMS_API_KEY`, `WHATSAPP_API_KEY`, `NOTIFICATION_SENDER_ID`). Never commit API keys or store them in database tables.
