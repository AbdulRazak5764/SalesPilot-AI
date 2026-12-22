"""
Deterministic, explainable lead scoring & unified lead intake service.

Scoring Rubric (100 points total):
  - Industry fit:           25 pts
  - Company size fit:       20 pts
  - Job title relevance:    15 pts
  - Pain point relevance:   20 pts
  - Buying signal strength: 20 pts
"""

from django.db import transaction

from apps.audit.models import AuditLog
from apps.audit.services import log_audit
from apps.communications.guard import CommunicationGuard
from apps.icp.models import ICP
from apps.leads.models import BuyingSignal, Company, Contact, Lead, LeadScore
from apps.pipeline.models import PipelineAccount


def score_lead(lead: Lead, icp: ICP | None = None) -> LeadScore:
    if icp is None:
        icp = lead.icp or ICP.objects.filter(workspace=lead.workspace, status=ICP.Status.APPROVED).first()

    company = lead.company
    contact = lead.contact
    signals = list(company.buying_signals.all())

    notes = {}

    # 1. Industry Fit (25)
    target_industries = [i.lower() for i in (icp.target_industries if icp else [])]
    ind_l = (company.industry or "").lower()
    if ind_l and any(t in ind_l or ind_l in t for t in target_industries):
        industry_pts = 25
        notes["industry"] = f"Strong match: '{company.industry}' is inside target ICP industries."
    elif ind_l and target_industries:
        industry_pts = 10
        notes["industry"] = f"Partial match: '{company.industry}' is adjacent to ICP industries."
    else:
        industry_pts = 12
        notes["industry"] = "No approved ICP industries configured; neutral baseline score."

    # 2. Company Size Fit (20)
    size_min = icp.company_size_min if icp else 20
    size_max = icp.company_size_max if icp else 500
    emp = company.employee_count or 0
    if size_min <= emp <= size_max:
        size_pts = 20
        notes["size"] = f"{emp} employees falls inside ICP sweet spot ({size_min}–{size_max})."
    elif size_min * 0.5 <= emp <= size_max * 1.5:
        size_pts = 12
        notes["size"] = f"{emp} employees is near the ICP range ({size_min}–{size_max})."
    else:
        size_pts = 5
        notes["size"] = f"{emp} employees is outside the target ICP range ({size_min}–{size_max})."

    # 3. Job Title Relevance (15)
    title_l = (contact.job_title or "").lower()
    personas = [p.lower() for p in (icp.buyer_personas if icp else [])]
    if any(k in title_l for k in ("head of", "vp", "director", "chief", "talent", "recruit", "people", "hr")):
        title_pts = 15
        notes["title"] = f"Decision-maker/buyer role match: '{contact.job_title}'."
    elif personas and any(p in title_l for p in personas):
        title_pts = 13
        notes["title"] = f"Matches ICP persona: '{contact.job_title}'."
    else:
        title_pts = 6
        notes["title"] = f"Indirect buyer title: '{contact.job_title}'."

    # 4. Pain Point Relevance (20)
    pain_l = (lead.pain_point or "").lower()
    icp_pains = [p.lower() for p in (icp.pain_points if icp else [])]
    if pain_l and any(
        any(w in pain_l for w in p.split() if len(w) > 4) for p in icp_pains
    ):
        pain_pts = 20
        notes["pain_point"] = f"Directly aligned with ICP pain point: '{lead.pain_point}'."
    elif pain_l:
        pain_pts = 12
        notes["pain_point"] = f"Identified operational pain point: '{lead.pain_point}'."
    else:
        pain_pts = 6
        notes["pain_point"] = "No explicit pain point captured yet."

    # 5. Buying Signal Strength (20)
    if signals:
        signal_pts = min(20, max(s.strength for s in signals))
        notes["buying_signal"] = f"Active signal: {signals[0].summary} ({signal_pts}/20)."
    else:
        signal_pts = 4
        notes["buying_signal"] = "No recent buying signals detected."

    total = industry_pts + size_pts + title_pts + pain_pts + signal_pts

    score_obj, _ = LeadScore.objects.update_or_create(
        lead=lead,
        defaults={
            "industry_fit": industry_pts,
            "company_size_fit": size_pts,
            "job_title_relevance": title_pts,
            "pain_point_relevance": pain_pts,
            "buying_signal_strength": signal_pts,
            "total_score": total,
            "breakdown_notes": notes,
        },
    )

    lead.score = total
    lead.icp = icp
    lead.explanation = (
        f"Score {total}/100 — Industry {industry_pts}/25, Size {size_pts}/20, "
        f"Title {title_pts}/15, Pain Point {pain_pts}/20, Signals {signal_pts}/20."
    )
    if lead.status == Lead.Status.NEW:
        lead.status = Lead.Status.QUALIFIED if total >= 65 else Lead.Status.DISQUALIFIED
    lead.save(update_fields=["score", "icp", "explanation", "status", "updated_at"])
    return score_obj


