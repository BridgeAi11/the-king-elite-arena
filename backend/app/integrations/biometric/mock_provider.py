import hashlib
from typing import Optional
import uuid

from app.integrations.biometric.base import (
    BiometricDeviceHealth,
    BiometricEnrollResult,
    BiometricProvider,
    BiometricVerifyResult,
)


class MockBiometricProvider(BiometricProvider):
    """
    Development mock biometric provider.

    Generates opaque template references and salted SHA-256 digests without
    ever storing raw fingerprint images or requiring physical USB scanners.
    """

    PROVIDER_NAME = "mock"

    @staticmethod
    def _hash_reference(reference: str) -> str:
        return hashlib.sha256(f"king-elite-bio-v1:{reference}".encode("utf-8")).hexdigest()

    def enroll(
        self,
        *,
        customer_id: str,
        finger_label: str,
        device_code: Optional[str] = None,
        custom_template_ref: Optional[str] = None,
    ) -> BiometricEnrollResult:
        ref = (
            custom_template_ref.strip()
            if custom_template_ref and custom_template_ref.strip()
            else f"MOCK-TPL-{customer_id[:8]}-{finger_label.upper()}-{uuid.uuid4().hex[:8]}"
        )
        return BiometricEnrollResult(
            success=True,
            provider_name=self.PROVIDER_NAME,
            device_id=device_code or "DEV-VIRTUAL-SCANNER-01",
            template_reference=ref,
            template_hash=self._hash_reference(ref),
        )

    def identify(
        self, *, device_id: Optional[str] = None, simulated_template_ref: Optional[str] = None
    ) -> BiometricVerifyResult:
        target_device = device_id or "DEV-VIRTUAL-SCANNER-01"
        if not simulated_template_ref or not simulated_template_ref.strip():
            return BiometricVerifyResult(
                matched=False,
                provider_name=self.PROVIDER_NAME,
                device_id=target_device,
                template_reference=None,
                error_message="No biometric template reference received from mock scanner.",
            )
        return BiometricVerifyResult(
            matched=True,
            provider_name=self.PROVIDER_NAME,
            device_id=target_device,
            template_reference=simulated_template_ref.strip(),
            confidence_score=0.985,
        )

    def check_device_health(
        self, *, device_code: str, bridge_url: Optional[str] = None
    ) -> BiometricDeviceHealth:
        return BiometricDeviceHealth(
            device_code=device_code,
            online=True,
            provider_name=self.PROVIDER_NAME,
            firmware_version="mock-v1.0.0",
        )
