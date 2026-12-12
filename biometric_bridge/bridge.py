"""
Standalone Local Biometric Device Bridge Agent for The King Elite Arena.

Keeps manufacturer SDK communication, disconnection/reconnection recovery,
duplicate-event suppression, and authenticated FastAPI delivery independent of
the React frontend and FastAPI core domain logic.
"""

from abc import ABC, abstractmethod
import argparse
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import logging
import os
from pathlib import Path
import time
from typing import Deque, Dict, Optional
import uuid

import httpx

logger = logging.getLogger("biometric_bridge")


def _load_root_env_defaults() -> None:
    """Populate missing bridge env vars from project root .env when launched standalone."""
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if not env_file.is_file():
        return
    try:
        for raw_line in env_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key in ("BIOMETRIC_BRIDGE_API_KEY", "BIOMETRIC_DEVICE_CODE", "BACKEND_API_BASE_URL"):
                os.environ.setdefault(key, val)
    except OSError:
        pass


@dataclass(frozen=True)
class HardwareScanPayload:
    external_event_id: str
    device_code: str
    template_reference: str
    action: str  # VERIFY | CHECK_IN | CHECK_OUT
    confidence_score: float
    event_timestamp: datetime


class SDKAdapter(ABC):
    """Hardware-agnostic interface for fingerprint scanner vendor SDKs."""

    @abstractmethod
    def connect(self) -> bool:
        """Connect to physical USB / TCP fingerprint hardware SDK."""

    @abstractmethod
    def disconnect(self) -> None:
        """Close SDK session gracefully."""

    @abstractmethod
    def is_connected(self) -> bool:
        """Return whether hardware SDK link is healthy."""

    @abstractmethod
    def capture_enrollment(self, customer_id: str, finger_label: str) -> str:
        """Enroll template on scanner and return opaque template reference (never raw image)."""

    @abstractmethod
    def poll_scan(self) -> Optional[HardwareScanPayload]:
        """Poll or receive next verified template event from scanner."""


class MockSDKAdapter(SDKAdapter):
    """In-memory / development SDK simulator with explicit disconnect/reconnect fault injection."""

    def __init__(self, device_code: str = "DEV-VIRTUAL-SCANNER-01") -> None:
        self.device_code = device_code
        self._connected = False
        self._pending_scans: Deque[HardwareScanPayload] = deque()

    def connect(self) -> bool:
        self._connected = True
        logger.info("Connected MockSDKAdapter for device %s", self.device_code)
        return True

    def disconnect(self) -> None:
        self._connected = False
        logger.warning("MockSDKAdapter disconnected for device %s", self.device_code)

    def is_connected(self) -> bool:
        return self._connected

    def capture_enrollment(self, customer_id: str, finger_label: str) -> str:
        if not self._connected:
            raise ConnectionError(f"Scanner {self.device_code} is disconnected.")
        digest = hashlib.sha256(f"{customer_id}:{finger_label}:{uuid.uuid4().hex}".encode()).hexdigest()[:10]
        return f"BRIDGE-TPL-{finger_label.upper()}-{digest.upper()}"

    def queue_simulated_scan(
        self,
        *,
        template_reference: str,
        action: str = "CHECK_IN",
        external_event_id: Optional[str] = None,
        confidence_score: float = 0.99,
    ) -> HardwareScanPayload:
        payload = HardwareScanPayload(
            external_event_id=external_event_id or f"BRG-{uuid.uuid4().hex[:16]}",
            device_code=self.device_code,
            template_reference=template_reference,
            action=action,
            confidence_score=confidence_score,
            event_timestamp=datetime.now(timezone.utc),
        )
        self._pending_scans.append(payload)
        return payload

    def poll_scan(self) -> Optional[HardwareScanPayload]:
        if not self._connected:
            raise ConnectionError(f"Scanner {self.device_code} disconnected during scan poll.")
        if not self._pending_scans:
            return None
        return self._pending_scans.popleft()


