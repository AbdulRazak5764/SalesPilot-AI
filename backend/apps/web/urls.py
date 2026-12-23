from django.urls import path
from apps.web import views

urlpatterns = [
    path("login/", views.login_view, name="web-login"),
    path("logout/", views.logout_view, name="web-logout"),
    path("clock/advance/", views.advance_clock_view, name="web-advance-clock"),
    path("", views.dashboard_view, name="web-dashboard"),
    path("onboarding/", views.onboarding_view, name="web-onboarding"),
    path("business/", views.business_view, name="web-business"),
    path("knowledge/", views.knowledge_view, name="web-knowledge"),
    path("research/", views.research_view, name="web-research"),
    path("icp/", views.icp_view, name="web-icp"),
    path("discovery/", views.discovery_view, name="web-discovery"),
    path("leads/", views.leads_view, name="web-leads"),
    path("leads/<uuid:pk>/", views.lead_detail_view, name="web-lead-detail"),
    path("agents/", views.agents_view, name="web-agents"),
    path("campaigns/", views.campaigns_view, name="web-campaigns"),
    path("approvals/", views.approvals_view, name="web-approvals"),
    path("email/", views.email_view, name="web-email"),
    path("linkedin/", views.linkedin_view, name="web-linkedin"),
    path("phone/", views.phone_view, name="web-phone"),
    path("inbox/", views.inbox_view, name="web-inbox"),
    path("pipeline/", views.pipeline_view, name="web-pipeline"),
    path("meetings/", views.meetings_view, name="web-meetings"),
    path("analytics/", views.analytics_view, name="web-analytics"),
    path("learning/", views.learning_view, name="web-learning"),
    path("governance/", views.governance_view, name="web-governance"),
]
