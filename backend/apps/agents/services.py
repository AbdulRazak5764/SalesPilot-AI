"""
Six Specialized AI Agents + Central SalesOrchestrator.

Every execution is recorded in MySQL `AgentExecution` with agent name,
task, status, input/output references, model used, duration, and errors.
"""

import time

from django.db.models import Count, Q

from apps.agents.llm_client import call_llm_json
from apps.agents.models import AgentExecution
from apps.analytics.models import LearningRecommendation
from apps.business.models import BusinessProfile, KnowledgeFact
from apps.campaigns.models import Campaign, CampaignLead, Message, MessageVersion
from apps.communications.guard import CommunicationGuard
from apps.communications.models import CommunicationEvent
from apps.conversations.models import Reply
from apps.icp.models import ICP, ICPVersion
from apps.leads.models import Lead
from apps.leads.services import ingest_lead, score_lead
from apps.pipeline.models import Meeting, PipelineAccount


def _record_execution(workspace, agent_name, task, fn):
    start = time.monotonic()
    try:
        output, model_used, tokens, input_ref = fn()
        duration = int((time.monotonic() - start) * 1000)
        AgentExecution.objects.create(
            workspace=workspace,
            agent_name=agent_name,
            task=task,
            status=AgentExecution.Status.COMPLETED,
            model_used=model_used,
            input_reference=input_ref,
            output_reference=output if isinstance(output, dict) else {"result": str(output)[:500]},
            tokens_estimated=tokens,
            duration_ms=duration,
        )
        return output
    except Exception as exc:
        duration = int((time.monotonic() - start) * 1000)
        AgentExecution.objects.create(
            workspace=workspace,
            agent_name=agent_name,
            task=task,
            status=AgentExecution.Status.FAILED,
            model_used="error",
            error_message=str(exc),
            duration_ms=duration,
        )
        raise


