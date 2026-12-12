from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import math
import re
from typing import List, Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.facility import FacilityCapacity, PricingRule, Sport
from app.repositories.audit_repository import AuditRepository
from app.repositories.facility_repository import FacilityRepository
from app.schemas.facility import (
    FacilityCapacitySummary,
    PricingRuleCreate,
    PricingRuleRead,
    PricingRuleUpdate,
    SportCreate,
    SportRead,
    SportUpdate,
)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower().strip()).strip("-")
    if not slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Sport name must contain alphanumeric characters.",
        )
    return slug


class FacilityPricingService:
    """Admin-managed sports configuration, dynamic pricing rules, and Decimal rate calculations."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = FacilityRepository(db)
        self.audit = AuditRepository(db)

    def _to_pricing_read(self, rule: PricingRule, sport_name: Optional[str] = None) -> PricingRuleRead:
        return PricingRuleRead(
            id=rule.id,
            sport_id=rule.sport_id,
            sport_name=sport_name or (rule.sport.name if rule.sport else None),
            rule_name=rule.rule_name,
            hourly_rate=rule.hourly_rate,
            billing_increment_minutes=rule.billing_increment_minutes,
            minimum_charge=rule.minimum_charge,
            overtime_rate_per_hour=rule.overtime_rate_per_hour,
            grace_period_minutes=rule.grace_period_minutes,
            overtime_billing_unit_minutes=rule.overtime_billing_unit_minutes,
            fixed_penalty_amount=rule.fixed_penalty_amount,
            effective_from=rule.effective_from,
            effective_to=rule.effective_to,
            allow_membership_overtime_deduction=rule.allow_membership_overtime_deduction,
            allow_staff_extension=rule.allow_staff_extension,
            allow_manual_waiver_roles=rule.allow_manual_waiver_roles,
            is_active=rule.is_active,
            show_on_website=rule.show_on_website,
            public_conditions=rule.public_conditions,
            created_at=rule.created_at,
            updated_at=rule.updated_at,
        )

    def _to_sport_read(self, sport: Sport) -> SportRead:
        active_rule = self.repo.get_effective_pricing_rule(sport_id=sport.id, on_date=date.today())
        return SportRead(
            id=sport.id,
            name=sport.name,
            slug=sport.slug,
            description=sport.description,
            hourly_rate=sport.hourly_rate,
            overtime_rate_per_hour=sport.overtime_rate_per_hour,
            min_billable_minutes=sport.min_billable_minutes,
            billing_increment_minutes=sport.billing_increment_minutes,
            membership_eligible=sport.membership_eligible,
            is_active=sport.is_active,
            image_url=sport.image_url,
            show_on_website=sport.show_on_website,
            highlights=sport.highlights or [],
            created_at=sport.created_at,
            updated_at=sport.updated_at,
            capacity=FacilityCapacitySummary.model_validate(sport.capacity) if sport.capacity else None,
            active_pricing_rule=self._to_pricing_read(active_rule, sport.name) if active_rule else None,
        )

    def list_sports(self, *, active_only: Optional[bool] = None) -> List[SportRead]:
        return [self._to_sport_read(s) for s in self.repo.list_sports(active_only=active_only)]

    def create_sport(
        self,
        *,
        payload: SportCreate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> SportRead:
        slug = _slugify(payload.name)
        existing = self.repo.get_sport_by_name_or_slug(payload.name, slug)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Sport '{payload.name}' already exists.",
            )

        sport = Sport(
            name=payload.name.strip(),
            slug=slug,
            description=payload.description.strip() if payload.description else None,
            hourly_rate=payload.hourly_rate,
            overtime_rate_per_hour=payload.overtime_rate_per_hour,
            min_billable_minutes=payload.min_billable_minutes,
            billing_increment_minutes=payload.billing_increment_minutes,
            membership_eligible=payload.membership_eligible,
            is_active=payload.is_active,
            image_url=payload.image_url.strip() if payload.image_url else None,
            show_on_website=payload.show_on_website,
            highlights=[h.strip() for h in payload.highlights if h.strip()],
        )
        self.db.add(sport)
        self.db.flush()

        self.db.add(
            FacilityCapacity(
                sport_id=sport.id,
                max_players=payload.max_players,
                allow_admin_override=True,
                updated_by=actor.id,
            )
        )
        self.db.add(
            PricingRule(
                sport_id=sport.id,
                rule_name=f"{sport.name} Standard Pricing",
                hourly_rate=payload.hourly_rate,
                billing_increment_minutes=payload.billing_increment_minutes,
                minimum_charge=payload.hourly_rate,
                overtime_rate_per_hour=payload.overtime_rate_per_hour,
                grace_period_minutes=10,
                overtime_billing_unit_minutes=30,
                fixed_penalty_amount=Decimal("0.00"),
                allow_membership_overtime_deduction=True,
                allow_staff_extension=True,
                allow_manual_waiver_roles=["ADMIN"],
                is_active=True,
            )
        )
        self.audit.create(
            action="SPORT_CREATED",
            resource_type="sport",
            resource_id=str(sport.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"name": sport.name, "hourly_rate": str(sport.hourly_rate), "max_players": payload.max_players},
        )
        self.db.commit()
        refreshed = self.repo.get_sport_by_id(sport.id)
        return self._to_sport_read(refreshed or sport)

    def update_sport(
        self,
        *,
        sport_id: uuid.UUID,
        payload: SportUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> SportRead:
        sport = self.repo.get_sport_by_id(sport_id)
        if sport is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sport not found.")

        changes = {}
        if payload.name is not None:
            new_slug = _slugify(payload.name)
            dup = self.repo.get_sport_by_name_or_slug(payload.name, new_slug)
            if dup is not None and dup.id != sport.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Sport '{payload.name}' already exists.",
                )
            sport.name = payload.name.strip()
            sport.slug = new_slug
            changes["name"] = sport.name

        if payload.description is not None:
            sport.description = payload.description.strip() if payload.description else None
            changes["description"] = sport.description
        if payload.hourly_rate is not None:
            sport.hourly_rate = payload.hourly_rate
            changes["hourly_rate"] = str(payload.hourly_rate)
        if payload.overtime_rate_per_hour is not None:
            sport.overtime_rate_per_hour = payload.overtime_rate_per_hour
            changes["overtime_rate_per_hour"] = str(payload.overtime_rate_per_hour)
        if payload.min_billable_minutes is not None:
            sport.min_billable_minutes = payload.min_billable_minutes
            changes["min_billable_minutes"] = payload.min_billable_minutes
        if payload.billing_increment_minutes is not None:
            sport.billing_increment_minutes = payload.billing_increment_minutes
            changes["billing_increment_minutes"] = payload.billing_increment_minutes
        if payload.membership_eligible is not None:
            sport.membership_eligible = payload.membership_eligible
            changes["membership_eligible"] = payload.membership_eligible
        if payload.is_active is not None:
            sport.is_active = payload.is_active
            changes["is_active"] = payload.is_active
        if payload.image_url is not None:
            sport.image_url = payload.image_url.strip() or None
            changes["image_url"] = sport.image_url
        if payload.show_on_website is not None:
            sport.show_on_website = payload.show_on_website
            changes["show_on_website"] = payload.show_on_website
        if payload.highlights is not None:
            sport.highlights = [h.strip() for h in payload.highlights if h.strip()]
            changes["highlights"] = sport.highlights
        if payload.max_players is not None:
            if sport.capacity is None:
                self.db.add(
                    FacilityCapacity(
                        sport_id=sport.id,
                        max_players=payload.max_players,
                        allow_admin_override=True,
                        updated_by=actor.id,
                    )
                )
            else:
                sport.capacity.max_players = payload.max_players
                sport.capacity.updated_by = actor.id
            changes["max_players"] = payload.max_players

        self.audit.create(
            action="SPORT_UPDATED",
            resource_type="sport",
            resource_id=str(sport.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"changes": changes},
        )
        self.db.commit()
        refreshed = self.repo.get_sport_by_id(sport.id)
        return self._to_sport_read(refreshed or sport)

    def list_pricing_rules(
        self, *, sport_id: Optional[uuid.UUID] = None, active_only: Optional[bool] = None
    ) -> List[PricingRuleRead]:
        rules = self.repo.list_pricing_rules(sport_id=sport_id, active_only=active_only)
        return [self._to_pricing_read(r) for r in rules]

    def create_pricing_rule(
        self,
        *,
        payload: PricingRuleCreate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> PricingRuleRead:
        sport = self.repo.get_sport_by_id(payload.sport_id)
        if sport is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sport not found.")
        if payload.effective_from and payload.effective_to and payload.effective_from > payload.effective_to:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="effective_from cannot be after effective_to.",
            )

        rule = PricingRule(
            sport_id=sport.id,
            rule_name=payload.rule_name.strip(),
            hourly_rate=payload.hourly_rate,
            billing_increment_minutes=payload.billing_increment_minutes,
            minimum_charge=payload.minimum_charge,
            overtime_rate_per_hour=payload.overtime_rate_per_hour,
            grace_period_minutes=payload.grace_period_minutes,
            overtime_billing_unit_minutes=payload.overtime_billing_unit_minutes,
            fixed_penalty_amount=payload.fixed_penalty_amount,
            effective_from=payload.effective_from,
            effective_to=payload.effective_to,
            allow_membership_overtime_deduction=payload.allow_membership_overtime_deduction,
            allow_staff_extension=payload.allow_staff_extension,
            allow_manual_waiver_roles=["ADMIN"],
            is_active=payload.is_active,
        )
        self.db.add(rule)
        self.db.flush()

        self.audit.create(
            action="PRICING_RULE_CREATED",
            resource_type="pricing_rule",
            resource_id=str(rule.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "sport": sport.name,
                "rule_name": rule.rule_name,
                "hourly_rate": str(rule.hourly_rate),
                "minimum_charge": str(rule.minimum_charge),
            },
        )
        self.db.commit()
        refreshed = self.repo.get_pricing_rule_by_id(rule.id)
        return self._to_pricing_read(refreshed or rule, sport.name)

    def update_pricing_rule(
        self,
        *,
        rule_id: uuid.UUID,
        payload: PricingRuleUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> PricingRuleRead:
        rule = self.repo.get_pricing_rule_by_id(rule_id)
        if rule is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pricing rule not found.")

        eff_from = payload.effective_from if payload.effective_from is not None else rule.effective_from
        eff_to = payload.effective_to if payload.effective_to is not None else rule.effective_to
        if eff_from and eff_to and eff_from > eff_to:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="effective_from cannot be after effective_to.",
            )

        changes = {}
        for field in (
            "rule_name",
            "hourly_rate",
            "billing_increment_minutes",
            "minimum_charge",
            "overtime_rate_per_hour",
            "grace_period_minutes",
            "overtime_billing_unit_minutes",
            "fixed_penalty_amount",
            "effective_from",
            "effective_to",
            "allow_membership_overtime_deduction",
            "allow_staff_extension",
            "is_active",
            "show_on_website",
            "public_conditions",
        ):
            val = getattr(payload, field)
            if val is not None:
                cleaned = val.strip() if isinstance(val, str) else val
                setattr(rule, field, cleaned)
                changes[field] = str(cleaned)

        self.audit.create(
            action="PRICING_RULE_UPDATED",
            resource_type="pricing_rule",
            resource_id=str(rule.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"changes": changes},
        )
        self.db.commit()
        refreshed = self.repo.get_pricing_rule_by_id(rule.id)
        return self._to_pricing_read(refreshed or rule)

    def calculate_participant_price(
        self,
        *,
        sport: Sport,
        allocated_minutes: int,
        booking_date: date,
    ) -> Decimal:
        """Calculate exact participant charge in Decimal using active pricing rule or sport defaults."""
        rule = self.repo.get_effective_pricing_rule(sport_id=sport.id, on_date=booking_date)

        hourly_rate = rule.hourly_rate if rule and rule.hourly_rate > 0 else sport.hourly_rate
        increment = (
            rule.billing_increment_minutes
            if rule
            else sport.billing_increment_minutes
        )
        minimum_charge = rule.minimum_charge if rule else Decimal("0.00")

        effective_minutes = max(allocated_minutes, sport.min_billable_minutes)
        billable_units = math.ceil(effective_minutes / increment)
        billable_minutes = billable_units * increment

        raw_amount = (hourly_rate * Decimal(billable_minutes)) / Decimal(60)
        final_amount = max(raw_amount, minimum_charge)
        return final_amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
