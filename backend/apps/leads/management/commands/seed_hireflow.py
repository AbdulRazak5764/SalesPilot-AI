"""
Management command: python manage.py seed_hireflow [--reset]

Creates the fictional 'HireFlow AI' demo workspace with:
- 2 demo users (Owner & Rep)
- Approved product knowledge facts (NO invented pricing, customers, or stats)
- 1 approved ICP + version history
- 10 fictional companies & 20 fictional contacts
- Suppression list (existing customer, competitor, unsubscribed, bounced)
- 2 campaigns
- Pending approvals, manual LinkedIn tasks, simulated email/phone messages
- Positive & negative replies, conversations, booked meeting, learning recs, audit trail
"""

from datetime import datetime, timedelta, timezone

from django.core.management.base import BaseCommand
from django.utils import timezone as dj_tz

from apps.accounts.models import User, Workspace, WorkspaceSettings
from apps.agents.models import AgentExecution
from apps.analytics.models import LearningRecommendation
from apps.audit.models import AuditLog
from apps.audit.services import log_audit
from apps.business.models import BusinessProfile, KnowledgeFact, KnowledgeSource
from apps.campaigns.models import Approval, Campaign, CampaignLead, Message, MessageVersion, OutreachSequence, SequenceStep
from apps.communications.models import CommunicationEvent
from apps.conversations.models import Conversation, Reply
from apps.icp.models import ICP, ICPVersion
from apps.leads.models import BuyingSignal, Company, Contact, Lead, LeadScore, SuppressionRecord
from apps.leads.services import ingest_lead
from apps.pipeline.models import Meeting, PipelineAccount
from apps.simulation.models import SimulationClock, SimulationEvent