class MarketResearchAgent:
    NAME = "MarketResearchAgent"

    def __init__(self, workspace):
        self.workspace = workspace

    def run(self):
        def _exec():
            biz = BusinessProfile.objects.filter(workspace=self.workspace).first()
            facts = list(
                KnowledgeFact.objects.filter(workspace=self.workspace, is_approved=True)
                .values("fact_code", "statement")
            )
            input_ref = {"business": biz.name if biz else "Unknown", "facts_count": len(facts)}

            prompt = (
                f"Analyze this B2B software business and propose an Ideal Customer Profile (ICP).\n"
                f"Business: {biz.name if biz else 'HireFlow AI'} — {biz.description if biz else ''}\n"
                f"Approved facts only (do NOT invent stats/pricing/customers): {facts}\n"
                f"Return JSON with keys: icp_name, target_industries (list), company_size_min (int), "
                f"company_size_max (int), buyer_personas (list), pain_points (list), buying_signals (list), "
                f"exclusions (list), rationale (string)."
            )
            llm_data, model_used, tokens = call_llm_json(
                prompt,
                system_prompt="You are a B2B market research analyst. Never invent product facts, prices, or customer names.",
            )
            default_icp = {
                "icp_name": f"{biz.name if biz else 'HireFlow AI'} Core Mid-Market ICP",
                "target_industries": ["SaaS", "Technology", "Staffing & Recruiting", "FinTech", "Healthcare Tech"],
                "company_size_min": 40,
                "company_size_max": 450,
                "buyer_personas": ["Head of Talent Acquisition", "VP of People", "Recruiting Operations Manager", "HR Director"],
                "pain_points": [
                    "Disorganized candidate screening workflows across spreadsheets and email threads",
                    "Slow, inconsistent resume review handoffs between recruiters and hiring managers",
                    "Lack of a single centralized recruitment workflow interface",
                ],
                "buying_signals": [
                    "Active hiring surge (5+ open roles)",
                    "Hiring a Recruiting Operations or Talent lead",
                    "Expanding engineering or sales teams rapidly",
                ],
                "exclusions": ["Existing customers", "Direct recruiting software competitors", "Solo companies (<15 employees)"],
                "rationale": (
                    f"Grounded strictly in {len(facts)} approved knowledge facts for "
                    f"{biz.name if biz else 'HireFlow AI'}."
                ),
            }
            if not isinstance(llm_data, dict):
                llm_data = default_icp
            # FIX #9: Guard against missing keys in malformed LLM JSON (no KeyError crash!)
            icp_name = str(llm_data.get("icp_name") or default_icp["icp_name"])[:160]
            target_industries = llm_data.get("target_industries") if isinstance(llm_data.get("target_industries"), list) else default_icp["target_industries"]
            buyer_personas = llm_data.get("buyer_personas") if isinstance(llm_data.get("buyer_personas"), list) else default_icp["buyer_personas"]
            pain_points = llm_data.get("pain_points") if isinstance(llm_data.get("pain_points"), list) else default_icp["pain_points"]
            buying_signals = llm_data.get("buying_signals") if isinstance(llm_data.get("buying_signals"), list) else default_icp["buying_signals"]
            try:
                size_min = max(1, int(llm_data.get("company_size_min", 40)))
            except (TypeError, ValueError):
                size_min = 40
            try:
                size_max = max(size_min, int(llm_data.get("company_size_max", 450)))
            except (TypeError, ValueError):
                size_max = 450

            icp, created = ICP.objects.get_or_create(
                workspace=self.workspace,
                name=icp_name,
                defaults={
                    "status": ICP.Status.PENDING,
                    "target_industries": target_industries,
                    "company_size_min": size_min,
                    "company_size_max": size_max,
                    "buyer_personas": buyer_personas,
                    "pain_points": pain_points,
                    "buying_signals": buying_signals,
                    "exclusions": llm_data.get("exclusions", []) if isinstance(llm_data.get("exclusions"), list) else [],
                    "rationale": str(llm_data.get("rationale") or default_icp["rationale"]),
                },
            )
            if created:
                ICPVersion.objects.create(
                    icp=icp,
                    version_number=1,
                    snapshot=llm_data,
                    change_note="Generated by MarketResearchAgent",
                )
            return {"icp_id": str(icp.id), "icp_name": icp.name, "status": icp.status, "created": created, "model_used": model_used}, model_used, tokens, input_ref

        return _record_execution(self.workspace, self.NAME, "Analyze market & propose ICP", _exec)


class LeadDiscoveryAgent:
    NAME = "LeadDiscoveryAgent"

    # Curated fictional candidate pool for repeatable demo discovery
    FICTIONAL_POOL = [
        ("Northstar Cloud Systems", "northstarcloud.example", "SaaS", 180, "Austin, TX", "Elena", "Vargas", "elena.vargas@northstarcloud.example", "Head of Talent Acquisition", "Posting 9 open engineering roles this quarter", 19, "Disorganized candidate screening workflows across spreadsheets"),
        ("Brightline Health Tech", "brightlinehealth.example", "Healthcare Tech", 260, "Boston, MA", "Marcus", "Patel", "marcus.patel@brightlinehealth.example", "VP of People", "Opening a second clinical operations hub", 18, "Slow resume review handoffs between recruiters and hiring managers"),
        ("Kestrel FinOps", "kestrelfinops.example", "FinTech", 120, "Chicago, IL", "Hannah", "Okafor", "hannah.okafor@kestrelfinops.example", "Director of Recruiting", "Recently posted for a Recruiting Operations Manager", 19, "Lack of a centralized recruitment workflow interface"),
        ("Harborview Logistics Tech", "harborviewtech.example", "Technology", 340, "Seattle, WA", "David", "Kim", "david.kim@harborviewtech.example", "Head of People Operations", "Expanding product & analytics teams by 30%", 17, "Inconsistent candidate screening criteria across teams"),
    ]

    def __init__(self, workspace):
        self.workspace = workspace

    def run(self, actor=None):
        def _exec():
            icp = ICP.objects.filter(workspace=self.workspace, status=ICP.Status.APPROVED).first()
            if not icp:
                raise ValueError("An approved ICP is required before running Lead Discovery.")
            created_count = 0
            duplicate_count = 0
            discovered_ids = []
            for row in self.FICTIONAL_POOL:
                (cname, domain, ind, emp, loc, fn, ln, email, title, sig, strength, pain) = row
                lead, created, _ = ingest_lead(
                    self.workspace,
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
                    phone="+1-555-0199",
                    source=Lead.Source.DISCOVERY,
                    pain_point=pain,
                    buying_signal_summary=sig,
                    buying_signal_strength=strength,
                    actor=actor,
                )
                discovered_ids.append(str(lead.id))
                if created:
                    created_count += 1
                else:
                    duplicate_count += 1
            return {
                "icp_id": str(icp.id),
                "created_leads": created_count,
                "duplicates_skipped": duplicate_count,
                "lead_ids": discovered_ids,
            }, "deterministic-fictional-provider", 0, {"icp": icp.name}

        return _record_execution(self.workspace, self.NAME, "Discover fictional ICP-matched leads", _exec)


