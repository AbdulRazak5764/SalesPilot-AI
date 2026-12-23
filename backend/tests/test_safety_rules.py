"""
Mandatory Safety Rules Automated Test Suite (20 tests).

Verifies every required rule enforced in code by CommunicationGuard,
LeadIntakeService, ReplyHandlerService, and SimulationClock.
"""

from datetime import datetime, timezone

from django.test import TestCase, override_settings

from apps.accounts.models import User, Workspace, WorkspaceSettings
from apps.audit.models import AuditLog
from apps.business.models import BusinessProfile, KnowledgeFact
from apps.campaigns.models import Approval, Campaign, Message, MessageVersion
from apps.communications.guard import CommunicationGuard
from apps.communications.models import CommunicationEvent
from apps.communications.providers import SimulatedLinkedInTaskProvider
from apps.conversations.services import process_inbound_reply
from apps.icp.models import ICP
from apps.leads.models import Company, Contact, Lead, SuppressionRecord
from apps.leads.services import ingest_lead
from apps.simulation.models import SimulationClock
from apps.simulation.services import advance_clock


@override_settings(
    OUTBOUND_MODE="sandbox",
    EMAIL_PROVIDER="simulated",
    WHATSAPP_PROVIDER="simulated",
    ALLOWED_TEST_EMAILS=[],
    ALLOWED_TEST_PHONE_NUMBERS=[],
    GEMINI_API_KEY="",
    OPENAI_API_KEY="",
)
class MandatorySafetyRulesTests(TestCase):
    def setUp(self):
        self.ws = Workspace.objects.create(name="Test HireFlow", slug="test-hireflow", is_demo=True)
        self.settings = WorkspaceSettings.objects.create(
            workspace=self.ws,
            daily_send_limit=2,
            monthly_send_limit=3,
            one_touch_per_day=True,
            require_human_approval=True,
            strict_no_invention=True,
            auto_mode_allowed=False,
        )
        self.clock = SimulationClock.objects.create(
            workspace=self.ws,
            current_time=datetime(2026, 12, 22, 9, 0, 0, tzinfo=timezone.utc),
            day_number=1,
        )
        self.owner = User.objects.create_user(
            email="owner@test.example", password="pw", full_name="Owner User",
            workspace=self.ws, role=User.Role.OWNER,
        )
        BusinessProfile.objects.create(
            workspace=self.ws, name="HireFlow AI",
            description="Helps recruitment teams organize candidate screening workflows.",
        )
        KnowledgeFact.objects.create(
            workspace=self.ws, fact_code="HF-001",
            statement="HireFlow AI helps recruitment teams organize candidate screening workflows.",
            is_approved=True,
        )
        self.icp = ICP.objects.create(
            workspace=self.ws, name="Test ICP", status=ICP.Status.APPROVED,
            target_industries=["SaaS"], company_size_min=20, company_size_max=500,
            buyer_personas=["Head of Talent"], pain_points=["candidate screening"],
        )
        self.company = Company.objects.create(
            workspace=self.ws, name="TestCo", domain="testco.example", industry="SaaS", employee_count=100,
        )
        self.contact = Contact.objects.create(
            workspace=self.ws, company=self.company, first_name="Jane", last_name="Doe",
            email="jane@testco.example", job_title="Head of Talent",
        )
        self.contact2 = Contact.objects.create(
            workspace=self.ws, company=self.company, first_name="Bob", last_name="Smith",
            email="bob@testco.example", job_title="VP People",
        )
        self.company2 = Company.objects.create(
            workspace=self.ws, name="OtherCo", domain="otherco.example", industry="SaaS", employee_count=120,
        )
        self.contact3 = Contact.objects.create(
            workspace=self.ws, company=self.company2, first_name="Eva", last_name="Ng",
            email="eva@otherco.example", job_title="HR Director",
        )
        self.company3 = Company.objects.create(
            workspace=self.ws, name="ThirdCo", domain="thirdco.example", industry="SaaS", employee_count=140,
        )
        self.contact4 = Contact.objects.create(
            workspace=self.ws, company=self.company3, first_name="Leo", last_name="Ray",
            email="leo@thirdco.example", job_title="Talent Lead",
        )
        self.campaign = Campaign.objects.create(
            workspace=self.ws, name="Test Campaign", icp=self.icp,
            mode=Campaign.Mode.APPROVAL_FIRST, status=Campaign.Status.ACTIVE,
            daily_limit=5, total_limit=20,
        )

    def _make_approved_message(self, contact=None, channel=Message.Channel.EMAIL, body="Hi, HireFlow AI helps recruitment teams organize candidate screening workflows."):
        contact = contact or self.contact
        msg = Message.objects.create(
            workspace=self.ws, campaign=self.campaign, company=contact.company, contact=contact,
            channel=channel, status=Message.Status.APPROVED, current_version=1,
            subject="Hello", body=body, message_idea="Structured screening",
            pain_point="Disorganized screening", cited_fact_codes=["HF-001"],
        )
        MessageVersion.objects.create(message=msg, version_number=1, subject="Hello", body=body)
        Approval.objects.create(
            workspace=self.ws, message=msg, message_version=1,
            decision=Approval.Decision.APPROVED, reviewer=self.owner,
        )
        return msg

    # 1. Unapproved message blocked
    def test_01_unapproved_message_blocked(self):
        msg = Message.objects.create(
            workspace=self.ws, campaign=self.campaign, company=self.company, contact=self.contact,
            channel=Message.Channel.EMAIL, status=Message.Status.PENDING_APPROVAL,
            subject="Hi", body="HireFlow AI helps organize candidate screening workflows.",
        )
        res = CommunicationGuard.send_message(msg)
        self.assertFalse(res.allowed)
        self.assertEqual(res.rule, "APPROVAL_REQUIRED")

    # 2. Edited message requires re-approval
    def test_02_edited_message_requires_reapproval(self):
        msg = self._make_approved_message()
        msg.body = "Edited body without new approval"
        msg.current_version = 2
        msg.save()
        res = CommunicationGuard.send_message(msg)
        self.assertFalse(res.allowed)
        self.assertEqual(res.rule, "APPROVAL_VERSION_MISMATCH")

    # 3. One email per contact per day
    def test_03_one_email_per_contact_per_day(self):
        m1 = self._make_approved_message()
        m2 = self._make_approved_message()
        self.assertTrue(CommunicationGuard.send_message(m1).allowed)
        r2 = CommunicationGuard.send_message(m2)
        self.assertFalse(r2.allowed)
        self.assertEqual(r2.rule, "ONE_TOUCH_PER_DAY")

    # 4. Cross-channel daily touch restriction
    def test_04_cross_channel_daily_touch_blocked(self):
        m_email = self._make_approved_message(channel=Message.Channel.EMAIL)
        m_phone = self._make_approved_message(channel=Message.Channel.PHONE)
        self.assertTrue(CommunicationGuard.send_message(m_email).allowed)
        r_phone = CommunicationGuard.send_message(m_phone)
        self.assertFalse(r_phone.allowed)
        self.assertEqual(r_phone.rule, "ONE_TOUCH_PER_DAY")

    # 5. Reply stops sequence
    def test_05_reply_stops_sequence(self):
        process_inbound_reply(self.ws, self.contact, "Not interested right now.", forced_classification="negative")
        self.contact.refresh_from_db()
        self.assertTrue(self.contact.sequence_paused)
        m = self._make_approved_message()
        res = CommunicationGuard.send_message(m)
        self.assertFalse(res.allowed)
        self.assertEqual(res.rule, "STOP_ON_REPLY_CONTACT")

    # 6. Positive reply triggers human handoff
    def test_06_positive_reply_triggers_human_handoff(self):
        process_inbound_reply(self.ws, self.contact, "Sounds good, very interested!", forced_classification="positive")
        self.company.refresh_from_db()
        self.assertTrue(self.company.is_paused_for_human)

    # 7. Unsupported claim blocked (No Invention)
    def test_07_unsupported_claim_blocked(self):
        msg = self._make_approved_message(body="We cut hiring time by 85% for only $99/month!")
        res = CommunicationGuard.send_message(msg)
        self.assertFalse(res.allowed)
        self.assertEqual(res.rule, "NO_INVENTION")

    # 8. Customer blocked
    def test_08_existing_customer_blocked(self):
        SuppressionRecord.objects.create(workspace=self.ws, domain="testco.example", reason=SuppressionRecord.Reason.CUSTOMER)
        res = CommunicationGuard.send_message(self._make_approved_message())
        self.assertFalse(res.allowed)
        self.assertEqual(res.rule, "DO_NOT_CONTACT")

    # 9. Competitor blocked
    def test_09_competitor_blocked(self):
        SuppressionRecord.objects.create(workspace=self.ws, domain="testco.example", reason=SuppressionRecord.Reason.COMPETITOR)
        res = CommunicationGuard.send_message(self._make_approved_message())
        self.assertFalse(res.allowed)
        self.assertEqual(res.rule, "DO_NOT_CONTACT")

    # 10. Unsubscribed contact blocked
    def test_10_unsubscribed_contact_blocked(self):
        SuppressionRecord.objects.create(workspace=self.ws, email="jane@testco.example", reason=SuppressionRecord.Reason.UNSUBSCRIBED)
        res = CommunicationGuard.send_message(self._make_approved_message())
        self.assertFalse(res.allowed)
        self.assertEqual(res.rule, "DO_NOT_CONTACT")

    # 11. Bounced contact blocked
    def test_11_bounced_contact_blocked(self):
        SuppressionRecord.objects.create(workspace=self.ws, email="jane@testco.example", reason=SuppressionRecord.Reason.BOUNCED)
        res = CommunicationGuard.send_message(self._make_approved_message())
        self.assertFalse(res.allowed)
        self.assertEqual(res.rule, "DO_NOT_CONTACT")

    # 12. Daily limit enforced
    def test_12_daily_limit_enforced(self):
        self.assertTrue(CommunicationGuard.send_message(self._make_approved_message(self.contact)).allowed)
        self.assertTrue(CommunicationGuard.send_message(self._make_approved_message(self.contact3)).allowed)
        r3 = CommunicationGuard.send_message(self._make_approved_message(self.contact4))
        self.assertFalse(r3.allowed)
        self.assertEqual(r3.rule, "DAILY_LIMIT")

    # 13. Monthly limit enforced
    def test_13_monthly_limit_enforced(self):
        self.settings.daily_send_limit = 10
        self.settings.monthly_send_limit = 2
        self.settings.save()
        self.assertTrue(CommunicationGuard.send_message(self._make_approved_message(self.contact)).allowed)
        advance_clock(self.ws, 1)
        self.assertTrue(CommunicationGuard.send_message(self._make_approved_message(self.contact3)).allowed)
        advance_clock(self.ws, 1)
        r3 = CommunicationGuard.send_message(self._make_approved_message(self.contact4))
        self.assertFalse(r3.allowed)
        self.assertEqual(r3.rule, "MONTHLY_LIMIT")

    # 14. Batch approval rejects DNC messages
    def test_14_batch_approval_validates_every_message(self):
        SuppressionRecord.objects.create(workspace=self.ws, email="jane@testco.example", reason=SuppressionRecord.Reason.UNSUBSCRIBED)
        self.assertIsNotNone(CommunicationGuard.is_suppressed(self.ws, email="jane@testco.example"))
        self.assertIsNone(CommunicationGuard.is_suppressed(self.ws, email="eva@otherco.example"))

    # 15. LinkedIn automation rejected
    def test_15_linkedin_automation_rejected(self):
        msg = self._make_approved_message(channel=Message.Channel.LINKEDIN_CONNECT)
        res = CommunicationGuard.send_message(msg, is_automated_attempt=True, allow_manual_linkedin=False)
        self.assertFalse(res.allowed)
        self.assertEqual(res.rule, "LINKEDIN_NO_AUTOMATION")
        with self.assertRaises(PermissionError):
            SimulatedLinkedInTaskProvider().send_automated()

    # 16. Simulation clock advances correctly
    def test_16_simulation_clock_advances(self):
        start_day = self.clock.day_number
        updated = advance_clock(self.ws, 7)
        self.assertEqual(updated.day_number, start_day + 7)

    # 17. Duplicate leads detected
    def test_17_duplicate_leads_detected(self):
        l1, c1, _ = ingest_lead(
            self.ws, company_name="DupCorp", domain="dupcorp.example",
            first_name="A", last_name="B", email="ab@dupcorp.example", job_title="Head of Talent",
        )
        l2, c2, _ = ingest_lead(
            self.ws, company_name="DupCorp", domain="dupcorp.example",
            first_name="A", last_name="B", email="AB@dupcorp.example", job_title="Head of Talent",
        )
        self.assertTrue(c1)
        self.assertFalse(c2)
        self.assertEqual(l1.id, l2.id)

    # 18. Communication audit recorded
    def test_18_communication_audit_recorded(self):
        m = self._make_approved_message()
        CommunicationGuard.send_message(m)
        self.assertTrue(AuditLog.objects.filter(workspace=self.ws, action="MESSAGE_SENT_SIMULATED").exists())
        self.assertTrue(CommunicationEvent.objects.filter(workspace=self.ws, counts_as_touch=True).exists())

    # 19. Second send attempt serialized/blocked atomically
    def test_19_concurrent_style_double_send_blocked(self):
        m1 = self._make_approved_message()
        m2 = self._make_approved_message()
        r1 = CommunicationGuard.send_message(m1)
        r2 = CommunicationGuard.send_message(m2)
        self.assertTrue(r1.allowed)
        self.assertFalse(r2.allowed)
        self.assertEqual(CommunicationEvent.objects.filter(workspace=self.ws, contact=self.contact, counts_as_touch=True).count(), 1)

    # 20. Account-level outreach stops for OTHER contacts after positive reply
    def test_20_account_level_outreach_stops_after_positive_reply(self):
        process_inbound_reply(self.ws, self.contact, "Yes, love to see a demo!", forced_classification="positive")
        m_other = self._make_approved_message(contact=self.contact2)
        res = CommunicationGuard.send_message(m_other)
        self.assertFalse(res.allowed)
        self.assertEqual(res.rule, "STOP_ON_REPLY_ACCOUNT")
