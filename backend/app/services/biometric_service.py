from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.biometric.factory import get_biometric_provider
from app.models.auth import User
from app.models.biometric import BiometricDevice, BiometricEvent
from app.models.customer import Biometric, Customer
from app.repositories.audit_repository import AuditRepository
from app.repositories.biometric_repository import BiometricRepository
from app.schemas.biometric import (
    BiometricCheckInRequest,
    BiometricCheckOutRequest,
    BiometricDeviceCreate,
    BiometricDeviceHealthResponse,
    BiometricDeviceHeartbeatRequest,
    BiometricDeviceRead,
    BiometricDeviceUpdate,
    BiometricEnrollRequest,
    BiometricEventRead,
    BiometricIdentityRead,
    BiometricVerifyRequest,
    BiometricVerifyResponse,
    BridgeEventIngestRequest,
)
from app.schemas.session import CheckInRequest, CheckOutRequest, SessionRead
from app.services.session_service import SessionService


class BiometricService:
    """Provider-backed biometric device health, identity enrollment, verification, and bridge event ingestion."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = BiometricRepository(db)
        self.audit = AuditRepository(db)

    @staticmethod
    def _to_device_read(device: BiometricDevice) -> BiometricDeviceRead:
        return BiometricDeviceRead(
            id=device.id,
            device_code=device.device_code,
            name=device.name,
            provider_name=device.provider_name,
            bridge_url=device.bridge_url,
            location_label=device.location_label,
            status=device.status,
            is_active=device.is_active,
            last_heartbeat_at=device.last_heartbeat_at,
            last_error_message=device.last_error_message,
            firmware_version=device.firmware_version,
            created_at=device.created_at,
            updated_at=device.updated_at,
        )

    def _to_identity_read(
        self, bio: Biometric, user_names: Optional[dict[uuid.UUID, str]] = None
    ) -> BiometricIdentityRead:
        reg_name = None
        if bio.registered_by:
            if user_names is not None:
                reg_name = user_names.get(bio.registered_by)
            else:
                u = self.db.get(User, bio.registered_by)
                reg_name = u.full_name if u else None
        return BiometricIdentityRead(
            id=bio.id,
            customer_id=bio.customer_id,
            customer_code=bio.customer.customer_code,
            customer_name=bio.customer.full_name,
            mobile_number=bio.customer.mobile_number,
            provider_name=bio.provider_name,
            device_id=bio.device_id,
            template_reference=bio.template_reference,
            has_template_hash=bool(bio.template_hash),
            finger_label=bio.finger_label,
            consent_given=bio.consent_given,
            consent_type=bio.consent_type,
            status=bio.status,
            registered_by=bio.registered_by,
            registered_by_name=reg_name,
            registered_at=bio.registered_at,
            revoked_at=bio.revoked_at,
        )

    def _to_event_read(
        self, ev: BiometricEvent, customers_map: Optional[dict[uuid.UUID, Customer]] = None
    ) -> BiometricEventRead:
        cust_name = None
        cust_code = None
        if ev.customer_id:
            c = (
                customers_map.get(ev.customer_id)
                if customers_map is not None
                else self.db.get(Customer, ev.customer_id)
            )
            if c:
                cust_name = c.full_name
                cust_code = c.customer_code
        return BiometricEventRead(
            id=ev.id,
            external_event_id=ev.external_event_id,
            device_id=ev.device_id,
            device_code=ev.device_code,
            biometric_id=ev.biometric_id,
            customer_id=ev.customer_id,
            customer_name=cust_name,
            customer_code=cust_code,
            playing_session_id=ev.playing_session_id,
            event_type=ev.event_type,
            verification_result=ev.verification_result,
            provider_name=ev.provider_name,
            template_reference=ev.template_reference,
            confidence_score=ev.confidence_score,
            processed_action=ev.processed_action,
            error_message=ev.error_message,
            event_timestamp=ev.event_timestamp,
            recorded_by=ev.recorded_by,
            metadata_json=ev.metadata_json,
            created_at=ev.created_at,
        )

    def list_devices(self, *, active_only: bool = False) -> List[BiometricDeviceRead]:
        return [self._to_device_read(d) for d in self.repo.list_devices(active_only=active_only)]

    def register_device(
        self,
        *,
        payload: BiometricDeviceCreate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> BiometricDeviceRead:
        code = payload.device_code.strip().upper()
        if self.repo.get_device_by_code(code) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Biometric device '{code}' already exists.",
            )
        device = BiometricDevice(
            device_code=code,
            name=payload.name.strip(),
            provider_name=payload.provider_name.strip().lower(),
            bridge_url=payload.bridge_url.strip() if payload.bridge_url else None,
            location_label=payload.location_label.strip() if payload.location_label else None,
            status=payload.status,
            is_active=payload.is_active,
            firmware_version=payload.firmware_version,
            last_heartbeat_at=datetime.now(timezone.utc) if payload.status == "ONLINE" else None,
            created_by=actor.id,
        )
        self.db.add(device)
        self.db.flush()

        self.audit.create(
            action="BIOMETRIC_DEVICE_CREATED",
            resource_type="biometric_device",
            resource_id=str(device.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"device_code": device.device_code, "provider": device.provider_name},
        )
        self.db.commit()
        return self._to_device_read(device)

    def update_device(
        self,
        *,
        device_id: uuid.UUID,
        payload: BiometricDeviceUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> BiometricDeviceRead:
        device = self.repo.get_device_by_id(device_id)
        if device is None:
            raise HTTPException(status_code=404, detail="Biometric device not found.")
        changes = {}
        if payload.name is not None:
            device.name = payload.name.strip()
            changes["name"] = device.name
        if payload.provider_name is not None:
            device.provider_name = payload.provider_name.strip().lower()
            changes["provider_name"] = device.provider_name
        if payload.bridge_url is not None:
            device.bridge_url = payload.bridge_url.strip() or None
            changes["bridge_url"] = device.bridge_url
        if payload.location_label is not None:
            device.location_label = payload.location_label.strip() or None
            changes["location_label"] = device.location_label
        if payload.status is not None:
            device.status = payload.status
            changes["status"] = payload.status
            if payload.status == "ONLINE":
                device.last_heartbeat_at = datetime.now(timezone.utc)
                device.last_error_message = None
        if payload.is_active is not None:
            device.is_active = payload.is_active
            changes["is_active"] = payload.is_active
        if payload.last_error_message is not None:
            device.last_error_message = payload.last_error_message.strip() or None
            changes["last_error_message"] = device.last_error_message
        if payload.firmware_version is not None:
            device.firmware_version = payload.firmware_version
            changes["firmware_version"] = payload.firmware_version

        self.audit.create(
            action="BIOMETRIC_DEVICE_UPDATED",
            resource_type="biometric_device",
            resource_id=str(device.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"device_code": device.device_code, "changes": changes},
        )
        self.db.commit()
        return self._to_device_read(device)

    def check_device_health(self, *, device_id: uuid.UUID) -> BiometricDeviceHealthResponse:
        device = self.repo.get_device_by_id(device_id)
        if device is None:
            raise HTTPException(status_code=404, detail="Biometric device not found.")
        if not device.is_active or device.status in ("OFFLINE", "DISCONNECTED", "MAINTENANCE", "INACTIVE"):
            return BiometricDeviceHealthResponse(
                device_id=device.id,
                device_code=device.device_code,
                name=device.name,
                provider_name=device.provider_name,
                status=device.status,
                is_active=device.is_active,
                online=False,
                last_heartbeat_at=device.last_heartbeat_at,
                error_message=device.last_error_message or f"Device marked {device.status}.",
            )
        provider = get_biometric_provider(device.provider_name, bridge_url=device.bridge_url)
        health = provider.check_device_health(device_code=device.device_code, bridge_url=device.bridge_url)
        now_utc = datetime.now(timezone.utc)
        if health.online:
            device.status = "ONLINE"
            device.last_heartbeat_at = now_utc
            device.last_error_message = None
            if health.firmware_version:
                device.firmware_version = health.firmware_version
        else:
            device.status = "DISCONNECTED"
            device.last_error_message = health.error_message
            self.db.add(
                BiometricEvent(
                    device_id=device.id,
                    device_code=device.device_code,
                    event_type="DEVICE_ERROR",
                    verification_result="DEVICE_OFFLINE",
                    provider_name=device.provider_name,
                    processed_action="HEALTH_CHECK_FAILED",
                    error_message=health.error_message,
                    event_timestamp=now_utc,
                )
            )
        self.db.commit()
        return BiometricDeviceHealthResponse(
            device_id=device.id,
            device_code=device.device_code,
            name=device.name,
            provider_name=device.provider_name,
            status=device.status,
            is_active=device.is_active,
            online=health.online,
            last_heartbeat_at=device.last_heartbeat_at,
            error_message=health.error_message,
        )

    def record_heartbeat(
        self,
        *,
        payload: BiometricDeviceHeartbeatRequest,
        actor: Optional[User] = None,
    ) -> BiometricDeviceRead:
        now_utc = datetime.now(timezone.utc)
        device = self.repo.get_device_by_code(payload.device_code)
        if device is None:
            raise HTTPException(
                status_code=404,
                detail=f"Biometric device '{payload.device_code}' is not registered.",
            )
        device.status = payload.status
        device.last_heartbeat_at = now_utc
        if payload.firmware_version:
            device.firmware_version = payload.firmware_version
        device.last_error_message = payload.error_message

        is_err = payload.status in ("OFFLINE", "DISCONNECTED") or bool(payload.error_message)
        self.db.add(
            BiometricEvent(
                device_id=device.id,
                device_code=device.device_code,
                event_type="DEVICE_ERROR" if is_err else "DEVICE_HEARTBEAT",
                verification_result="DEVICE_OFFLINE" if is_err else "SUCCESS",
                provider_name=device.provider_name,
                processed_action=f"HEARTBEAT_{payload.status}",
                error_message=payload.error_message,
                event_timestamp=now_utc,
                recorded_by=actor.id if actor else None,
            )
        )
        self.db.commit()
        return self._to_device_read(device)

    def list_identities(
        self,
        *,
        customer_id: Optional[uuid.UUID] = None,
        status_filter: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[BiometricIdentityRead]:
        records = self.repo.list_identities(
            customer_id=customer_id,
            status=status_filter,
            search=search,
            limit=limit,
            offset=offset,
        )
        reg_ids = {b.registered_by for b in records if b.registered_by is not None}
        user_names: dict[uuid.UUID, str] = {}
        if reg_ids:
            for u in self.db.scalars(select(User).where(User.id.in_(reg_ids))).all():
                user_names[u.id] = u.full_name
        return [self._to_identity_read(b, user_names=user_names) for b in records]

    def enroll_identity(
        self,
        *,
        payload: BiometricEnrollRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> BiometricIdentityRead:
        now_utc = datetime.now(timezone.utc)
        customer = self.db.get(Customer, payload.customer_id)
        if customer is None or customer.status != "ACTIVE":
            raise HTTPException(status_code=404, detail="Active customer not found.")
        if not payload.consent_given:
            raise HTTPException(
                status_code=400,
                detail="Explicit customer consent is required before biometric enrollment.",
            )

        device = self.repo.get_device_by_code(payload.device_code)
        if device is None or not device.is_active:
            raise HTTPException(
                status_code=400,
                detail=f"Biometric device '{payload.device_code}' is unavailable or inactive.",
            )
        if device.status in ("OFFLINE", "DISCONNECTED", "INACTIVE"):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Device '{device.device_code}' is {device.status}. Check connection or switch device.",
            )

        provider = get_biometric_provider(device.provider_name, bridge_url=device.bridge_url)
        if hasattr(provider, "enroll") and device.provider_name == "mock":
            enroll_res = provider.enroll(  # type: ignore[call-arg]
                customer_id=str(customer.id),
                finger_label=payload.finger_label,
                device_code=device.device_code,
                custom_template_ref=payload.simulated_template_ref,
            )
        else:
            enroll_res = provider.enroll(
                customer_id=str(customer.id),
                finger_label=payload.finger_label,
                device_code=device.device_code,
            )

        if not enroll_res.success or not enroll_res.template_reference:
            self.db.add(
                BiometricEvent(
                    device_id=device.id,
                    device_code=device.device_code,
                    customer_id=customer.id,
                    event_type="ENROLL",
                    verification_result="ERROR",
                    provider_name=device.provider_name,
                    error_message=enroll_res.error_message or "Biometric enrollment failed.",
                    event_timestamp=now_utc,
                    recorded_by=actor.id,
                )
            )
            self.db.commit()
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=enroll_res.error_message or "Biometric enrollment failed on provider.",
            )

        dup = self.db.scalar(
            select(Biometric).where(Biometric.template_reference == enroll_res.template_reference)
        )
        if dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Biometric template reference is already enrolled.",
            )

        bio = Biometric(
            customer_id=customer.id,
            provider_name=enroll_res.provider_name,
            device_id=enroll_res.device_id or device.device_code,
            template_reference=enroll_res.template_reference,
            template_hash=enroll_res.template_hash,
            finger_label=payload.finger_label,
            consent_given=payload.consent_given,
            consent_type=payload.consent_type,
            status="ACTIVE",
            registered_by=actor.id,
            registered_at=now_utc,
        )
        self.db.add(bio)
        self.db.flush()

        if payload.consent_type == "NON_BIOMETRIC_ALTERNATIVE":
            customer.biometric_status = "CONSENT_NON_BIOMETRIC"
            customer.non_biometric_consent = True
        else:
            customer.biometric_status = "ACTIVE"

        self.db.add(
            BiometricEvent(
                device_id=device.id,
                device_code=device.device_code,
                biometric_id=bio.id,
                customer_id=customer.id,
                event_type="ENROLL",
                verification_result="SUCCESS",
                provider_name=bio.provider_name,
                template_reference=bio.template_reference,
                processed_action="IDENTITY_ENROLLED",
                event_timestamp=now_utc,
                recorded_by=actor.id,
                metadata_json={"finger_label": payload.finger_label},
            )
        )
        self.audit.create(
            action="BIOMETRIC_IDENTITY_ENROLLED",
            resource_type="biometric",
            resource_id=str(bio.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "customer_id": str(customer.id),
                "device_code": device.device_code,
                "finger_label": payload.finger_label,
                "provider": bio.provider_name,
            },
        )
        self.db.commit()
        loaded = self.repo.get_identity_by_id(bio.id)
        return self._to_identity_read(loaded or bio)

    def deactivate_identity(
        self,
        *,
        biometric_id: uuid.UUID,
        reason: str,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> BiometricIdentityRead:
        now_utc = datetime.now(timezone.utc)
        bio = self.repo.get_identity_by_id(biometric_id)
        if bio is None:
            raise HTTPException(status_code=404, detail="Biometric identity not found.")
        if bio.status == "REVOKED":
            raise HTTPException(status_code=400, detail="Biometric identity is already deactivated.")

        bio.status = "REVOKED"
        bio.revoked_at = now_utc
        self.db.flush()

        remaining_active = self.repo.count_active_identities_for_customer(bio.customer_id)
        if remaining_active == 0:
            bio.customer.biometric_status = "REVOKED"

        self.audit.create(
            action="BIOMETRIC_IDENTITY_DEACTIVATED",
            resource_type="biometric",
            resource_id=str(bio.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"customer_id": str(bio.customer_id), "reason": reason},
        )
        self.db.commit()
        return self._to_identity_read(bio)

    def _assert_not_duplicate_event(self, external_event_id: Optional[str]) -> None:
        if not external_event_id:
            return
        existing = self.repo.get_event_by_external_id(external_event_id)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Duplicate biometric event '{external_event_id}' already processed.",
            )

    def verify_scan(
        self,
        *,
        payload: BiometricVerifyRequest,
        actor: Optional[User] = None,
        event_type: str = "VERIFY",
    ) -> BiometricVerifyResponse:
        now_utc = datetime.now(timezone.utc)
        self._assert_not_duplicate_event(payload.external_event_id)

        device = self.repo.get_device_by_code(payload.device_code)
        if device is None:
            raise HTTPException(status_code=404, detail=f"Device '{payload.device_code}' not registered.")

        if not device.is_active or device.status in ("OFFLINE", "DISCONNECTED", "INACTIVE", "MAINTENANCE"):
            ev = BiometricEvent(
                external_event_id=payload.external_event_id.strip() if payload.external_event_id else None,
                device_id=device.id,
                device_code=device.device_code,
                event_type=event_type,
                verification_result="DEVICE_OFFLINE",
                provider_name=device.provider_name,
                template_reference=payload.template_reference,
                processed_action="MANUAL_FALLBACK_RECOMMENDED",
                error_message=device.last_error_message or f"Device {device.device_code} is {device.status}.",
                event_timestamp=now_utc,
                recorded_by=actor.id if actor else None,
            )
            self.db.add(ev)
            self.db.commit()
            return BiometricVerifyResponse(
                matched=False,
                verification_result="DEVICE_OFFLINE",
                device_code=device.device_code,
                device_offline=True,
                manual_fallback_recommended=True,
                message=f"Device '{device.device_code}' is {device.status}. Use Manual Check-In/Check-Out fallback.",
                event_id=ev.id,
            )

        provider = get_biometric_provider(device.provider_name, bridge_url=device.bridge_url)
        verify_res = provider.identify(
            device_id=device.device_code,
            simulated_template_ref=payload.template_reference,
        )
        if verify_res.device_offline:
            device.status = "DISCONNECTED"
            device.last_error_message = verify_res.error_message
            ev = BiometricEvent(
                external_event_id=payload.external_event_id.strip() if payload.external_event_id else None,
                device_id=device.id,
                device_code=device.device_code,
                event_type=event_type,
                verification_result="DEVICE_OFFLINE",
                provider_name=device.provider_name,
                template_reference=payload.template_reference,
                processed_action="MANUAL_FALLBACK_RECOMMENDED",
                error_message=verify_res.error_message,
                event_timestamp=now_utc,
                recorded_by=actor.id if actor else None,
            )
            self.db.add(ev)
            self.db.commit()
            return BiometricVerifyResponse(
                matched=False,
                verification_result="DEVICE_OFFLINE",
                device_code=device.device_code,
                device_offline=True,
                manual_fallback_recommended=True,
                message=verify_res.error_message or "Biometric bridge offline. Use manual fallback.",
                event_id=ev.id,
            )

        matched_bio = (
            self.repo.find_active_identity_by_token(verify_res.template_reference)
            if verify_res.matched and verify_res.template_reference
            else None
        )
        if matched_bio is None:
            ev = BiometricEvent(
                external_event_id=payload.external_event_id.strip() if payload.external_event_id else None,
                device_id=device.id,
                device_code=device.device_code,
                event_type=event_type,
                verification_result="UNKNOWN_IDENTITY",
                provider_name=verify_res.provider_name,
                template_reference=payload.template_reference,
                processed_action="NONE",
                error_message="Unknown or deactivated biometric identity.",
                event_timestamp=now_utc,
                recorded_by=actor.id if actor else None,
            )
            self.db.add(ev)
            self.db.commit()
            return BiometricVerifyResponse(
                matched=False,
                verification_result="UNKNOWN_IDENTITY",
                device_code=device.device_code,
                device_offline=False,
                manual_fallback_recommended=True,
                message="Unknown or deactivated biometric identity. Enroll customer or use manual verification.",
                event_id=ev.id,
            )

        score = (
            Decimal(str(verify_res.confidence_score)).quantize(Decimal("0.0001"))
            if verify_res.confidence_score is not None
            else None
        )
        ev = BiometricEvent(
            external_event_id=payload.external_event_id.strip() if payload.external_event_id else None,
            device_id=device.id,
            device_code=device.device_code,
            biometric_id=matched_bio.id,
            customer_id=matched_bio.customer_id,
            event_type=event_type,
            verification_result="MATCHED",
            provider_name=verify_res.provider_name,
            template_reference=matched_bio.template_reference,
            confidence_score=score,
            processed_action="VERIFIED_IDENTITY",
            event_timestamp=now_utc,
            recorded_by=actor.id if actor else None,
        )
        self.db.add(ev)
        self.db.commit()
        return BiometricVerifyResponse(
            matched=True,
            verification_result="MATCHED",
            customer_id=matched_bio.customer_id,
            customer_code=matched_bio.customer.customer_code,
            customer_name=matched_bio.customer.full_name,
            biometric_id=matched_bio.id,
            device_code=device.device_code,
            confidence_score=verify_res.confidence_score,
            message=f"Matched {matched_bio.customer.full_name} ({matched_bio.customer.customer_code}).",
            event_id=ev.id,
        )

    def biometric_check_in(
        self,
        *,
        payload: BiometricCheckInRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> SessionRead:
        now_utc = datetime.now(timezone.utc)
        self._assert_not_duplicate_event(payload.external_event_id)
        device = self.repo.get_device_by_code(payload.device_code)

        if payload.manual_fallback:
            if not payload.fallback_reason or len(payload.fallback_reason.strip()) < 3:
                raise HTTPException(
                    status_code=400,
                    detail="Manual fallback requires a reason (e.g. scanner disconnected).",
                )
            fallback_reason = payload.fallback_reason.strip()
            session_read = SessionService(self.db).check_in(
                payload=CheckInRequest(
                    customer_id=payload.customer_id,
                    booking_participant_id=payload.booking_participant_id,
                    sport_id=payload.sport_id,
                    use_membership=payload.use_membership,
                    customer_membership_id=payload.customer_membership_id,
                    verification_mode="MANUAL_STAFF",
                    manual_override=True,
                    manual_override_reason=fallback_reason,
                    device_id=payload.device_code,
                    capacity_override=payload.capacity_override,
                    capacity_override_reason=payload.capacity_override_reason,
                    payment_override=payload.payment_override,
                    payment_override_reason=payload.payment_override_reason,
                    notes=payload.notes or f"MANUAL OVERRIDE: {fallback_reason}",
                ),
                actor=actor,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            self.db.add(
                BiometricEvent(
                    external_event_id=payload.external_event_id.strip() if payload.external_event_id else None,
                    device_id=device.id if device else None,
                    device_code=payload.device_code,
                    customer_id=session_read.customer_id,
                    playing_session_id=session_read.id,
                    event_type="MANUAL_FALLBACK",
                    verification_result="SUCCESS",
                    provider_name=device.provider_name if device else "manual",
                    processed_action="MANUAL_FALLBACK_CHECK_IN",
                    error_message=fallback_reason,
                    event_timestamp=now_utc,
                    recorded_by=actor.id,
                    metadata_json={
                        "manual_override": True,
                        "manual_override_label": "MANUAL OVERRIDE",
                        "fallback_reason": fallback_reason,
                        "staff_user_id": str(actor.id),
                    },
                )
            )
            self.db.commit()
            return session_read

        if not payload.template_reference:
            raise HTTPException(
                status_code=400,
                detail="template_reference is required for biometric check-in unless manual_fallback=true.",
            )

        verify = self.verify_scan(
            payload=BiometricVerifyRequest(
                device_code=payload.device_code,
                template_reference=payload.template_reference,
            ),
            actor=actor,
            event_type="VERIFY",
        )
        if verify.device_offline:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=verify.message,
            )
        if not verify.matched or verify.customer_id is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=verify.message,
            )

        try:
            session_read = SessionService(self.db).check_in(
                payload=CheckInRequest(
                    customer_id=verify.customer_id,
                    booking_participant_id=payload.booking_participant_id,
                    sport_id=payload.sport_id,
                    use_membership=payload.use_membership,
                    customer_membership_id=payload.customer_membership_id,
                    biometric_token=payload.template_reference,
                    verification_mode="BIOMETRIC",
                    device_id=payload.device_code,
                    capacity_override=payload.capacity_override,
                    capacity_override_reason=payload.capacity_override_reason,
                    payment_override=payload.payment_override,
                    payment_override_reason=payload.payment_override_reason,
                    notes=payload.notes,
                ),
                actor=actor,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except HTTPException as exc:
            self.db.add(
                BiometricEvent(
                    external_event_id=payload.external_event_id.strip() if payload.external_event_id else None,
                    device_id=device.id if device else None,
                    device_code=payload.device_code,
                    biometric_id=verify.biometric_id,
                    customer_id=verify.customer_id,
                    event_type="CHECK_IN",
                    verification_result="REJECTED",
                    provider_name=device.provider_name if device else "mock",
                    template_reference=payload.template_reference,
                    processed_action="CHECK_IN_REJECTED",
                    error_message=str(exc.detail),
                    event_timestamp=now_utc,
                    recorded_by=actor.id,
                )
            )
            self.db.commit()
            raise

        self.db.add(
            BiometricEvent(
                external_event_id=payload.external_event_id.strip() if payload.external_event_id else None,
                device_id=device.id if device else None,
                device_code=payload.device_code,
                biometric_id=verify.biometric_id,
                customer_id=verify.customer_id,
                playing_session_id=session_read.id,
                event_type="CHECK_IN",
                verification_result="MATCHED",
                provider_name=device.provider_name if device else "mock",
                template_reference=payload.template_reference,
                processed_action=f"SESSION_{session_read.session_status}",
                event_timestamp=now_utc,
                recorded_by=actor.id,
            )
        )
        self.db.commit()
        return session_read

    def biometric_check_out(
        self,
        *,
        payload: BiometricCheckOutRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> SessionRead:
        now_utc = datetime.now(timezone.utc)
        self._assert_not_duplicate_event(payload.external_event_id)
        device = self.repo.get_device_by_code(payload.device_code)

        if payload.manual_fallback:
            if not payload.fallback_reason or len(payload.fallback_reason.strip()) < 3:
                raise HTTPException(
                    status_code=400,
                    detail="Manual fallback check-out requires a reason.",
                )
            fallback_reason = payload.fallback_reason.strip()
            combined_reason = (
                f"MANUAL OVERRIDE ({fallback_reason}): {payload.reason.strip()}"
                if payload.reason and payload.reason.strip()
                else f"MANUAL OVERRIDE: {fallback_reason}"
            )
            session_read = SessionService(self.db).check_out(
                payload=CheckOutRequest(
                    session_id=payload.session_id,
                    customer_id=payload.customer_id,
                    action=payload.action,
                    verification_mode="MANUAL_STAFF",
                    manual_override=True,
                    device_id=payload.device_code,
                    reason=combined_reason,
                    additional_payment=payload.additional_payment,
                ),
                actor=actor,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            self.db.add(
                BiometricEvent(
                    external_event_id=payload.external_event_id.strip() if payload.external_event_id else None,
                    device_id=device.id if device else None,
                    device_code=payload.device_code,
                    customer_id=session_read.customer_id,
                    playing_session_id=session_read.id,
                    event_type="MANUAL_FALLBACK",
                    verification_result="SUCCESS",
                    provider_name=device.provider_name if device else "manual",
                    processed_action=f"MANUAL_FALLBACK_CHECK_OUT_{payload.action}",
                    error_message=fallback_reason,
                    event_timestamp=now_utc,
                    recorded_by=actor.id,
                    metadata_json={
                        "manual_override": True,
                        "manual_override_label": "MANUAL OVERRIDE",
                        "fallback_reason": fallback_reason,
                        "staff_user_id": str(actor.id),
                    },
                )
            )
            self.db.commit()
            return session_read

        if not payload.template_reference:
            raise HTTPException(
                status_code=400,
                detail="template_reference is required for biometric check-out unless manual_fallback=true.",
            )

        verify = self.verify_scan(
            payload=BiometricVerifyRequest(
                device_code=payload.device_code,
                template_reference=payload.template_reference,
            ),
            actor=actor,
            event_type="VERIFY",
        )
        if verify.device_offline:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=verify.message)
        if not verify.matched or verify.customer_id is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=verify.message)

        try:
            session_read = SessionService(self.db).check_out(
                payload=CheckOutRequest(
                    session_id=payload.session_id,
                    customer_id=verify.customer_id,
                    biometric_token=payload.template_reference,
                    action=payload.action,
                    verification_mode="BIOMETRIC",
                    device_id=payload.device_code,
                    reason=payload.reason,
                    additional_payment=payload.additional_payment,
                ),
                actor=actor,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except HTTPException as exc:
            self.db.add(
                BiometricEvent(
                    external_event_id=payload.external_event_id.strip() if payload.external_event_id else None,
                    device_id=device.id if device else None,
                    device_code=payload.device_code,
                    biometric_id=verify.biometric_id,
                    customer_id=verify.customer_id,
                    event_type="CHECK_OUT",
                    verification_result="REJECTED",
                    provider_name=device.provider_name if device else "mock",
                    template_reference=payload.template_reference,
                    processed_action="CHECK_OUT_REJECTED",
                    error_message=str(exc.detail),
                    event_timestamp=now_utc,
                    recorded_by=actor.id,
                )
            )
            self.db.commit()
            raise

        self.db.add(
            BiometricEvent(
                external_event_id=payload.external_event_id.strip() if payload.external_event_id else None,
                device_id=device.id if device else None,
                device_code=payload.device_code,
                biometric_id=verify.biometric_id,
                customer_id=verify.customer_id,
                playing_session_id=session_read.id,
                event_type="CHECK_OUT",
                verification_result="MATCHED",
                provider_name=device.provider_name if device else "mock",
                template_reference=payload.template_reference,
                processed_action=f"SESSION_{session_read.session_status}",
                event_timestamp=now_utc,
                recorded_by=actor.id,
            )
        )
        self.db.commit()
        return session_read

    def ingest_bridge_event(
        self,
        *,
        payload: BridgeEventIngestRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> dict:
        self._assert_not_duplicate_event(payload.external_event_id)
        if payload.action == "VERIFY":
            res = self.verify_scan(
                payload=BiometricVerifyRequest(
                    device_code=payload.device_code,
                    template_reference=payload.template_reference,
                    external_event_id=payload.external_event_id,
                ),
                actor=actor,
                event_type="VERIFY",
            )
            return {"action": "VERIFY", "verification": res.model_dump(mode="json")}

        if payload.action == "CHECK_IN":
            sess = self.biometric_check_in(
                payload=BiometricCheckInRequest(
                    device_code=payload.device_code,
                    template_reference=payload.template_reference,
                    external_event_id=payload.external_event_id,
                ),
                actor=actor,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            return {"action": "CHECK_IN", "session": sess.model_dump(mode="json")}

        sess = self.biometric_check_out(
            payload=BiometricCheckOutRequest(
                device_code=payload.device_code,
                template_reference=payload.template_reference,
                action="COMPLETE",
                external_event_id=payload.external_event_id,
            ),
            actor=actor,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return {"action": "CHECK_OUT", "session": sess.model_dump(mode="json")}

    def list_events(
        self,
        *,
        device_code: Optional[str] = None,
        customer_id: Optional[uuid.UUID] = None,
        event_type: Optional[str] = None,
        verification_result: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[BiometricEventRead]:
        events = self.repo.list_events(
            device_code=device_code,
            customer_id=customer_id,
            event_type=event_type,
            verification_result=verification_result,
            date_from=date_from,
            date_to=date_to,
            search=search,
            limit=limit,
            offset=offset,
        )
        cust_ids = {e.customer_id for e in events if e.customer_id is not None}
        customers_map: dict[uuid.UUID, Customer] = {}
        if cust_ids:
            for c in self.db.scalars(select(Customer).where(Customer.id.in_(cust_ids))).all():
                customers_map[c.id] = c
        return [self._to_event_read(e, customers_map=customers_map) for e in events]
