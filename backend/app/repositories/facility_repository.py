from datetime import date
from typing import List, Optional
import uuid

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.facility import FacilityCapacity, PricingRule, Sport


class FacilityRepository:
    """Database access operations for sports, capacities, and pricing rules."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_sports(self, *, active_only: Optional[bool] = None) -> List[Sport]:
        stmt = (
            select(Sport)
            .options(joinedload(Sport.capacity), joinedload(Sport.pricing_rules))
            .order_by(Sport.name.asc())
        )
        if active_only is not None:
            stmt = stmt.where(Sport.is_active.is_(active_only))
        return list(self.db.scalars(stmt).unique().all())

    def get_sport_by_id(self, sport_id: uuid.UUID) -> Optional[Sport]:
        stmt = (
            select(Sport)
            .options(joinedload(Sport.capacity), joinedload(Sport.pricing_rules))
            .where(Sport.id == sport_id)
        )
        return self.db.scalar(stmt)

    def get_sport_by_name_or_slug(self, name: str, slug: str) -> Optional[Sport]:
        stmt = select(Sport).where(or_(Sport.name.ilike(name.strip()), Sport.slug == slug))
        return self.db.scalar(stmt)

    def list_pricing_rules(
        self,
        *,
        sport_id: Optional[uuid.UUID] = None,
        active_only: Optional[bool] = None,
    ) -> List[PricingRule]:
        stmt = (
            select(PricingRule)
            .options(joinedload(PricingRule.sport))
            .order_by(PricingRule.created_at.desc())
        )
        if sport_id is not None:
            stmt = stmt.where(PricingRule.sport_id == sport_id)
        if active_only is not None:
            stmt = stmt.where(PricingRule.is_active.is_(active_only))
        return list(self.db.scalars(stmt).unique().all())

    def get_pricing_rule_by_id(self, rule_id: uuid.UUID) -> Optional[PricingRule]:
        stmt = (
            select(PricingRule)
            .options(joinedload(PricingRule.sport))
            .where(PricingRule.id == rule_id)
        )
        return self.db.scalar(stmt)

    def get_effective_pricing_rule(
        self, *, sport_id: uuid.UUID, on_date: date
    ) -> Optional[PricingRule]:
        stmt = (
            select(PricingRule)
            .where(
                and_(
                    PricingRule.sport_id == sport_id,
                    PricingRule.is_active.is_(True),
                    or_(
                        PricingRule.effective_from.is_(None),
                        PricingRule.effective_from <= on_date,
                    ),
                    or_(
                        PricingRule.effective_to.is_(None),
                        PricingRule.effective_to >= on_date,
                    ),
                )
            )
            .order_by(PricingRule.effective_from.desc().nullslast(), PricingRule.updated_at.desc())
        )
        return self.db.scalar(stmt)