@transaction.atomic
def ingest_lead(
    workspace,
    *,
    company_name: str,
    domain: str,
    industry: str = "",
    employee_count: int = 100,
    location: str = "",
    company_description: str = "",
    first_name: str,
    last_name: str,
    email: str,
    job_title: str,
    linkedin_url: str = "",
    phone: str = "",
    source: str = Lead.Source.MANUAL,
    pain_point: str = "",
    buying_signal_summary: str = "",
    buying_signal_strength: int = 16,
    actor=None,
) -> tuple[Lead, bool, str]:
    """
    Unified intake path for ALL leads (discovery, inbound, CSV, manual):
      1. Normalize email/domain
      2. Deduplicate
      3. Check Do-Not-Contact suppression list
      4. Attach buying signals
      5. Deterministically score & explain
      6. Sync PipelineAccount
    Returns (lead, created, message).
    """
    norm_email = email.strip().lower()
    norm_domain = domain.strip().lower().replace("https://", "").replace("http://", "").split("/")[0]

    company, _ = Company.objects.get_or_create(
        workspace=workspace,
        domain=norm_domain,
        defaults={
            "name": company_name.strip(),
            "industry": industry,
            "employee_count": employee_count,
            "location": location,
            "description": company_description,
            "is_fictional": True,
        },
    )

    if buying_signal_summary:
        BuyingSignal.objects.get_or_create(
            company=company,
            summary=buying_signal_summary,
            defaults={
                "signal_type": BuyingSignal.SignalType.HIRING,
                "strength": min(20, max(1, buying_signal_strength)),
                "evidence": f"Captured during {source} intake (fictional demo signal).",
            },
        )

    existing_contact = Contact.objects.filter(workspace=workspace, email=norm_email).first()
    if existing_contact:
        existing_lead = Lead.objects.filter(workspace=workspace, contact=existing_contact).first()
        if existing_lead:
            existing_lead.is_duplicate = True
            existing_lead.save(update_fields=["is_duplicate", "updated_at"])
            log_audit(
                workspace,
                action="LEAD_DUPLICATE_DETECTED",
                entity_type="Lead",
                entity_id=str(existing_lead.id),
                summary=f"Duplicate lead skipped for {norm_email} ({company.name}).",
                severity=AuditLog.Severity.WARNING,
                actor=actor,
            )
            return existing_lead, False, f"Duplicate detected: {norm_email} already exists."

    contact = Contact.objects.create(
        workspace=workspace,
        company=company,
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        email=norm_email,
        job_title=job_title.strip(),
        linkedin_url=linkedin_url,
        phone=phone,
        is_fictional=True,
    )

    supp = CommunicationGuard.is_suppressed(workspace, email=norm_email, domain=norm_domain)
    icp = ICP.objects.filter(workspace=workspace, status=ICP.Status.APPROVED).first()

    lead = Lead.objects.create(
        workspace=workspace,
        company=company,
        contact=contact,
        icp=icp,
        source=source,
        pain_point=pain_point,
        status=Lead.Status.SUPPRESSED if supp else Lead.Status.NEW,
    )

    score_lead(lead, icp)

    if supp:
        lead.status = Lead.Status.SUPPRESSED
        lead.explanation = f"Suppressed ({supp.get_reason_display()}) — blocked from all outreach. {lead.explanation}"
        lead.save(update_fields=["status", "explanation", "updated_at"])
        stage = PipelineAccount.Stage.DO_NOT_CONTACT
        next_act = f"Blocked: {supp.get_reason_display()}"
    else:
        stage = (
            PipelineAccount.Stage.QUALIFIED
            if lead.status == Lead.Status.QUALIFIED
            else PipelineAccount.Stage.DISQUALIFIED
        )
        next_act = "Draft personalized outreach" if lead.status == Lead.Status.QUALIFIED else "Review qualification"

    PipelineAccount.objects.get_or_create(
        workspace=workspace,
        company=company,
        defaults={
            "primary_contact": contact,
            "stage": stage,
            "owner": actor,
            "next_action": next_act,
        },
    )

    log_audit(
        workspace,
        action="LEAD_INGESTED",
        entity_type="Lead",
        entity_id=str(lead.id),
        summary=f"Ingested {contact.full_name} @ {company.name} via {source} (Score {lead.score}/100, Status: {lead.status}).",
        severity=AuditLog.Severity.WARNING if supp else AuditLog.Severity.INFO,
        actor=actor,
    )
    return lead, True, f"Lead created with score {lead.score}/100."
