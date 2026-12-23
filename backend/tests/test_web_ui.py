"""Automated tests for Account-Based SaaS Auth Flow & Enterprise Django Templates UI."""

from datetime import datetime, timezone

from django.core.signing import TimestampSigner
from django.test import TestCase

from apps.accounts.models import User, Workspace, WorkspaceSettings
from apps.business.models import BusinessProfile, KnowledgeFact
from apps.simulation.models import SimulationClock


class WebTemplatesUITests(TestCase):
    def setUp(self):
        self.ws = Workspace.objects.create(name="HireFlow WebTest", slug="hf-webtest", is_demo=True)
        WorkspaceSettings.objects.create(workspace=self.ws)
        SimulationClock.objects.create(
            workspace=self.ws,
            current_time=datetime(2026, 12, 23, 9, 0, 0, tzinfo=timezone.utc),
            day_number=1,
        )
        BusinessProfile.objects.create(workspace=self.ws, name="HireFlow AI", description="Test.")
        KnowledgeFact.objects.create(workspace=self.ws, fact_code="HF-001", statement="Centralized interface.")
        self.owner = User.objects.create_user(
            email="owner@webtest.example", password="StrongPassword123!", full_name="Owner",
            workspace=self.ws, role=User.Role.OWNER,
            email_verified=True, onboarding_completed=True, onboarding_step=7,
        )
        self.new_user = User.objects.create_user(
            email="new@webtest.example", password="StrongPassword123!", full_name="New Rep",
            workspace=self.ws, role=User.Role.REP,
            email_verified=True, onboarding_completed=False, onboarding_step=1,
        )

    def test_welcome_page_renders_for_unauthenticated(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Create Free Account")

    def test_protected_dashboard_redirects_unauthenticated_to_login(self):
        resp = self.client.get("/dashboard/")
        self.assertRedirects(resp, "/login/?next=/dashboard/", fetch_redirect_response=False)

    def test_full_registration_verification_and_isolated_workspace_flow(self):
        # 1. Register brand new user
        r = self.client.post("/register/", {
            "full_name": "Sara Khan",
            "email": "sara@newcompany.example",
            "company_name": "NewCo SaaS",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "terms": "on",
        })
        self.assertRedirects(r, "/verify-email/", fetch_redirect_response=False)
        sara = User.objects.get(email="sara@newcompany.example")
        self.assertFalse(sara.email_verified)
        self.assertIsNone(sara.workspace)  # NEVER joins existing workspace!

        # 2. Verify email via signed token
        signer = TimestampSigner(salt="salespilot-email-verify")
        token = signer.sign(str(sara.id))
        r2 = self.client.get(f"/verify-email/{token}/")
        self.assertRedirects(r2, "/workspace/create/", fetch_redirect_response=False)
        sara.refresh_from_db()
        self.assertTrue(sara.email_verified)

        # 3. Create isolated workspace
        r3 = self.client.post("/workspace/create/", {
            "workspace_name": "NewCo GTM",
            "company_name": "NewCo SaaS",
            "industry": "B2B Software",
        })
        self.assertRedirects(r3, "/onboarding/", fetch_redirect_response=False)
        sara.refresh_from_db()
        self.assertIsNotNone(sara.workspace)
        self.assertNotEqual(sara.workspace_id, self.ws.id)

    def test_duplicate_email_registration_rejected(self):
        r = self.client.post("/register/", {
            "full_name": "Dup User",
            "email": "owner@webtest.example",
            "company_name": "DupCo",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "terms": "on",
        })
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "already exists")

    def test_forgot_password_page_renders(self):
        self.assertEqual(self.client.get("/forgot-password/").status_code, 200)

    def test_new_user_redirects_to_onboarding(self):
        self.client.force_login(self.new_user)
        resp = self.client.get("/dashboard/")
        self.assertRedirects(resp, "/onboarding/", fetch_redirect_response=False)

    def test_all_enterprise_pages_render_200(self):
        self.client.force_login(self.owner)
        routes = [
            "/dashboard/", "/onboarding/", "/business/", "/knowledge/", "/research/",
            "/icp/", "/discovery/", "/leads/", "/agents/", "/campaigns/",
            "/approvals/", "/email/", "/linkedin/", "/phone/", "/inbox/",
            "/pipeline/", "/meetings/", "/analytics/", "/learning/", "/governance/",
        ]
        for route in routes:
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 200, f"Route {route} returned {resp.status_code}")
