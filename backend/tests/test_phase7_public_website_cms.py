from app.api.v1.public import enquiry_rate_limiter
from app.core.config import settings


def _login(client, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_public_endpoints_accessible_without_auth_and_sanitize_internal_fields(client) -> None:
    """Verify /api/v1/public/* returns 200 without auth and never leaks internal operational data."""
    settings_res = client.get("/api/v1/public/site-settings")
    assert settings_res.status_code == 200
    settings_body = settings_res.json()
    assert settings_body["website_title"] == "The King Elite Arena"
    assert settings_body["logo_url"] == "/assets/king-elite-logo.png"

    sports_res = client.get("/api/v1/public/sports")
    assert sports_res.status_code == 200
    sports_body = sports_res.json()
    assert len(sports_body) >= 2
    for sport in sports_body:
        assert "current_occupancy" not in sport
        assert "max_players" in sport
        assert "hourly_rate" in sport

    facilities_res = client.get("/api/v1/public/facilities")
    assert facilities_res.status_code == 200
    assert len(facilities_res.json()) >= 2
    for facility in facilities_res.json():
        assert "current_occupancy" not in facility

    pricing_res = client.get("/api/v1/public/pricing")
    assert pricing_res.status_code == 200
    for rule in pricing_res.json():
        assert "allow_manual_waiver_roles" not in rule

    plans_res = client.get("/api/v1/public/membership-plans")
    assert plans_res.status_code == 200


def test_admin_cms_updates_propagate_to_public_website(client) -> None:
    """Admin updates to settings, facilities, sports, pricing, and membership plans appear live."""
    admin_headers = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)

    # 1. Update site settings via Admin CMS
    put_res = client.put(
        "/api/v1/website/settings",
        headers=admin_headers,
        json={
            "hero_heading": "Championship Badminton & Pickleball Hub",
            "phone": "+91 98765 43210",
            "email": "frontdesk@kingelitearena.com",
            "operating_hours": "05:30 AM - 11:00 PM Daily",
        },
    )
    assert put_res.status_code == 200
    public_settings = client.get("/api/v1/public/site-settings").json()
    assert public_settings["hero_heading"] == "Championship Badminton & Pickleball Hub"
    assert public_settings["phone"] == "+91 98765 43210"
    assert public_settings["operating_hours"] == "05:30 AM - 11:00 PM Daily"

    # 2. Facility CRUD & visibility toggle
    badminton = next(s for s in client.get("/api/v1/public/sports").json() if s["slug"] == "badminton")
    create_fac = client.post(
        "/api/v1/website/facilities",
        headers=admin_headers,
        json={
            "sport_id": badminton["id"],
            "name": "Tournament Synthetic Arena",
            "sport_type": "Badminton",
            "court_count": 6,
            "description": "Shared competition synthetic mats with glare-free LED lighting.",
            "amenities": ["BWF Approved Mats", "Pro LED Lighting"],
            "display_order": 5,
            "is_visible": True,
            "is_active": True,
        },
    )
    assert create_fac.status_code == 201
    fac_id = create_fac.json()["id"]
    public_fac_ids = [f["id"] for f in client.get("/api/v1/public/facilities").json()]
    assert fac_id in public_fac_ids

    # Hide facility -> disappears from public endpoint immediately
    hide_fac = client.patch(
        f"/api/v1/website/facilities/{fac_id}",
        headers=admin_headers,
        json={"is_visible": False},
    )
    assert hide_fac.status_code == 200
    assert fac_id not in [f["id"] for f in client.get("/api/v1/public/facilities").json()]

    # Delete facility
    del_fac = client.delete(f"/api/v1/website/facilities/{fac_id}", headers=admin_headers)
    assert del_fac.status_code == 200

    # 3. Membership plan visibility & inactive filtering
    visible_plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "King Elite Badminton Gold",
            "sport_id": badminton["id"],
            "validity_days": 30,
            "included_minutes": 1800,
            "price": 3200,
            "additional_hour_rate": 250,
            "description": "30-day flexible shared court membership.",
            "benefits": ["Priority peak-hour access", "Flexible individual session timer"],
            "display_order": 1,
            "show_on_website": True,
            "is_active": True,
        },
    )
    assert visible_plan.status_code == 201
    v_plan_id = visible_plan.json()["id"]

    hidden_plan = client.post(
        "/api/v1/membership-plans",
        headers=admin_headers,
        json={
            "name": "Internal Corporate Draft",
            "sport_id": badminton["id"],
            "validity_days": 60,
            "included_minutes": 3000,
            "price": 5000,
            "additional_hour_rate": 200,
            "show_on_website": False,
            "is_active": True,
        },
    )
    assert hidden_plan.status_code == 201
    h_plan_id = hidden_plan.json()["id"]

    public_plans = client.get("/api/v1/public/membership-plans").json()
    public_plan_ids = [p["id"] for p in public_plans]
    assert v_plan_id in public_plan_ids
    assert h_plan_id not in public_plan_ids

    # Public detail route works for active visible plan, returns 404 for hidden
    assert client.get(f"/api/v1/public/membership-plans/{v_plan_id}").status_code == 200
    assert client.get(f"/api/v1/public/membership-plans/{h_plan_id}").status_code == 404


def test_public_enquiry_submission_rbac_and_rate_limiting(client) -> None:
    """Visitors submit enquiries (rate-limited); Staff cannot edit CMS settings/facilities but can handle enquiries."""
    enquiry_rate_limiter.reset()
    try:
        # Public enquiry submission succeeds without auth
        for idx in range(5):
            res = client.post(
                "/api/v1/public/enquiries",
                json={
                    "full_name": f"Visitor {idx}",
                    "mobile_number": f"987654321{idx}",
                    "email": f"visitor{idx}@example.com",
                    "sport_interest": "Badminton",
                    "subject": "Membership enquiry",
                    "message": "Interested in Badminton monthly plan timings.",
                },
            )
            assert res.status_code == 201

        # 6th enquiry from same IP within window is rate limited (429)
        rate_limited = client.post(
            "/api/v1/public/enquiries",
            json={
                "full_name": "Visitor 6",
                "mobile_number": "9876543219",
                "subject": "Membership enquiry",
                "message": "Testing enquiry rate limit.",
            },
        )
        assert rate_limited.status_code == 429

        # RBAC check: Staff forbidden from CMS settings & facility management, allowed for enquiries
        staff_headers = _login(client, settings.SEED_STAFF_EMAIL, settings.SEED_STAFF_PASSWORD)
        assert client.get("/api/v1/website/settings", headers=staff_headers).status_code == 403
        assert (
            client.put(
                "/api/v1/website/settings",
                headers=staff_headers,
                json={"hero_heading": "Unauthorized"},
            ).status_code
            == 403
        )
        assert client.get("/api/v1/website/facilities", headers=staff_headers).status_code == 403

        enquiries_res = client.get("/api/v1/website/enquiries", headers=staff_headers)
        assert enquiries_res.status_code == 200
        first_enquiry_id = enquiries_res.json()[0]["id"]

        patch_res = client.patch(
            f"/api/v1/website/enquiries/{first_enquiry_id}",
            headers=staff_headers,
            json={"status": "REVIEWED", "staff_notes": "Called customer about walk-in hours."},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["status"] == "REVIEWED"
    finally:
        enquiry_rate_limiter.reset()
