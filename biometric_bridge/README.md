# Local Biometric Device Bridge

Independent local service connecting physical fingerprint scanner SDKs (via `SDKAdapter`) to the FastAPI backend without coupling hardware drivers to the React frontend.

## Responsibilities
- Abstracts vendor SDK calls behind `SDKAdapter` (`MockSDKAdapter` provided for development)
- Maintains scanner connection & automatic reconnection on disconnect
- Publishes authenticated device heartbeats (`POST /api/v1/biometrics/devices/heartbeat`)
- Sends fingerprint verification / check-in / check-out events (`POST /api/v1/biometrics/bridge/events`) using `X-Bridge-API-Key`
- Suppresses duplicate local events and includes `external_event_id` for backend idempotency

## Environment Variables
- `BACKEND_API_BASE_URL` (default: `http://localhost:8000/api/v1`)
- `BIOMETRIC_BRIDGE_API_KEY` (must match backend `BIOMETRIC_BRIDGE_API_KEY`, default: `dev-bridge-secret-key`)
- `BIOMETRIC_DEVICE_CODE` (default: `DEV-VIRTUAL-SCANNER-01`)

## Run Standalone
```bash
cd "c:\Projects\The King Elite Arena"
backend\.venv\Scripts\python.exe -m biometric_bridge.bridge
```

> Note: Real physical scanner drivers (ZKTeco, Mantra MFS100, SecuGen, etc.) are implemented by subclassing `SDKAdapter`. No physical scanner hardware is claimed until tested with target device hardware.