class Command(BaseCommand):
    help = "Seed the fictional HireFlow AI workspace for SalesPilot AI."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Wipe and re-seed HireFlow AI demo data.")

    def handle(self, *args, **options):
        ws = Workspace.objects.filter(slug="hireflow-ai").first()
        if ws and options["reset"]:
            self.stdout.write("Resetting HireFlow AI demo workspace...")
            ws.delete()
            ws = None
        elif ws and Lead.objects.filter(workspace=ws).exists():
            self.stdout.write(self.style.SUCCESS("HireFlow AI workspace already seeded. Use --reset to rebuild."))
            return

        if not ws:
            ws = Workspace.objects.create(name="HireFlow AI", slug="hireflow-ai", is_demo=True)

        settings_obj, _ = WorkspaceSettings.objects.get_or_create(
            workspace=ws,
            defaults={
                "daily_send_limit": 10,
                "monthly_send_limit": 200,
                "default_campaign_limit": 50,
                "one_touch_per_day": True,
                "require_human_approval": True,
                "strict_no_invention": True,
                "auto_mode_allowed": False,
                "simulation_only": True,
            },
        )

        clock, _ = SimulationClock.objects.get_or_create(
            workspace=ws,
            defaults={"current_time": datetime(2026, 12, 22, 9, 0, 0, tzinfo=timezone.utc), "day_number": 1},
        )

        owner, created = User.objects.get_or_create(
            email="owner@hireflow.example",
            defaults={
                "full_name": "Alex Rivera",
                "role": User.Role.OWNER,
                "workspace": ws,
                "is_staff": True,
                "is_superuser": True,
                "onboarding_completed": True,
                "onboarding_step": 7,
                "email_verified": True,
            },
        )
        if created:
            owner.set_password("SalesPilot123!")
            owner.save()

        rep, created = User.objects.get_or_create(
            email="rep@hireflow.example",
            defaults={
                "full_name": "Maya Chen",
                "role": User.Role.REP,
                "workspace": ws,
                "onboarding_completed": False,
                "onboarding_step": 1,
                "email_verified": True,
            },
        )
        if created:
            rep.set_password("SalesPilot123!")
            rep.save()

        BusinessProfile.objects.update_or_create(
            workspace=ws,
            defaults={
                "name": "HireFlow AI",
                "website": "https://hireflow-ai.example",
                "tagline": "Structured recruitment workflow automation for modern hiring teams.",
                "description": (
                    "HireFlow AI is a fictional B2B recruitment workflow automation software product "
                    "that helps recruitment teams organize candidate screening workflows, supports "
                    "structured resume review workflows, and provides a centralized recruitment workflow interface."
                ),
                "industry": "HR & Recruiting Software",
                "target_region": "North America & Europe",
                "value_proposition": (
                    "Replace scattered spreadsheets and ad-hoc resume handoffs with a single "
                    "centralized, structured recruitment workflow interface."
                ),
                "is_fictional": True,
            },
        )

        source, _ = KnowledgeSource.objects.get_or_create(
            workspace=ws,
            title="HireFlow AI Approved Product Overview (Fictional)",
            defaults={
                "source_type": KnowledgeSource.SourceType.PRODUCT_DOC,
                "url": "https://hireflow-ai.example/product",
                "content": (
                    "Approved product facts only. No pricing, customer names, testimonials, "
                    "integrations, or performance statistics are approved for external claims."
                ),
                "is_approved": True,
            },
        )

        facts_data = [
            ("HF-001", KnowledgeFact.Category.CAPABILITY, "HireFlow AI helps recruitment teams organize candidate screening workflows.", ["screening", "workflows", "candidate"]),
            ("HF-002", KnowledgeFact.Category.WORKFLOW, "HireFlow AI supports structured resume review workflows.", ["resume", "review", "structured"]),
            ("HF-003", KnowledgeFact.Category.FEATURE, "HireFlow AI provides a centralized recruitment workflow interface.", ["centralized", "interface", "recruitment"]),
            ("HF-004", KnowledgeFact.Category.CONSTRAINT, "Do not claim unapproved pricing, customer logos, integrations, or percentage metrics.", ["no-invention", "guardrail"]),
        ]
        for code, cat, stmt, kws in facts_data:
            KnowledgeFact.objects.get_or_create(
                workspace=ws,
                fact_code=code,
                defaults={"source": source, "category": cat, "statement": stmt, "keywords": kws, "is_approved": True},
            )

        icp, _ = ICP.objects.get_or_create(
            workspace=ws,
            name="Mid-Market SaaS & Tech Hiring Teams",
            defaults={
                "status": ICP.Status.APPROVED,
                "target_industries": ["SaaS", "Technology", "FinTech", "Healthcare Tech", "Staffing & Recruiting"],
                "company_size_min": 40,
                "company_size_max": 500,
                "buyer_personas": ["Head of Talent Acquisition", "VP of People", "Director of Recruiting", "Recruiting Operations Manager"],
                "pain_points": [
                    "Disorganized candidate screening workflows across spreadsheets",
                    "Slow resume review handoffs between recruiters and hiring managers",
                    "Lack of a centralized recruitment workflow interface",
                ],
                "buying_signals": [
                    "Active hiring surge (5+ open roles)",
                    "Hiring a Recruiting Operations or Talent lead",
                    "Expanding product or engineering teams",
                ],
                "exclusions": ["Existing customers", "Direct competitors", "Companies under 20 employees"],
                "rationale": "Teams scaling past 40 employees experience immediate friction from unstructured screening and email-based resume reviews.",
                "approved_by": owner,
                "approved_at": dj_tz.now(),
            },
        )
        ICPVersion.objects.get_or_create(
            icp=icp,
            version_number=1,
            defaults={
                "snapshot": {
                    "target_industries": icp.target_industries,
                    "company_size_min": icp.company_size_min,
                    "company_size_max": icp.company_size_max,
                    "buyer_personas": icp.buyer_personas,
                },
                "change_note": "Approved initial ICP for HireFlow AI demo.",
                "created_by": owner,
            },
        )

        # Suppression Records (Do Not Contact list)
        suppressions = [
            ("", "acmecustomer.example", "Acme Talent Group (Fictional)", SuppressionRecord.Reason.CUSTOMER, "Existing paying customer — never prospect."),
            ("", "rivalhire.example", "RivalHire Software (Fictional)", SuppressionRecord.Reason.COMPETITOR, "Direct recruiting software competitor."),
            ("sam.optout@cloudpeak.example", "", "CloudPeak Labs (Fictional)", SuppressionRecord.Reason.UNSUBSCRIBED, "Opted out via email reply."),
            ("dana.bounce@vergeops.example", "", "VergeOps Tech (Fictional)", SuppressionRecord.Reason.BOUNCED, "Hard bounce detected on prior simulated email."),
        ]
        for email, domain, cname, reason, notes in suppressions:
            SuppressionRecord.objects.get_or_create(
                workspace=ws, email=email, domain=domain,
                defaults={"company_name": cname, "reason": reason, "notes": notes, "is_active": True},
            )

        # 10 fictional companies, 20 fictional contacts
        companies_contacts = [
            ("CloudPeak Labs", "cloudpeak.example", "SaaS", 140, "Austin, TX", "Hiring 8 software engineers in Q1", 19, [
                ("Priya", "Nair", "priya.nair@cloudpeak.example", "Head of Talent Acquisition", "Disorganized candidate screening workflows across spreadsheets"),
                ("Sam", "Optout", "sam.optout@cloudpeak.example", "Recruiting Coordinator", "Slow resume review handoffs"),
            ]),
            ("VergeOps Tech", "vergeops.example", "Technology", 220, "Seattle, WA", "Opened new platform engineering team", 18, [
                ("Jordan", "Blake", "jordan.blake@vergeops.example", "VP of People", "Lack of a centralized recruitment workflow interface"),
                ("Dana", "Bounce", "dana.bounce@vergeops.example", "Senior Recruiter", "Disorganized candidate screening workflows"),
            ]),
            ("FinBridge Systems", "finbridge.example", "FinTech", 190, "New York, NY", "Posted for a Recruiting Operations Manager", 19, [
                ("Rachel", "Gomez", "rachel.gomez@finbridge.example", "Director of Recruiting", "Slow resume review handoffs between recruiters and hiring managers"),
                ("Liam", "Brooks", "liam.brooks@finbridge.example", "People Operations Lead", "Lack of a centralized recruitment workflow interface"),
            ]),
            ("MedGrid Health", "medgrid.example", "Healthcare Tech", 310, "Boston, MA", "Expanding clinical support hiring by 40%", 18, [
                ("Sofia", "Alvarez", "sofia.alvarez@medgrid.example", "Head of People", "Disorganized candidate screening workflows across teams"),
                ("Ethan", "Cole", "ethan.cole@medgrid.example", "Talent Acquisition Manager", "Slow resume review handoffs"),
            ]),
            ("PulseStack AI", "pulsestack.example", "SaaS", 85, "San Francisco, CA", "Scaling GTM & product teams rapidly", 17, [
                ("Nadia", "Kowalski", "nadia.kowalski@pulsestack.example", "Head of Talent", "Lack of a centralized recruitment workflow interface"),
                ("Owen", "Price", "owen.price@pulsestack.example", "HR Manager", "Disorganized candidate screening workflows"),
            ]),
            ("TalentCraft Staffing", "talentcraft.example", "Staffing & Recruiting", 160, "Chicago, IL", "Hiring 6 account recruiters", 18, [
                ("Chloe", "Bennett", "chloe.bennett@talentcraft.example", "VP of Recruiting Operations", "Slow resume review handoffs across client roles"),
                ("Mateo", "Cruz", "mateo.cruz@talentcraft.example", "Senior Talent Partner", "Lack of a centralized recruitment workflow interface"),
            ]),
            ("Gridline Commerce", "gridline.example", "Technology", 275, "Denver, CO", "Opening second regional office", 16, [
                ("Grace", "Lin", "grace.lin@gridline.example", "HR Director", "Disorganized candidate screening workflows"),
                ("Noah", "Reed", "noah.reed@gridline.example", "Recruiting Lead", "Slow resume review handoffs"),
            ]),
            ("LedgerFlow", "ledgerflow.example", "FinTech", 110, "Atlanta, GA", "Active engineering hiring sprint", 17, [
                ("Aisha", "Rahman", "aisha.rahman@ledgerflow.example", "People Operations Director", "Lack of a centralized recruitment workflow interface"),
                ("Lucas", "Grant", "lucas.grant@ledgerflow.example", "Technical Recruiter", "Disorganized candidate screening workflows"),
            ]),
            ("Acme Talent Group", "acmecustomer.example", "Staffing & Recruiting", 200, "Dallas, TX", "Existing customer account", 10, [
                ("Victor", "Hale", "victor.hale@acmecustomer.example", "VP of Talent", "Existing customer — do not contact"),
                ("Claire", "Ross", "claire.ross@acmecustomer.example", "Recruiting Manager", "Existing customer — do not contact"),
            ]),
            ("RivalHire Software", "rivalhire.example", "SaaS", 300, "San Jose, CA", "Direct competitor account", 5, [
                ("Derek", "Shaw", "derek.shaw@rivalhire.example", "Product Marketing Director", "Competitor — do not contact"),
                ("Tessa", "Ward", "tessa.ward@rivalhire.example", "Sales Operations Lead", "Competitor — do not contact"),
            ]),
        ]

        created_leads = []
        for cname, domain, ind, emp, loc, sig, strength, contacts in companies_contacts:
            for fn, ln, email, title, pain in contacts:
                lead, _, _ = ingest_lead(
                    ws,
                    company_name=cname,
                    domain=domain,
                    industry=ind,
                    employee_count=emp,
                    location=loc,
                    first_name=fn,
                    last_name=ln,
                    email=email,
                    job_title=title,
                    linkedin_url=f"https://linkedin.example/in/{fn.lower()}-{ln.lower()}",
                    phone="+1-555-0142",
                    source=Lead.Source.DISCOVERY,
                    pain_point=pain,
                    buying_signal_summary=sig,
                    buying_signal_strength=strength,
                    actor=owner,
                )
                created_leads.append(lead)

        # Two Campaigns
        camp1, _ = Campaign.objects.get_or_create(
            workspace=ws,
            name="Q1 Mid-Market Screening Workflow Outreach",
            defaults={
                "description": "Approval-first multi-channel sequence targeting scaling SaaS & FinTech hiring teams.",
                "icp": icp,
                "mode": Campaign.Mode.APPROVAL_FIRST,
                "status": Campaign.Status.ACTIVE,
                "daily_limit": 6,
                "total_limit": 40,
                "created_by": owner,
            },
        )
        seq, _ = OutreachSequence.objects.get_or_create(campaign=camp1, defaults={"name": "Standard 4-Touch Sequence"})
        for order, ch, delay, purpose in [
            (1, SequenceStep.Channel.EMAIL, 0, "Initial value-based email"),
            (2, SequenceStep.Channel.LINKEDIN_CONNECT, 2, "Manual LinkedIn connection request"),
            (3, SequenceStep.Channel.EMAIL, 4, "Follow-up on structured resume reviews"),
            (4, SequenceStep.Channel.PHONE, 6, "Simulated intro call script"),
        ]:
            SequenceStep.objects.get_or_create(sequence=seq, step_order=order, defaults={"channel": ch, "delay_days": delay, "purpose": purpose})

        camp2, _ = Campaign.objects.get_or_create(
            workspace=ws,
            name="Healthcare & Staffing Expansion Sequence",
            defaults={
                "description": "Focused sequence for expanding healthcare tech and staffing teams.",
                "icp": icp,
                "mode": Campaign.Mode.APPROVAL_FIRST,
                "status": Campaign.Status.DRAFT,
                "daily_limit": 5,
                "total_limit": 30,
                "created_by": owner,
            },
        )

        # Seed realistic outreach messages (sent, pending approval, manual LinkedIn task, blocked)
        def make_msg(camp, lead, ch, status, subject, body, idea, blocked_reason="", sim_date=None):
            m = Message.objects.create(
                workspace=ws, campaign=camp, company=lead.company, contact=lead.contact,
                channel=ch, status=status, current_version=1, subject=subject, body=body,
                message_idea=idea, pain_point=lead.pain_point, cited_fact_codes=["HF-001", "HF-002", "HF-003"],
                blocked_reason=blocked_reason, sent_simulated_date=sim_date,
                sent_at=dj_tz.now() if sim_date else None,
            )
            MessageVersion.objects.create(message=m, version_number=1, subject=subject, body=body, edit_note="Initial draft")
            CampaignLead.objects.get_or_create(campaign=camp, lead=lead)
            return m

        priya = Lead.objects.get(workspace=ws, contact__email="priya.nair@cloudpeak.example")
        jordan = Lead.objects.get(workspace=ws, contact__email="jordan.blake@vergeops.example")
        rachel = Lead.objects.get(workspace=ws, contact__email="rachel.gomez@finbridge.example")
        sofia = Lead.objects.get(workspace=ws, contact__email="sofia.alvarez@medgrid.example")
        nadia = Lead.objects.get(workspace=ws, contact__email="nadia.kowalski@pulsestack.example")
        sam_optout = Lead.objects.get(workspace=ws, contact__email="sam.optout@cloudpeak.example")

        # 1. Sent email + opened + positive reply + human handoff + booked meeting (Priya)
        m1 = make_msg(
            camp1, priya, Message.Channel.EMAIL, Message.Status.SENT,
            "Organizing candidate screening at CloudPeak Labs",
            "Hi Priya,\n\nI noticed CloudPeak Labs is hiring 8 software engineers in Q1. HireFlow AI helps recruitment teams organize candidate screening workflows and supports structured resume review workflows in a centralized interface.\n\nWould you be open to a short chat next week?\n\nBest,\nAlex Rivera — HireFlow AI",
            "Structured screening workflow", sim_date=clock.current_date - timedelta(days=1),
        )
        Approval.objects.create(workspace=ws, message=m1, message_version=1, decision=Approval.Decision.APPROVED, reviewer=owner, note="Looks accurate and grounded.")
        CommunicationEvent.objects.create(workspace=ws, campaign=camp1, message=m1, company=priya.company, contact=priya.contact, channel="email", event_type="sent", counts_as_touch=True, simulated_date=clock.current_date - timedelta(days=1), message_idea=m1.message_idea, pain_point=m1.pain_point, detail="Simulated email delivered.")
        CommunicationEvent.objects.create(workspace=ws, campaign=camp1, message=m1, company=priya.company, contact=priya.contact, channel="email", event_type="opened", counts_as_touch=False, simulated_date=clock.current_date - timedelta(days=1), message_idea=m1.message_idea, pain_point=m1.pain_point, detail="Simulated email opened.")

        priya.contact.sequence_paused = True
        priya.contact.pause_reason = "Positive reply received"
        priya.contact.save()
        priya.company.is_paused_for_human = True
        priya.company.paused_reason = "Positive reply from Priya Nair — human handoff active"
        priya.company.save()
        priya.status = Lead.Status.HANDOFF
        priya.save()

        conv1 = Conversation.objects.create(workspace=ws, company=priya.company, contact=priya.contact, channel="email", status=Conversation.Status.NEEDS_HUMAN, assigned_to=owner)
        Reply.objects.create(
            workspace=ws, conversation=conv1, contact=priya.contact, channel="email",
            direction=Reply.Direction.INBOUND,
            body="Hi Alex, this is very timely! We'd be interested in seeing how HireFlow AI organizes screening workflows. Can we book a quick call?",
            classification=Reply.Classification.MEETING_REQUEST, confidence=0.95,
            recommended_action="Pause account outreach, hand off to Alex Rivera, and book meeting.",
            drafted_response="Great to hear from you, Priya! Booking a 30-minute walkthrough for Thursday.",
            simulated_date=clock.current_date,
        )
        Meeting.objects.create(
            workspace=ws, company=priya.company, contact=priya.contact, owner=owner,
            title="HireFlow AI Intro Walkthrough — CloudPeak Labs",
            scheduled_at=clock.current_time + timedelta(days=2), duration_minutes=30,
            status=Meeting.Status.BOOKED, notes="Booked after positive reply (simulated).",
        )
        PipelineAccount.objects.filter(workspace=ws, company=priya.company).update(
            stage=PipelineAccount.Stage.MEETING_BOOKED, owner=owner,
            next_action="Run intro walkthrough on simulated Day 3",
        )

        # 2. Sent email + negative reply (Jordan)
        m2 = make_msg(
            camp1, jordan, Message.Channel.EMAIL, Message.Status.SENT,
            "Centralized recruitment workflow for VergeOps Tech",
            "Hi Jordan,\n\nSaw VergeOps Tech opened a new platform engineering team. HireFlow AI provides a centralized recruitment workflow interface for structured resume review workflows.\n\nWorth a brief intro?\n\nBest,\nAlex Rivera",
            "Centralized resume review", sim_date=clock.current_date - timedelta(days=1),
        )
        Approval.objects.create(workspace=ws, message=m2, message_version=1, decision=Approval.Decision.APPROVED, reviewer=owner)
        CommunicationEvent.objects.create(workspace=ws, campaign=camp1, message=m2, company=jordan.company, contact=jordan.contact, channel="email", event_type="sent", counts_as_touch=True, simulated_date=clock.current_date - timedelta(days=1), message_idea=m2.message_idea, pain_point=m2.pain_point, detail="Simulated email delivered.")
        conv2 = Conversation.objects.create(workspace=ws, company=jordan.company, contact=jordan.contact, channel="email", status=Conversation.Status.CLOSED)
        Reply.objects.create(
            workspace=ws, conversation=conv2, contact=jordan.contact, channel="email",
            direction=Reply.Direction.INBOUND,
            body="Thanks for the note, Alex — not interested right now as we just finalized our process for Q1.",
            classification=Reply.Classification.NEGATIVE, confidence=0.92,
            recommended_action="Sequence stopped. Keep account marked Not Interested.",
            simulated_date=clock.current_date,
        )
        jordan.contact.sequence_paused = True
        jordan.contact.pause_reason = "Negative reply received"
        jordan.contact.save()
        PipelineAccount.objects.filter(workspace=ws, company=jordan.company).update(stage=PipelineAccount.Stage.NOT_INTERESTED, next_action="None — declined")

        # 3. Pending Approvals (Rachel, Sofia, Nadia)
        make_msg(
            camp1, rachel, Message.Channel.EMAIL, Message.Status.PENDING_APPROVAL,
            "Structured resume reviews at FinBridge Systems",
            "Hi Rachel,\n\nI noticed FinBridge Systems posted for a Recruiting Operations Manager. HireFlow AI supports structured resume review workflows and helps recruitment teams organize candidate screening workflows.\n\nOpen to a brief chat next week?\n\nBest,\nAlex Rivera",
            "Structured screening workflow",
        )
        make_msg(
            camp2, sofia, Message.Channel.EMAIL, Message.Status.PENDING_APPROVAL,
            "Organizing clinical hiring workflows at MedGrid Health",
            "Hi Sofia,\n\nSaw MedGrid Health is expanding clinical support hiring. HireFlow AI provides a centralized recruitment workflow interface for hiring teams.\n\nWould a quick overview be useful?\n\nBest,\nAlex Rivera",
            "Centralized resume review",
        )
        # 4. Manual LinkedIn Task (Nadia)
        make_msg(
            camp1, nadia, Message.Channel.LINKEDIN_CONNECT, Message.Status.MANUAL_TASK,
            "LinkedIn Connection Request",
            "Hi Nadia — saw PulseStack AI is scaling GTM and product teams. Would love to connect and share how HireFlow AI organizes candidate screening workflows.",
            "Structured screening workflow",
        )
        # 5. Simulated Phone Script (Sofia)
        make_msg(
            camp2, sofia, Message.Channel.PHONE, Message.Status.PENDING_APPROVAL,
            "Call Script — Sofia Alvarez",
            "Hi Sofia, this is Alex from HireFlow AI. I noticed MedGrid Health is expanding clinical support hiring. We provide a centralized recruitment workflow interface to structure resume reviews. Is this a good moment for a quick intro?",
            "Centralized resume review",
        )
        # 6. Blocked message example (unsubscribed contact)
        make_msg(
            camp1, sam_optout, Message.Channel.EMAIL, Message.Status.BLOCKED,
            "Quick follow-up for CloudPeak Labs",
            "Hi Sam, checking in about structured resume review workflows.",
            "Structured screening workflow",
            blocked_reason="[DO_NOT_CONTACT] Blocked: sam.optout@cloudpeak.example is on the Do Not Contact list (Unsubscribed).",
        )
        CommunicationEvent.objects.create(
            workspace=ws, campaign=camp1, company=sam_optout.company, contact=sam_optout.contact,
            channel="email", event_type="blocked", counts_as_touch=False,
            simulated_date=clock.current_date, detail="[DO_NOT_CONTACT] Blocked unsubscribed contact sam.optout@cloudpeak.example.",
        )

        # Sample Learning Recommendations
        LearningRecommendation.objects.get_or_create(
            workspace=ws,
            title="Prioritize 'Structured screening workflow' angle in SaaS & FinTech",
            defaults={
                "category": LearningRecommendation.Category.MESSAGING,
                "rationale": "The CloudPeak Labs positive reply and meeting request came directly from the structured screening workflow message idea.",
                "suggested_change": {"preferred_idea": "Structured screening workflow"},
                "evidence_metrics": {"sent": 2, "opened": 1, "positive_replies": 1, "meetings_booked": 1},
                "status": LearningRecommendation.Status.PENDING,
            },
        )
        LearningRecommendation.objects.get_or_create(
            workspace=ws,
            title="Weight hiring-surge buying signals higher in ICP v2",
            defaults={
                "category": LearningRecommendation.Category.ICP,
                "rationale": "Companies with active engineering or ops hiring surges produced the highest reply engagement.",
                "suggested_change": {"icp_focus": "hiring_surge"},
                "evidence_metrics": {"qualified_leads": 14},
                "status": LearningRecommendation.Status.PENDING,
            },
        )

        # Sample Agent Execution record
        AgentExecution.objects.get_or_create(
            workspace=ws,
            agent_name="MarketResearchAgent",
            task="Analyze HireFlow AI & propose ICP",
            defaults={
                "status": AgentExecution.Status.COMPLETED,
                "model_used": "deterministic-fallback",
                "input_reference": {"business": "HireFlow AI", "approved_facts": 4},
                "output_reference": {"icp_name": icp.name, "status": "approved"},
                "tokens_estimated": 0,
                "duration_ms": 18,
            },
        )

        log_audit(
            ws, "WORKSPACE_SEEDED", "Workspace",
            "Seeded fictional HireFlow AI workspace with 10 companies, 20 contacts, 1 approved ICP, 2 campaigns, and DNC exclusions.",
            severity=AuditLog.Severity.SUCCESS, actor=owner,
        )
        SimulationEvent.objects.create(
            workspace=ws,
            event_type=SimulationEvent.EventType.SCHEDULER_RUN,
            description="Initial HireFlow AI simulation clock initialized at Day 1 (2026-12-22).",
            simulated_time=clock.current_time,
        )

        self.stdout.write(self.style.SUCCESS("Successfully seeded HireFlow AI demo workspace!"))
        self.stdout.write("Demo Login: owner@hireflow.example / SalesPilot123!")
        self.stdout.write("Rep Login:  rep@hireflow.example / SalesPilot123!")
