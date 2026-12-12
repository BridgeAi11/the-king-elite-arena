from typing import Optional

from app.core.config import settings
from app.integrations.biometric.base import BiometricProvider
from app.integrations.biometric.bridge_provider import LocalBridgeBiometricProvider
from app.integrations.biometric.dev_adapter import BiometricDevTestProvider
from app.integrations.biometric.mock_provider import MockBiometricProvider


def get_biometric_provider(
    provider_name: Optional[str] = None,
    bridge_url: Optional[str] = None,
) -> BiometricProvider:
    """Resolve configured biometric provider (mock, local_bridge, or dev adapter)."""
    selected = (provider_name or settings.BIOMETRIC_PROVIDER or "mock").strip().lower()
    if selected in ("local_bridge", "bridge"):
        return LocalBridgeBiometricProvider(bridge_url=bridge_url)
    if selected in ("dev", "biometric-dev-test-adapter", "noop"):
        return BiometricDevTestProvider()
    return MockBiometricProvider()