class LeadScoringAgent:
    NAME = "LeadScoringAgent"

    def __init__(self, workspace):
        self.workspace = workspace

    def run(self):
        def _exec():
            icp = ICP.objects.filter(workspace=self.workspace, status=ICP.Status.APPROVED).first()
            leads = list(Lead.objects.filter(workspace=self.workspace))
            scored = 0
            for lead in leads:
                score_lead(lead, icp)
                scored += 1
            return {"leads_scored": scored, "icp": icp.name if icp else None}, "deterministic-rubric-v1", 0, {"lead_count": len(leads)}

        return _record_execution(self.workspace, self.NAME, "Deterministically score & explain leads", _exec)


class OutreachPersonalizationAgent:
    NAME = "OutreachPersonalizationAgent"

    def __init__(self, workspace):
        self.workspace = workspace

    def draft_for_lead(self, campaign: Campaign, lead: Lead, channel: str = Message.Channel.EMAIL, scheduled_day: int = 1) -> Message:
        def _exec():
            biz = BusinessProfile.objects.filter(workspace=self.workspace).first()
            facts = list(KnowledgeFact.objects.filter(workspace=self.workspace, is_approved=True))
            fact_codes = [f.fact_code for f in facts[:3]]
            facts_text = " ".join(f.statement for f in facts[:3])
            biz_name = biz.name if biz else "HireFlow AI"
            contact = lead.contact
            company = lead.company
            research = company.research_records.first()
            research_context = (
                f"Verified web research ({research.provider}): {research.summary[:300]}"
                if research and research.summary and not research.summary.startswith("unknown")
                else ""
            )
            signal = company.buying_signals.first()
            signal_line = signal.summary if signal else (research_context or f"your work at {company.name}")
            pain_point = lead.pain_point or "streamlining core workflows"
            idea = (
                "Grounded research outreach"
                if research_context
                else ("Structured workflow" if "screen" in pain_point.lower() else "Operational efficiency")
            )

            prompt = (
                f"Write a short, polite, plain-text B2B {channel} outreach draft from {biz_name}.\n"
                f"Recipient: {contact.first_name}, {contact.job_title} at {company.name}.\n"
                f"Context/Research: {signal_line}\n"
                f"Pain point: {pain_point}\n"
                f"STRICT RULE: Only use these approved product facts (NO invented pricing, NO stats, NO percentages, NO customer names, NO integrations):\n"
                f"{facts_text}\n"
                f"Return JSON: {{'subject': str, 'body': str, 'message_idea': str}}"
            )
            llm_data, model_used, tokens = call_llm_json(
                prompt,
                system_prompt="You are a concise B2B SDR writer. Never invent facts, prices, percentages, or customer names.",
            )

            if llm_data and llm_data.get("body"):
                subject = llm_data.get("subject", f"Idea for {company.name}'s recruiting workflow")
                body = llm_data["body"]
                idea = llm_data.get("message_idea", idea)
            else:
                if channel == Message.Channel.LINKEDIN_CONNECT:
                    subject = "LinkedIn Connection Request"
                    body = (
                        f"Hi {contact.first_name}, noticed {signal_line} at {company.name}. "
                        f"Would love to connect and share how {biz_name} supports structured candidate screening workflows."
                    )
                elif channel == Message.Channel.LINKEDIN_DM:
                    subject = "LinkedIn Direct Message"
                    body = (
                        f"Thanks for connecting, {contact.first_name}. At {biz_name}, we help recruitment teams "
                        f"organize candidate screening and structured resume reviews in one centralized interface. "
                        f"Open to a quick note exchange?"
                    )
                elif channel == Message.Channel.PHONE:
                    subject = f"Call Script — {contact.full_name}"
                    body = (
                        f"Hi {contact.first_name}, this is Alex from {biz_name}. I saw {signal_line} at {company.name}. "
                        f"We provide a centralized recruitment workflow interface that helps teams structure resume reviews. "
                        f"Would it make sense to schedule a brief intro call?"
                    )
                else:
                    subject = f"Streamlining candidate screening at {company.name}"
                    body = (
                        f"Hi {contact.first_name},\n\n"
                        f"I noticed {signal_line} at {company.name}. When hiring ramps up, {pain_point.lower()} can slow the team down.\n\n"
                        f"{biz_name} helps recruitment teams organize candidate screening workflows, supports structured resume review workflows, "
                        f"and provides a centralized recruitment workflow interface.\n\n"
                        f"Would you be open to a short conversation next week to see if it fits how your team works?\n\n"
                        f"Best regards,\nAlex Rivera — {biz_name}\n"
                        f"(Reply 'unsubscribe' to opt out.)"
                    )

            # Determine initial status: manual LinkedIn tasks always stay manual_task;
            # all others start in pending_approval.
            status = (
                Message.Status.MANUAL_TASK
                if channel in (Message.Channel.LINKEDIN_CONNECT, Message.Channel.LINKEDIN_DM)
                else Message.Status.PENDING_APPROVAL
            )

            # Pre-check suppression
            supp = CommunicationGuard.is_suppressed(self.workspace, email=contact.email, domain=company.domain)
            blocked_reason = ""
            if supp:
                status = Message.Status.BLOCKED
                blocked_reason = f"[DO_NOT_CONTACT] Suppressed ({supp.get_reason_display()})"

            msg = Message.objects.create(
                workspace=self.workspace,
                campaign=campaign,
                company=company,
                contact=contact,
                channel=channel,
                status=status,
                current_version=1,
                subject=str(subject or "")[:250],
                body=body,
                message_idea=str(idea or "")[:155],
                pain_point=str(pain_point or "")[:195],
                cited_fact_codes=fact_codes,
                scheduled_day=scheduled_day,
                blocked_reason=blocked_reason,
            )
            MessageVersion.objects.create(
                message=msg,
                version_number=1,
                subject=subject,
                body=body,
                edit_note="Drafted by OutreachPersonalizationAgent",
            )
            CampaignLead.objects.get_or_create(campaign=campaign, lead=lead)

            return {
                "message_id": str(msg.id),
                "channel": channel,
                "status": msg.status,
                "contact": contact.email,
                "model_used": model_used,
            }, model_used, tokens, {"lead_id": str(lead.id), "campaign_id": str(campaign.id)}

        res = _record_execution(self.workspace, self.NAME, f"Draft {channel} outreach for {lead.contact.full_name}", _exec)
        return Message.objects.get(pk=res["message_id"])