class LocalBiometricBridge:
    """
    Resilient local biometric bridge orchestrator.

    - Manages hardware SDK connect/reconnect lifecycle.
    - Sends authenticated heartbeats and scan events to FastAPI backend.
    - Suppresses duplicate local events and passes external_event_id for backend idempotency.
    - Logs device errors cleanly.
    """

    def __init__(
        self,
        *,
        backend_base_url: Optional[str] = None,
        bridge_api_key: Optional[str] = None,
        sdk: Optional[SDKAdapter] = None,
        device_code: str = "DEV-VIRTUAL-SCANNER-01",
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self.backend_base_url = (
            backend_base_url or os.getenv("BACKEND_API_BASE_URL", "http://localhost:8000/api/v1")
        ).rstrip("/")
        self.bridge_api_key = (
            bridge_api_key if bridge_api_key is not None else os.getenv("BIOMETRIC_BRIDGE_API_KEY", "dev-bridge-secret-key")
        )
        self.device_code = device_code
        self.sdk = sdk or MockSDKAdapter(device_code=device_code)
        self._seen_event_ids: set[str] = set()
        self.error_log: list[Dict[str, str]] = []
        self._http_client = http_client

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "X-Bridge-API-Key": self.bridge_api_key,
        }

    def _post(self, path: str, json_body: dict) -> httpx.Response:
        if self._http_client is not None:
            return self._http_client.post(path, headers=self._headers(), json=json_body)
        with httpx.Client(base_url=self.backend_base_url, timeout=8.0) as client:
            return client.post(path, headers=self._headers(), json=json_body)

    def ensure_connected(self) -> bool:
        if self.sdk.is_connected():
            return True
        try:
            connected = self.sdk.connect()
            if connected:
                self.send_heartbeat(status_value="ONLINE")
            return connected
        except Exception as exc:
            self._record_error(f"SDK reconnect failed: {exc}")
            self.send_heartbeat(status_value="DISCONNECTED", error_message=str(exc))
            return False

    def _record_error(self, message: str) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "device_code": self.device_code,
            "error": message,
        }
        self.error_log.append(entry)
        logger.error("[%s] %s", self.device_code, message)

    def send_heartbeat(
        self,
        *,
        status_value: str = "ONLINE",
        error_message: Optional[str] = None,
    ) -> dict:
        resp = self._post(
            "/biometrics/devices/heartbeat",
            {
                "device_code": self.device_code,
                "status": status_value,
                "error_message": error_message,
                "firmware_version": "bridge-agent-1.0",
            },
        )
        resp.raise_for_status()
        return resp.json()

    def process_scan(self, scan: HardwareScanPayload) -> dict:
        if scan.external_event_id in self._seen_event_ids:
            return {
                "duplicate_suppressed_locally": True,
                "external_event_id": scan.external_event_id,
            }

        resp = self._post(
            "/biometrics/bridge/events",
            {
                "external_event_id": scan.external_event_id,
                "device_code": scan.device_code,
                "template_reference": scan.template_reference,
                "action": scan.action,
                "confidence_score": scan.confidence_score,
                "event_timestamp": scan.event_timestamp.isoformat(),
            },
        )
        resp.raise_for_status()
        self._seen_event_ids.add(scan.external_event_id)
        return resp.json()

    def poll_once(self) -> Optional[dict]:
        """Run a single connect -> poll -> forward cycle, recovering cleanly on disconnect."""
        if not self.ensure_connected():
            return None
        try:
            scan = self.sdk.poll_scan()
        except ConnectionError as exc:
            self._record_error(str(exc))
            self.sdk.disconnect()
            self.send_heartbeat(status_value="DISCONNECTED", error_message=str(exc))
            return None

        if scan is None:
            return None
        return self.process_scan(scan)


def run_bridge_daemon(
    poll_interval_seconds: float = 2.0,
    heartbeat_interval: float = 30.0,
    *,
    once: bool = False,
) -> None:
    _load_root_env_defaults()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    bridge = LocalBiometricBridge(
        device_code=os.getenv("BIOMETRIC_DEVICE_CODE", "DEV-VIRTUAL-SCANNER-01")
    )
    last_hb = 0.0
    logger.info(
        "Starting LocalBiometricBridge (%s) -> %s",
        bridge.device_code,
        bridge.backend_base_url,
    )
    while True:
        try:
            now = time.monotonic()
            if now - last_hb >= heartbeat_interval or once:
                if bridge.ensure_connected():
                    bridge.send_heartbeat(status_value="ONLINE")
                last_hb = now
            bridge.poll_once()
        except Exception as exc:
            bridge._record_error(f"Bridge loop error: {exc}")
            if once:
                raise
        if once:
            logger.info("Single bridge startup/poll cycle completed cleanly.")
            break
        time.sleep(poll_interval_seconds)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="biometric_bridge.bridge",
        description="Standalone Local Biometric Device Bridge for The King Elite Arena",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run a single connect, heartbeat, and poll cycle then exit.",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=2.0,
        help="Seconds between SDK scan polls in daemon mode (default: 2.0).",
    )
    args = parser.parse_args()
    run_bridge_daemon(poll_interval_seconds=args.poll_interval, once=args.once)


if __name__ == "__main__":
    main()
