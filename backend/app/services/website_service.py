from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.auth import User
from app.models.facility import PricingRule, Sport
from app.models.membership import MembershipPlan
from app.models.website import FacilityInfo, PublicEnquiry, SiteSetting
from app.repositories.audit_repository import AuditRepository
from app.schemas.website import (
    FacilityInfoCreate,
    FacilityInfoRead,
    FacilityInfoUpdate,
    HighlightItem,
    PublicEnquiryCreate,
    PublicEnquiryRead,
    PublicEnquiryUpdate,
    PublicMembershipPlanRead,
    PublicPricingRead,
    PublicSiteSettingsRead,
    PublicSportRead,
    SiteSettingUpdate,
)


class WebsiteService:
    """Public website read projections and Admin CMS management."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.audit = AuditRepository(db)

    def _ensure_site_settings(self) -> SiteSetting:
        cfg = self.db.scalar(select(SiteSetting).limit(1))
        if cfg is None:
            cfg = SiteSetting(
                website_title="The King Elite Arena",
                logo_url="/assets/king-elite-logo.png",
                hero_heading="PLAY MORE. PLAY BETTER.",
                hero_subheading="Experience Badminton and Pickleball at The King Elite Arena.",
                about_title="About The King Elite Arena",
                business_name="The King Elite Arena",
            )
            self.db.add(cfg)
            self.db.commit()
            self.db.refresh(cfg)
        return cfg

    @staticmethod
    def _to_site_settings_read(cfg: SiteSetting) -> PublicSiteSettingsRead:
        return PublicSiteSettingsRead(
            website_title=cfg.website_title,
            logo_url=cfg.logo_url,
            hero_heading=cfg.hero_heading,
            hero_subheading=cfg.hero_subheading,
            hero_image_urls=cfg.hero_image_urls or [],
            about_title=cfg.about_title,
            about_description=cfg.about_description,
            mission=cfg.mission,
            vision=cfg.vision,
            about_image_url=cfg.about_image_url,
            facility_highlights=[
                HighlightItem.model_validate(item) for item in (cfg.facility_highlights or [])
            ],
            why_choose_us=[
                HighlightItem.model_validate(item) for item in (cfg.why_choose_us or [])
            ],
            business_name=cfg.business_name,
            address=cfg.address,
            phone=cfg.phone,
            email=cfg.email,
            google_maps_url=cfg.google_maps_url,
            operating_hours=cfg.operating_hours,
            social_links=cfg.social_links or {},
            updated_at=cfg.updated_at,
        )

    def get_public_site_settings(self) -> PublicSiteSettingsRead:
        return self._to_site_settings_read(self._ensure_site_settings())

    def update_site_settings(
        self,
        *,
        payload: SiteSettingUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> PublicSiteSettingsRead:
        cfg = self._ensure_site_settings()
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            if field in ("facility_highlights", "why_choose_us") and value is not None:
                setattr(cfg, field, [dict(item) for item in value])
            elif field == "hero_image_urls" and value is not None:
                setattr(cfg, field, [str(u).strip() for u in value if str(u).strip()])
            elif isinstance(value, str):
                setattr(cfg, field, value.strip() or None)
            else:
                setattr(cfg, field, value)
        cfg.updated_by = actor.id

        self.audit.create(
            action="WEBSITE_SETTINGS_UPDATED",
            resource_type="site_setting",
            resource_id=str(cfg.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"updated_fields": list(data.keys())},
        )
        self.db.commit()
        self.db.refresh(cfg)
        return self._to_site_settings_read(cfg)

    def list_public_sports(self) -> List[PublicSportRead]:
        sports = list(
            self.db.scalars(
                select(Sport)
                .options(joinedload(Sport.capacity))
                .where(Sport.is_active.is_(True), Sport.show_on_website.is_(True))
                .order_by(Sport.name.asc())
            )
            .unique()
            .all()
        )
        return [
            PublicSportRead(
                id=s.id,
                name=s.name,
                slug=s.slug,
                description=s.description,
                image_url=s.image_url,
                highlights=s.highlights or [],
                hourly_rate=s.hourly_rate,
                overtime_rate_per_hour=s.overtime_rate_per_hour,
                min_billable_minutes=s.min_billable_minutes,
                billing_increment_minutes=s.billing_increment_minutes,
                membership_eligible=s.membership_eligible,
                is_active=s.is_active,
                max_players=s.capacity.max_players if s.capacity else None,
            )
            for s in sports
        ]

    def list_public_pricing(self, *, sport_id: Optional[uuid.UUID] = None) -> List[PublicPricingRead]:
        stmt = (
            select(PricingRule)
            .join(Sport, Sport.id == PricingRule.sport_id)
            .options(joinedload(PricingRule.sport))
            .where(
                PricingRule.is_active.is_(True),
                PricingRule.show_on_website.is_(True),
                Sport.is_active.is_(True),
                Sport.show_on_website.is_(True),
            )
            .order_by(Sport.name.asc(), PricingRule.rule_name.asc())
        )
        if sport_id is not None:
            stmt = stmt.where(PricingRule.sport_id == sport_id)
        rules = list(self.db.scalars(stmt).unique().all())
        return [
            PublicPricingRead(
                id=r.id,
                sport_id=r.sport_id,
                sport_name=r.sport.name,
                sport_slug=r.sport.slug,
                rule_name=r.rule_name,
                hourly_rate=r.hourly_rate,
                billing_increment_minutes=r.billing_increment_minutes,
                minimum_charge=r.minimum_charge,
                overtime_rate_per_hour=r.overtime_rate_per_hour,
                grace_period_minutes=r.grace_period_minutes,
                overtime_billing_unit_minutes=r.overtime_billing_unit_minutes,
                fixed_penalty_amount=r.fixed_penalty_amount,
                effective_from=r.effective_from,
                effective_to=r.effective_to,
                public_conditions=r.public_conditions,
            )
            for r in rules
        ]

    @staticmethod
    def _to_public_plan(plan: MembershipPlan) -> PublicMembershipPlanRead:
        hours = (Decimal(plan.included_minutes) / Decimal(60)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        grace_mins = int(plan.grace_minutes or 0)
        grace_hours = (Decimal(grace_mins) / Decimal(60)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        total_mins = plan.included_minutes + grace_mins
        total_hours = (Decimal(total_mins) / Decimal(60)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return PublicMembershipPlanRead(
            id=plan.id,
            name=plan.name,
            sport_id=plan.sport_id,
            sport_name=plan.sport.name if plan.sport else "Unknown",
            sport_slug=plan.sport.slug if plan.sport else "sport",
            price=plan.price,
            validity_days=plan.validity_days,
            included_minutes=plan.included_minutes,
            included_hours=hours,
            grace_minutes=grace_mins,
            grace_hours=grace_hours,
            total_available_minutes=total_mins,
            total_available_hours=total_hours,
            additional_hour_rate=plan.additional_hour_rate,
            description=plan.description,
            benefits=plan.benefits or [],
            terms=plan.terms,
            display_order=plan.display_order,
            is_active=plan.is_active,
        )

    def list_public_membership_plans(
        self, *, sport_id: Optional[uuid.UUID] = None
    ) -> List[PublicMembershipPlanRead]:
        stmt = (
            select(MembershipPlan)
            .join(Sport, Sport.id == MembershipPlan.sport_id)
            .options(joinedload(MembershipPlan.sport))
            .where(
                MembershipPlan.is_active.is_(True),
                MembershipPlan.show_on_website.is_(True),
                Sport.is_active.is_(True),
            )
            .order_by(MembershipPlan.display_order.asc(), MembershipPlan.price.asc())
        )
        if sport_id is not None:
            stmt = stmt.where(MembershipPlan.sport_id == sport_id)
        rows = list(self.db.scalars(stmt).unique().all())
        return [self._to_public_plan(p) for p in rows]

    def get_public_membership_plan(self, plan_id: uuid.UUID) -> PublicMembershipPlanRead:
        plan = self.db.scalar(
            select(MembershipPlan)
            .options(joinedload(MembershipPlan.sport))
            .where(
                MembershipPlan.id == plan_id,
                MembershipPlan.is_active.is_(True),
                MembershipPlan.show_on_website.is_(True),
            )
        )
        if plan is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Membership plan not found or not currently active.",
            )
        return self._to_public_plan(plan)

    def list_facilities(self, *, public_only: bool = False) -> List[FacilityInfoRead]:
        stmt = select(FacilityInfo).order_by(
            FacilityInfo.display_order.asc(), FacilityInfo.name.asc()
        )
        if public_only:
            stmt = stmt.where(FacilityInfo.is_active.is_(True), FacilityInfo.is_visible.is_(True))
        rows = list(self.db.scalars(stmt).all())
        return [FacilityInfoRead.model_validate(r) for r in rows]

    def create_facility(
        self,
        *,
        payload: FacilityInfoCreate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> FacilityInfoRead:
        if payload.sport_id is not None and self.db.get(Sport, payload.sport_id) is None:
            raise HTTPException(status_code=404, detail="Referenced sport not found.")
        row = FacilityInfo(
            sport_id=payload.sport_id,
            name=payload.name.strip(),
            sport_type=payload.sport_type.strip(),
            court_count=payload.court_count,
            description=payload.description.strip() if payload.description else None,
            amenities=[a.strip() for a in payload.amenities if a.strip()],
            equipment_info=payload.equipment_info.strip() if payload.equipment_info else None,
            operating_hours=payload.operating_hours.strip() if payload.operating_hours else None,
            location_note=payload.location_note.strip() if payload.location_note else None,
            rules=payload.rules.strip() if payload.rules else None,
            image_urls=[u.strip() for u in payload.image_urls if u.strip()],
            display_order=payload.display_order,
            is_visible=payload.is_visible,
            is_active=payload.is_active,
            updated_by=actor.id,
        )
        self.db.add(row)
        self.db.flush()
        self.audit.create(
            action="WEBSITE_FACILITY_CREATED",
            resource_type="facility_info",
            resource_id=str(row.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"name": row.name, "sport_type": row.sport_type},
        )
        self.db.commit()
        self.db.refresh(row)
        return FacilityInfoRead.model_validate(row)

    def update_facility(
        self,
        *,
        facility_id: uuid.UUID,
        payload: FacilityInfoUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> FacilityInfoRead:
        row = self.db.get(FacilityInfo, facility_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Facility record not found.")
        data = payload.model_dump(exclude_unset=True)
        if data.get("sport_id") is not None and self.db.get(Sport, data["sport_id"]) is None:
            raise HTTPException(status_code=404, detail="Referenced sport not found.")
        for field, value in data.items():
            if field in ("amenities", "image_urls") and value is not None:
                setattr(row, field, [str(v).strip() for v in value if str(v).strip()])
            elif isinstance(value, str):
                setattr(row, field, value.strip() or None)
            else:
                setattr(row, field, value)
        row.updated_by = actor.id

        self.audit.create(
            action="WEBSITE_FACILITY_UPDATED",
            resource_type="facility_info",
            resource_id=str(row.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"updated_fields": list(data.keys())},
        )
        self.db.commit()
        self.db.refresh(row)
        return FacilityInfoRead.model_validate(row)

    def delete_facility(
        self,
        *,
        facility_id: uuid.UUID,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> dict:
        row = self.db.get(FacilityInfo, facility_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Facility record not found.")
        name = row.name
        self.db.delete(row)
        self.audit.create(
            action="WEBSITE_FACILITY_DELETED",
            resource_type="facility_info",
            resource_id=str(facility_id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"name": name},
        )
        self.db.commit()
        return {"deleted": True, "id": str(facility_id)}

    def submit_enquiry(
        self,
        *,
        payload: PublicEnquiryCreate,
        ip_address: Optional[str] = None,
    ) -> PublicEnquiryRead:
        enquiry = PublicEnquiry(
            full_name=payload.full_name.strip(),
            mobile_number=payload.mobile_number.strip(),
            email=payload.email.lower().strip() if payload.email else None,
            sport_interest=payload.sport_interest.strip() if payload.sport_interest else None,
            subject=payload.subject.strip(),
            message=payload.message.strip(),
            status="NEW",
            ip_address=ip_address,
        )
        self.db.add(enquiry)
        self.db.commit()
        self.db.refresh(enquiry)
        return PublicEnquiryRead.model_validate(enquiry)

    def list_enquiries(
        self, *, status_filter: Optional[str] = None, limit: int = 100, offset: int = 0
    ) -> List[PublicEnquiryRead]:
        stmt = select(PublicEnquiry).order_by(PublicEnquiry.created_at.desc())
        if status_filter:
            stmt = stmt.where(PublicEnquiry.status == status_filter.upper())
        rows = list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
        return [PublicEnquiryRead.model_validate(r) for r in rows]

    def update_enquiry(
        self,
        *,
        enquiry_id: uuid.UUID,
        payload: PublicEnquiryUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> PublicEnquiryRead:
        row = self.db.get(PublicEnquiry, enquiry_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Enquiry not found.")
        if payload.status is not None:
            row.status = payload.status
        if payload.notes is not None:
            row.notes = payload.notes.strip() or None
        self.audit.create(
            action="PUBLIC_ENQUIRY_UPDATED",
            resource_type="public_enquiry",
            resource_id=str(row.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"status": row.status},
        )
        self.db.commit()
        self.db.refresh(row)
        return PublicEnquiryRead.model_validate(row)
