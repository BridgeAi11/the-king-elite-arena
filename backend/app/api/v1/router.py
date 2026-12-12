from fastapi import APIRouter

from app.api.v1 import (
    attendance,
    audit_logs,
    auth,
    biometrics,
    bookings,
    bootstrap,
    customers,
    facility,
    health,
    invoices,
    membership_plans,
    memberships,
    notifications,
    payments,
    pricing,
    public,
    reports,
    sessions,
    sports,
    users,
    website,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(bootstrap.router)
api_router.include_router(public.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(customers.router)
api_router.include_router(sports.router)
api_router.include_router(pricing.router)
api_router.include_router(bookings.router)
api_router.include_router(sessions.router)
api_router.include_router(attendance.router)
api_router.include_router(facility.router)
api_router.include_router(membership_plans.router)
api_router.include_router(memberships.router)
api_router.include_router(payments.router)
api_router.include_router(invoices.router)
api_router.include_router(reports.router)
api_router.include_router(biometrics.router)
api_router.include_router(notifications.router)
api_router.include_router(audit_logs.router)
api_router.include_router(website.router)