class ReplyIntelligenceAgent:
    NAME = "ReplyIntelligenceAgent"

    def __init__(self, workspace):
        self.workspace = workspace

    def run(self, body: str, contact_name: str = "", company_name: str = "") -> dict:
        def _exec():
            prompt = (
                f"Classify this B2B sales reply from {contact_name} ({company_name}).\n"
                f"Reply: \"{body}\"\n"
                f"Allowed classifications: positive, negative, objection, info_request, meeting_request, out_of_office, unsubscribe, unclear.\n"
                f"Return JSON: {{'classification': str, 'confidence': float, 'recommended_action': str, 'drafted_response': str}}"
            )
            llm_data, model_used, tokens = call_llm_json(
                prompt,
                system_prompt="You are a sales reply classifier. Do not invent product facts, pricing, or customer names.",
            )
            lower = (body or "").lower()
            opt_out = any(w in lower for w in (
                "unsubscribe", "remove me", "stop emailing", "opt out",
                "do not contact", "never message me",
            ))
            label = str((llm_data or {}).get("classification") or "").strip().lower()

            if not opt_out and label in Reply.Classification.values:
                conf = llm_data.get("confidence")
                return {
                    "classification": label,
                    "confidence": conf if isinstance(conf, (int, float)) else 0.5,
                    "recommended_action": str(llm_data.get("recommended_action") or "Human review."),
                    "drafted_response": str(llm_data.get("drafted_response") or ""),
                }, model_used, tokens, {"contact": contact_name, "preview": body[:80]}

            # Deterministic safety fallback (always catches explicit opt-out phrases)
            import re as _re
            if opt_out:
                res = {
                    "classification": Reply.Classification.UNSUBSCRIBE,
                    "confidence": 0.98,
                    "recommended_action": "Immediately add to Do Not Contact list and stop all sequences.",
                    "drafted_response": "Understood — you have been removed from our outreach list.",
                }
            elif _re.search(r"\bnot\s+(\w+\s+){0,2}interested\b|\bno\s+thanks?\b|\bnot\s+a\s+fit\b|\bnever\s+interested\b|\bplease\s+pass\b|\bstop\s+contacting\b|\bdon't\s+contact\b|\bdo\s+not\s+email\b", lower):
                res = {
                    "classification": Reply.Classification.NEGATIVE,
                    "confidence": 0.94,
                    "recommended_action": "Keep sequence paused and mark account as Not Interested.",
                    "drafted_response": "Thanks for letting me know — appreciate your time!",
                }
            elif any(w in lower for w in ("out of office", "ooo", "vacation", "back on")):
                res = {
                    "classification": Reply.Classification.OUT_OF_OFFICE,
                    "confidence": 0.94,
                    "recommended_action": "Pause sequence until return date.",
                    "drafted_response": "",
                }
            elif any(w in lower for w in ("already use", "no budget", "too busy", "next quarter", "maybe later")):
                res = {
                    "classification": Reply.Classification.OBJECTION,
                    "confidence": 0.86,
                    "recommended_action": "Human review: acknowledge objection without pushy follow-up.",
                    "drafted_response": "Totally understand timing matters. Thanks for the transparency!",
                }
            elif any(w in lower for w in ("schedule", "book a call", "tuesday", "thursday", "calendar", "slot", "meet")):
                res = {
                    "classification": Reply.Classification.MEETING_REQUEST,
                    "confidence": 0.93,
                    "recommended_action": "Pause account automation, hand off to human, and book simulated meeting.",
                    "drafted_response": f"Great to hear from you, {contact_name}! I'll share a couple of open slots for a brief intro call.",
                }
            elif any(w in lower for w in ("interested", "sounds good", "let's talk", "love to see", "demo", "happy to chat")):
                res = {
                    "classification": Reply.Classification.POSITIVE,
                    "confidence": 0.92,
                    "recommended_action": "Stop all outreach for this account and assign to human owner.",
                    "drafted_response": f"Thanks for getting back to me, {contact_name}! Happy to walk through how we can help.",
                }
            elif any(w in lower for w in ("price", "pricing", "cost", "how does", "more info", "details", "send info")):
                res = {
                    "classification": Reply.Classification.INFO_REQUEST,
                    "confidence": 0.88,
                    "recommended_action": "Human review: answer strictly using approved product knowledge.",
                    "drafted_response": "Happy to share details from our approved product overview.",
                }
            else:
                res = {
                    "classification": Reply.Classification.UNCLEAR,
                    "confidence": 0.60,
                    "recommended_action": "Pause sequence and route to human for review.",
                    "drafted_response": "",
                }
            return res, "deterministic-classifier-v1", 0, {"contact": contact_name, "preview": body[:80]}

        return _record_execution(self.workspace, self.NAME, f"Classify reply from {contact_name}", _exec)


