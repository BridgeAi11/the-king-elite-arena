from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class BiometricEnrollResult:
    success: bool
    provider_name: str
    device_id: Optional[str]
    template_reference: Optional[str]
    template_hash: Optional[str] = None
    error_message: Optional[str] = None


@dataclass(frozen=True)
class BiometricVerifyResult:
    matched: bool
    provider_name: str
    device_id: Optional[str]
    template_reference: Optional[str]
    confidence_score: Optional[float] = None
    device_offline: bool = False
    error_message: Optional[str] = None


@dataclass(frozen=True)
class BiometricDeviceHealth:
    device_code: str
    online: bool
    provider_name: str
    firmware_version: Optional[str] = None
    error_message: Optional[str] = None


class BiometricProvider(ABC):
    """Provider abstraction for physical fingerprint SDKs and local biometric bridge."""

    @abstractmethod
    def enroll(
        self, *, customer_id: str, finger_label: str, device_code: Optional[str] = None
    ) -> BiometricEnrollResult:
        """Capture and enroll a secure template reference on the biometric device/bridge."""

    @abstractmethod
    def identify(
        self, *, device_id: Optional[str] = None, simulated_template_ref: Optional[str] = None
    ) -> BiometricVerifyResult:
        """Capture a live fingerprint scan and return matching device template reference."""

    def check_device_health(
        self, *, device_code: str, bridge_url: Optional[str] = None
    ) -> BiometricDeviceHealth:
        """Return connectivity status for a biometric scanner device."""
        return BiometricDeviceHealth(
            device_code=device_code,
            online=True,
            provider_name=getattr(self, "PROVIDER_NAME", "unknown"),
        )
