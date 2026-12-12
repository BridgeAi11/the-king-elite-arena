from typing import Optional

import httpx

from app.core.config import settings
from app.integrations.biometric.base import (
    BiometricDeviceHealth,
    BiometricEnrollResult,
    BiometricProvider,
    BiometricVerifyResult,
)


class LocalBridgeBiometricProvider(BiometricProvider):
    """HTTP client provider talking to the standalone local biometric bridge service."""

    PROVIDER_NAME = "local_bridge"

    def __init__(
        self,
        bridge_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_seconds: float = 5.0,
    ) -> None:
        self.bridge_url = (bridge_url or settings.BIOMETRIC_BRIDGE_URL).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.BIOMETRIC_BRIDGE_API_KEY
        self.timeout_seconds = timeout_seconds

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-Bridge-API-Key"] = self.api_key
        return headers

    def enroll(
        self, *, customer_id: str, finger_label: str, device_code: Optional[str] = None
    ) -> BiometricEnrollResult:
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.post(
                    f"{self.bridge_url}/bridge/enroll",
                    headers=self._headers(),
                    json={
                        "customer_id": customer_id,
                        "finger_label": finger_label,
                        "device_code": device_code,
                    },
                )
            if resp.status_code >= 400:
                return BiometricEnrollResult(
                    success=False,
                    provider_name=self.PROVIDER_NAME,
                    device_id=device_code,
                    template_reference=None,
                    error_message=f"Bridge enroll failed ({resp.status_code}): {resp.text}",
                )
            body = resp.json()
            return BiometricEnrollResult(
                success=bool(body.get("success", True)),
                provider_name=self.PROVIDER_NAME,
                device_id=body.get("device_code") or device_code,
                template_reference=body.get("template_reference"),
                template_hash=body.get("template_hash"),
                error_message=body.get("error_message"),
            )
        except httpx.HTTPError as exc:
            return BiometricEnrollResult(
                success=False,
                provider_name=self.PROVIDER_NAME,
                device_id=device_code,
                template_reference=None,
                error_message=f"Local biometric bridge unreachable: {exc}",
            )

    def identify(
        self, *, device_id: Optional[str] = None, simulated_template_ref: Optional[str] = None
    ) -> BiometricVerifyResult:
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.post(
                    f"{self.bridge_url}/bridge/identify",
                    headers=self._headers(),
                    json={
                        "device_code": device_id,
                        "simulated_template_ref": simulated_template_ref,
                    },
                )
            if resp.status_code >= 400:
                return BiometricVerifyResult(
                    matched=False,
                    provider_name=self.PROVIDER_NAME,
                    device_id=device_id,
                    template_reference=None,
                    device_offline=resp.status_code == 503,
                    error_message=f"Bridge identify failed ({resp.status_code})",
                )
            body = resp.json()
            return BiometricVerifyResult(
                matched=bool(body.get("matched", False)),
                provider_name=self.PROVIDER_NAME,
                device_id=body.get("device_code") or device_id,
                template_reference=body.get("template_reference"),
                confidence_score=body.get("confidence_score"),
                device_offline=bool(body.get("device_offline", False)),
                error_message=body.get("error_message"),
            )
        except httpx.HTTPError as exc:
            return BiometricVerifyResult(
                matched=False,
                provider_name=self.PROVIDER_NAME,
                device_id=device_id,
                template_reference=None,
                device_offline=True,
                error_message=f"Local biometric bridge disconnected: {exc}",
            )

    def check_device_health(
        self, *, device_code: str, bridge_url: Optional[str] = None
    ) -> BiometricDeviceHealth:
        target_url = (bridge_url or self.bridge_url).rstrip("/")
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.get(
                    f"{target_url}/bridge/health",
                    headers=self._headers(),
                    params={"device_code": device_code},
                )
            if resp.status_code >= 400:
                return BiometricDeviceHealth(
                    device_code=device_code,
                    online=False,
                    provider_name=self.PROVIDER_NAME,
                    error_message=f"Bridge health HTTP {resp.status_code}",
                )
            body = resp.json()
            return BiometricDeviceHealth(
                device_code=device_code,
                online=bool(body.get("online", False)),
                provider_name=self.PROVIDER_NAME,
                firmware_version=body.get("firmware_version"),
                error_message=body.get("error_message"),
            )
        except httpx.HTTPError as exc:
            return BiometricDeviceHealth(
                device_code=device_code,
                online=False,
                provider_name=self.PROVIDER_NAME,
                error_message=f"Bridge unreachable: {exc}",
            )
