"""Automated tests for the Enterprise Django Templates UI (zero Node.js/React)."""

from datetime import datetime, timezone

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
            email="owner@webtest.example", password="pw", full_name="Owner",
            workspace=self.ws, role=User.Role.OWNER, onboarding_completed=True, onboarding_step=7,
        )
        self.new_user = User.objects.create_user(
            email="new@webtest.example", password="pw", full_name="New Rep",
            workspace=self.ws, role=User.Role.REP, onboarding_completed=False, onboarding_step=1,
        )

    def test_unauthenticated_redirects_to_login(self):
        resp = self.client.get("/")
        self.assertRedirects(resp, "/login/?next=/", fetch_redirect_response=False)

    def test_new_user_redirects_to_onboarding(self):
        self.client.force_login(self.new_user)
        resp = self.client.get("/")
        self.assertRedirects(resp, "/onboarding/", fetch_redirect_response=False)

    def test_all_enterprise_pages_render_200(self):
        self.client.force_login(self.owner)
        routes = [
            "/", "/onboarding/", "/business/", "/knowledge/", "/research/",
            "/icp/", "/discovery/", "/leads/", "/agents/", "/campaigns/",
            "/approvals/", "/email/", "/linkedin/", "/phone/", "/inbox/",
            "/pipeline/", "/meetings/", "/analytics/", "/learning/", "/governance/",
        ]
        for route in routes:
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 200, f"Route {route} returned {resp.status_code}")
