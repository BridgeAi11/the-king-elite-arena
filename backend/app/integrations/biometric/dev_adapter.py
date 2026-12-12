from typing import Optional
import uuid

from app.integrations.biometric.base import (
    BiometricEnrollResult,
    BiometricProvider,
    BiometricVerifyResult,
)


class BiometricDevTestProvider(BiometricProvider):
    """
    Development/test biometric provider adapter.

    Does NOT talk to physical fingerprint hardware; simulates template reference
    matching using deterministic token references for local integration testing.
    Real manufacturer SDK/bridge implementation is scheduled for Phase 6.
    """

    PROVIDER_NAME = "biometric-dev-test-adapter"

    def enroll(self, *, customer_id: str, finger_label: str) -> BiometricEnrollResult:
        return BiometricEnrollResult(
            success=True,
            provider_name=self.PROVIDER_NAME,
            device_id="DEV-VIRTUAL-SCANNER-01",
            template_reference=f"DEV-TPL-{customer_id}-{finger_label.upper()}-{uuid.uuid4().hex[:8]}",
        )

    def identify(
        self, *, device_id: Optional[str] = None, simulated_template_ref: Optional[str] = None
    ) -> BiometricVerifyResult:
        if not simulated_template_ref:
            return BiometricVerifyResult(
                matched=False,
                provider_name=self.PROVIDER_NAME,
                device_id=device_id or "DEV-VIRTUAL-SCANNER-01",
                template_reference=None,
                error_message="No template reference provided to dev/test adapter.",
            )
        return BiometricVerifyResult(
            matched=True,
            provider_name=self.PROVIDER_NAME,
            device_id=device_id or "DEV-VIRTUAL-SCANNER-01",
            template_reference=simulated_template_ref,
            confidence_score=0.99,
        )