class AnalyticsLearningAgent:
    NAME = "AnalyticsLearningAgent"

    def __init__(self, workspace):
        self.workspace = workspace

    def run(self):
        def _exec():
            sent = CommunicationEvent.objects.filter(workspace=self.workspace, counts_as_touch=True).count()
            opened = CommunicationEvent.objects.filter(workspace=self.workspace, event_type=CommunicationEvent.EventType.OPENED).count()
            replied = Reply.objects.filter(workspace=self.workspace, direction=Reply.Direction.INBOUND).count()
            positive = Reply.objects.filter(
                workspace=self.workspace,
                direction=Reply.Direction.INBOUND,
                classification__in=[Reply.Classification.POSITIVE, Reply.Classification.MEETING_REQUEST],
            ).count()
            meetings = Meeting.objects.filter(workspace=self.workspace).count()

            top_pain = (
                Message.objects.filter(workspace=self.workspace, status__in=[Message.Status.SENT, Message.Status.MANUAL_COMPLETED])
                .exclude(pain_point="")
                .values("pain_point")
                .annotate(total=Count("id"))
                .order_by("-total")
                .first()
            )
            top_pain_name = top_pain["pain_point"] if top_pain else "Structured candidate screening workflows"

            rec1, _ = LearningRecommendation.objects.get_or_create(
                workspace=self.workspace,
                title=f"Double down on '{top_pain_name[:60]}' messaging angle",
                defaults={
                    "category": LearningRecommendation.Category.PAIN_POINT,
                    "rationale": (
                        f"Based on {sent} simulated touches, {opened} opens, {replied} replies, "
                        f"{positive} positive replies, and {meetings} meetings booked, this pain point "
                        "shows the strongest engagement signal."
                    ),
                    "suggested_change": {"prioritize_pain_point": top_pain_name},
                    "evidence_metrics": {"sent": sent, "opened": opened, "replied": replied, "positive": positive, "meetings": meetings},
                    "status": LearningRecommendation.Status.PENDING,
                },
            )
            rec2, _ = LearningRecommendation.objects.get_or_create(
                workspace=self.workspace,
                title="Prioritize SaaS & FinTech companies with active hiring surges",
                defaults={
                    "category": LearningRecommendation.Category.ICP,
                    "rationale": "Companies with 5+ open roles and HR/Talent leadership buyers consistently achieve scores above 80/100.",
                    "suggested_change": {"boost_signal_weight": "hiring_surge"},
                    "evidence_metrics": {"qualified_leads": Lead.objects.filter(workspace=self.workspace, status=Lead.Status.QUALIFIED).count()},
                    "status": LearningRecommendation.Status.PENDING,
                },
            )
            return {
                "recommendations_created": 2,
                "recommendation_ids": [str(rec1.id), str(rec2.id)],
                "summary": {"sent": sent, "opened": opened, "replied": replied, "positive": positive, "meetings": meetings},
            }, "deterministic-analytics-v1", 0, {"sent": sent, "replied": replied}

        return _record_execution(self.workspace, self.NAME, "Generate campaign learning recommendations", _exec)


class SalesOrchestrator:
    """Central coordinator tying all 6 agents together under human control."""

    def __init__(self, workspace):
        self.workspace = workspace

    def run_market_research(self):
        return MarketResearchAgent(self.workspace).run()

    def run_discovery_and_scoring(self, actor=None):
        disc = LeadDiscoveryAgent(self.workspace).run(actor=actor)
        scored = LeadScoringAgent(self.workspace).run()
        return {"discovery": disc, "scoring": scored}

    def run_outreach_drafting(self, campaign: Campaign, leads: list[Lead], channel: str = Message.Channel.EMAIL):
        agent = OutreachPersonalizationAgent(self.workspace)
        created = []
        for idx, lead in enumerate(leads):
            msg = agent.draft_for_lead(campaign, lead, channel=channel, scheduled_day=1 + idx)
            created.append(str(msg.id))
        return {"drafted_count": len(created), "message_ids": created}

    def run_learning_cycle(self):
        return AnalyticsLearningAgent(self.workspace).run()
