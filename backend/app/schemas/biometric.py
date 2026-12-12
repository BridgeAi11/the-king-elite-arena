from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Literal, Optional
import uuid

from pydantic import BaseModel, Field

from app.schemas.session import CheckoutPaymentInput

DeviceStatus = Literal["ONLINE", "OFFLINE", "DISCONNECTED", "MAINTENANCE", "INACTIVE"]


class BiometricDeviceCreate(BaseModel):
    device_code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=120)
    provider_name: str = Field(default="mock", max_length=64)
    bridge_url: Optional[str] = Field(default=None, max_length=255)
    location_label: Optional[str] = Field(default=None, max_length=120)
    status: DeviceStatus = "ONLINE"
    is_active: bool = True
    firmware_version: Optional[str] = Field(default=None, max_length=64)


class BiometricDeviceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    provider_name: Optional[str] = Field(default=None, max_length=64)
    bridge_url: Optional[str] = Field(default=None, max_length=255)
    location_label: Optional[str] = Field(default=None, max_length=120)
    status: Optional[DeviceStatus] = None
    is_active: Optional[bool] = None
    last_error_message: Optional[str] = Field(default=None, max_length=1000)
    firmware_version: Optional[str] = Field(default=None, max_length=64)


class BiometricDeviceHeartbeatRequest(BaseModel):
    device_code: str = Field(..., min_length=2, max_length=64)
    status: DeviceStatus = "ONLINE"
    error_message: Optional[str] = Field(default=None, max_length=1000)
    firmware_version: Optional[str] = Field(default=None, max_length=64)


class BiometricDeviceRead(BaseModel):
    id: uuid.UUID
    device_code: str
    name: str
    provider_name: str
    bridge_url: Optional[str] = None
    location_label: Optional[str] = None
    status: str
    is_active: bool
    last_heartbeat_at: Optional[datetime] = None
    last_error_message: Optional[str] = None
    firmware_version: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class BiometricDeviceHealthResponse(BaseModel):
    device_id: uuid.UUID
    device_code: str
    name: str
    provider_name: str
    status: str
    is_active: bool
    online: bool
    last_heartbeat_at: Optional[datetime] = None
    error_message: Optional[str] = None


class BiometricEnrollRequest(BaseModel):
    customer_id: uuid.UUID
    device_code: str = Field(default="DEV-VIRTUAL-SCANNER-01", max_length=64)
    finger_label: Literal[
        "RIGHT_THUMB",
        "RIGHT_INDEX",
        "LEFT_THUMB",
        "LEFT_INDEX",
        "OTHER",
    ] = "RIGHT_INDEX"
    consent_given: bool = True
    consent_type: Literal["BIOMETRIC", "NON_BIOMETRIC_ALTERNATIVE"] = "BIOMETRIC"
    simulated_template_ref: Optional[str] = Field(default=None, max_length=255)


class BiometricDeactivateRequest(BaseModel):
    reason: str = Field(default="Deactivated by administrator", min_length=3, max_length=500)


class BiometricIdentityRead(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    customer_code: str
    customer_name: str
    mobile_number: str
    provider_name: str
    device_id: Optional[str] = None
    template_reference: str
    has_template_hash: bool = False
    finger_label: Optional[str] = None
    consent_given: bool
    consent_type: str
    status: str
    registered_by: Optional[uuid.UUID] = None
    registered_by_name: Optional[str] = None
    registered_at: datetime
    revoked_at: Optional[datetime] = None


class BiometricVerifyRequest(BaseModel):
    device_code: str = Field(default="DEV-VIRTUAL-SCANNER-01", max_length=64)
    template_reference: str = Field(..., min_length=2, max_length=255)
    external_event_id: Optional[str] = Field(default=None, max_length=128)


class BiometricVerifyResponse(BaseModel):
    matched: bool
    verification_result: str
    customer_id: Optional[uuid.UUID] = None
    customer_code: Optional[str] = None
    customer_name: Optional[str] = None
    biometric_id: Optional[uuid.UUID] = None
    device_code: str
    device_offline: bool = False
    manual_fallback_recommended: bool = False
    confidence_score: Optional[float] = None
    message: str
    event_id: Optional[uuid.UUID] = None


class BiometricCheckInRequest(BaseModel):
    device_code: str = Field(default="DEV-VIRTUAL-SCANNER-01", max_length=64)
    template_reference: Optional[str] = Field(default=None, max_length=255)
    customer_id: Optional[uuid.UUID] = None
    booking_participant_id: Optional[uuid.UUID] = None
    sport_id: Optional[uuid.UUID] = None
    use_membership: bool = False
    customer_membership_id: Optional[uuid.UUID] = None
    manual_fallback: bool = False
    fallback_reason: Optional[str] = Field(default=None, max_length=500)
    capacity_override: bool = False
    capacity_override_reason: Optional[str] = Field(default=None, max_length=500)
    payment_override: bool = False
    payment_override_reason: Optional[str] = Field(default=None, max_length=500)
    external_event_id: Optional[str] = Field(default=None, max_length=128)
    notes: Optional[str] = Field(default=None, max_length=1000)


class BiometricCheckOutRequest(BaseModel):
    device_code: str = Field(default="DEV-VIRTUAL-SCANNER-01", max_length=64)
    template_reference: Optional[str] = Field(default=None, max_length=255)
    customer_id: Optional[uuid.UUID] = None
    session_id: Optional[uuid.UUID] = None
    action: Literal["COMPLETE", "PAUSE"] = "COMPLETE"
    manual_fallback: bool = False
    fallback_reason: Optional[str] = Field(default=None, max_length=500)
    external_event_id: Optional[str] = Field(default=None, max_length=128)
    reason: Optional[str] = Field(default=None, max_length=500)
    additional_payment: Optional[CheckoutPaymentInput] = None


class BridgeEventIngestRequest(BaseModel):
    external_event_id: str = Field(..., min_length=3, max_length=128)
    device_code: str = Field(..., min_length=2, max_length=64)
    template_reference: str = Field(..., min_length=2, max_length=255)
    action: Literal["VERIFY", "CHECK_IN", "CHECK_OUT"] = "VERIFY"
    confidence_score: Optional[float] = Field(default=0.99, ge=0.0, le=1.0)
    event_timestamp: Optional[datetime] = None


class BiometricEventRead(BaseModel):
    id: uuid.UUID
    external_event_id: Optional[str] = None
    device_id: Optional[uuid.UUID] = None
    device_code: Optional[str] = None
    biometric_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None
    customer_name: Optional[str] = None
    customer_code: Optional[str] = None
    playing_session_id: Optional[uuid.UUID] = None
    event_type: str
    verification_result: str
    provider_name: str
    template_reference: Optional[str] = None
    confidence_score: Optional[Decimal] = None
    processed_action: Optional[str] = None
    error_message: Optional[str] = None
    event_timestamp: datetime
    recorded_by: Optional[uuid.UUID] = None
    metadata_json: Dict[str, Any]
    created_at: datetime
