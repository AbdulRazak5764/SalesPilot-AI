import csv
import io
import json

from django.conf import settings as dj_settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST
import uuid

from apps.accounts.models import User, Workspace, WorkspaceSettings
from apps.agents.models import AgentExecution
from apps.agents.services import LeadScoringAgent, SalesOrchestrator
from apps.analytics.models import LearningRecommendation
from apps.analytics.services import build_analytics_summary
from apps.audit.models import AuditLog
from apps.audit.services import log_audit
from apps.business.models import BusinessProfile, KnowledgeFact, KnowledgeSource
from apps.campaigns.models import Approval, Campaign, Message, MessageVersion
from apps.communications.guard import CommunicationGuard
from apps.communications.models import CommunicationEvent
from apps.communications.providers import get_provider_status, get_providers
from apps.communications.recipient_guard import is_valid_email, is_valid_phone
from apps.conversations.models import Conversation, Reply
from apps.conversations.services import process_inbound_reply
from apps.icp.models import ICP
from apps.leads.models import Company, CompanyResearch, Contact, Lead, SuppressionRecord
from apps.leads.services import ingest_lead, score_lead
from apps.leads.web_research import run_company_web_research
from apps.pipeline.models import Meeting, PipelineAccount
from apps.simulation.services import advance_clock, get_or_create_clock


def _ctx(request, active_nav, extra=None):
    ws = request.user.workspace if request.user.is_authenticated else None
    ctx = {
        "active_nav": active_nav,
        "sim_clock": get_or_create_clock(ws) if ws else None,
    }
    if extra:
        ctx.update(extra)
    return ctx


_email_signer = TimestampSigner(salt="salespilot-email-verify")


def _next_user_route(user):
    if not user.email_verified:
        return "web-verify-email"
    if not user.workspace_id:
        return "web-workspace-create"
    if not user.onboarding_completed:
        return "web-onboarding"
    return "web-dashboard"


def _make_verify_url(request, user):
    token = _email_signer.sign(str(user.id))
    return request.build_absolute_uri(reverse("web-verify-email-token", args=[token]))


# ============================================================
# WELCOME, REGISTER, LOGIN, VERIFY, RESET, WORKSPACE
# ============================================================
def welcome_view(request):
    if request.user.is_authenticated:
        return redirect(_next_user_route(request.user))
    return render(request, "auth/welcome.html")


def register_view(request):
    if request.user.is_authenticated:
        return redirect(_next_user_route(request.user))
    if request.method == "POST":
        full_name = (request.POST.get("full_name") or "").strip()
        email = (request.POST.get("email") or "").strip().lower()
        company_name = (request.POST.get("company_name") or "").strip()
        password = request.POST.get("password") or ""
        confirm_password = request.POST.get("confirm_password") or ""
        terms = request.POST.get("terms") == "on"

        if not full_name or not email or not company_name or not password:
            messages.error(request, "All required fields must be filled.")
            return render(request, "auth/register.html", {"form_data": request.POST})
        if not is_valid_email(email):
            messages.error(request, "Please enter a valid work email address.")
            return render(request, "auth/register.html", {"form_data": request.POST})
        if password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return render(request, "auth/register.html", {"form_data": request.POST})
        if not terms:
            messages.error(request, "Please accept the Terms and Conditions to continue.")
            return render(request, "auth/register.html", {"form_data": request.POST})
        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, "An account with this email already exists. Please sign in.")
            return render(request, "auth/register.html", {"form_data": request.POST})
        try:
            validate_password(password)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
            return render(request, "auth/register.html", {"form_data": request.POST})

        # Create isolated new user — NEVER attach to an existing workspace!
        user = User.objects.create_user(
            email=email,
            password=password,
            full_name=full_name,
            company_name=company_name,
            workspace=None,
            role=User.Role.OWNER,
            email_verified=False,
            onboarding_completed=False,
            onboarding_step=1,
        )
        login(request, user)
        messages.success(request, "Account created! Please verify your email to continue.")
        return redirect("web-verify-email")

    return render(request, "auth/register.html", {"form_data": {}})


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_next_user_route(request.user))
    if request.method == "POST":
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""
        remember_me = request.POST.get("remember_me") == "on"
        user = authenticate(request, email=email, password=password)
        if user:
            login(request, user)
            request.session.set_expiry(60 * 60 * 24 * 14 if remember_me else 0)
            return redirect(_next_user_route(user))
        messages.error(request, "Invalid email or password.")
    return render(request, "auth/login.html")


@login_required
def verify_email_view(request):
    if request.user.email_verified:
        return redirect(_next_user_route(request.user))
    verify_url = _make_verify_url(request, request.user)
    if request.method == "POST":
        messages.info(request, "A fresh verification link has been generated below (dev/sandbox mode).")
    return render(request, "auth/verify_email.html", {
        "dev_verify_url": verify_url if dj_settings.DEBUG else "",
        "email": request.user.email,
    })


def verify_email_token_view(request, token):
    try:
        user_id = _email_signer.unsign(token, max_age=60 * 60 * 24)  # 24h TTL
    except SignatureExpired:
        messages.error(request, "Verification link expired. Please request a new one.")
        return redirect("web-verify-email" if request.user.is_authenticated else "web-login")
    except BadSignature:
        messages.error(request, "Invalid verification token.")
        return redirect("web-verify-email" if request.user.is_authenticated else "web-login")

    user = User.objects.filter(pk=user_id).first()
    if not user:
        messages.error(request, "User account not found.")
        return redirect("web-login")
    user.email_verified = True
    user.email_verified_at = timezone.now()
    user.save(update_fields=["email_verified", "email_verified_at", "updated_at"])
    login(request, user)
    messages.success(request, "Email verified successfully! Now create your workspace.")
    return redirect(_next_user_route(user))


def forgot_password_view(request):
    sent = False
    if request.method == "POST":
        email = (request.POST.get("email") or "").strip().lower()
        if not is_valid_email(email):
            messages.error(request, "Please enter a valid email address.")
        else:
            sent = True
            messages.success(request, "If an account exists for that email, a password reset link has been queued.")
    return render(request, "auth/forgot_password.html", {"sent": sent})


@login_required
def create_workspace_view(request):
    if not request.user.email_verified:
        return redirect("web-verify-email")
    if request.user.workspace_id:
        return redirect(_next_user_route(request.user))

    if request.method == "POST":
        ws_name = (request.POST.get("workspace_name") or "").strip()
        company_name = (request.POST.get("company_name") or request.user.company_name or "").strip()
        industry = (request.POST.get("industry") or "B2B Software").strip()
        if not ws_name:
            messages.error(request, "Workspace name is required.")
            return render(request, "auth/workspace_create.html", {"default_company": company_name})

        slug_base = slugify(ws_name) or "workspace"
        slug = f"{slug_base}-{uuid.uuid4().hex[:6]}"
        ws = Workspace.objects.create(name=ws_name, slug=slug, is_demo=False)
        WorkspaceSettings.objects.create(workspace=ws)
        get_or_create_clock(ws)
        BusinessProfile.objects.create(
            workspace=ws,
            name=company_name or ws_name,
            industry=industry,
            description=f"{company_name or ws_name} workspace on SalesPilot AI.",
            is_fictional=False,
        )
        request.user.workspace = ws
        request.user.company_name = company_name
        request.user.role = User.Role.OWNER
        request.user.onboarding_step = 1
        request.user.onboarding_data = {"business_name": company_name or ws_name, "industry": industry}
        request.user.save()
        log_audit(ws, "WORKSPACE_CREATED", "Workspace", f"{request.user.full_name} created isolated workspace '{ws.name}'.", actor=request.user)
        messages.success(request, f"Workspace '{ws.name}' created! Let's complete your 7-step setup.")
        return redirect("web-onboarding")

    return render(request, "auth/workspace_create.html", {"default_company": request.user.company_name})


def logout_view(request):
    logout(request)
    return redirect("web-welcome")


@login_required
@require_POST
def advance_clock_view(request):
    clock = advance_clock(request.user.workspace, 1)
    messages.success(request, f"Simulated clock advanced to Day {clock.day_number} ({clock.current_date}).")
    return redirect(request.META.get("HTTP_REFERER") or "web-dashboard")


# ============================================================
# EXECUTIVE DASHBOARD
# ============================================================
@login_required
def dashboard_view(request):
    if not request.user.email_verified:
        return redirect("web-verify-email")
    if not request.user.workspace_id:
        return redirect("web-workspace-create")
    if not request.user.onboarding_completed:
        return redirect("web-onboarding")
    ws = request.user.workspace
    summary = build_analytics_summary(ws)
    audit = AuditLog.objects.filter(workspace=ws)[:8]
    executions = AgentExecution.objects.filter(workspace=ws)[:5]
    return render(request, "dashboard/index.html", _ctx(request, "dashboard", {
        "kpis": summary["kpis"],
        "funnel_json": json.dumps(summary["funnel"]),
        "channels_json": json.dumps(summary["channels"]),
        "audit_logs": audit,
        "executions": executions,
    }))


# ============================================================
# 7-STEP SETUP WIZARD
# ============================================================
@login_required
def onboarding_view(request):
    u = request.user
    step = int(request.GET.get("step") or u.onboarding_step or 1)
    step = max(1, min(7, step))
    data = dict(u.onboarding_data or {})

    if request.method == "POST":
        action = request.POST.get("action", "next")
        for key in (
            "business_name", "industry", "website", "description", "products",
            "icp_target", "approved_fact", "daily_send_limit", "monthly_send_limit",
            "test_email", "test_phone",
        ):
            if key in request.POST:
                data[key] = request.POST.get(key, "").strip()

        if action == "finish":
            # FIX #6: Block empty onboarding from completing and unlocking outbound sends
            if not (data.get("business_name") or "").strip() or not (data.get("description") or "").strip() or not (data.get("approved_fact") or "").strip():
                messages.error(request, "Business Name, Description, and at least one Approved Fact are required before completing setup.")
                return redirect("/onboarding/?step=1")
            if data.get("test_email") and not is_valid_email(data["test_email"]):
                messages.error(request, f"Invalid test email: {data['test_email']}")
                return redirect("/onboarding/?step=6")
            if data.get("test_phone") and not is_valid_phone(data["test_phone"]):
                messages.error(request, f"Invalid test phone (use E.164 like +918919701520): {data['test_phone']}")
                return redirect("/onboarding/?step=6")

            # Only workspace OWNER may update BusinessProfile, KnowledgeFact, or WorkspaceSettings
            if u.role == User.Role.OWNER:
                if data.get("business_name"):
                    BusinessProfile.objects.update_or_create(
                        workspace=u.workspace,
                        defaults={
                            "name": data["business_name"],
                            "industry": data.get("industry", "B2B Software"),
                            "website": data.get("website", ""),
                            "description": data.get("description", ""),
                        },
                    )
                if data.get("approved_fact"):
                    KnowledgeFact.objects.get_or_create(
                        workspace=u.workspace, fact_code="ONB-001",
                        defaults={"category": KnowledgeFact.Category.CAPABILITY, "statement": data["approved_fact"], "is_approved": True},
                    )
                ws_settings, _ = WorkspaceSettings.objects.get_or_create(workspace=u.workspace)
                if data.get("daily_send_limit"):
                    ws_settings.daily_send_limit = max(1, min(1000, int(data["daily_send_limit"])))
                if data.get("monthly_send_limit"):
                    ws_settings.monthly_send_limit = max(1, min(10000, int(data["monthly_send_limit"])))
                ws_settings.save()

            u.onboarding_data = data
            u.onboarding_step = 7
            u.onboarding_completed = True
            u.onboarding_completed_at = timezone.now()
            u.save()
            log_audit(u.workspace, "ONBOARDING_COMPLETED", "User", f"{u.full_name} completed 7-step setup wizard.", actor=u)
            messages.success(request, "Setup complete! Sandbox outbound unlocked under Rule 9.")
            return redirect("web-dashboard")

        next_step = max(1, min(7, step - 1 if action == "prev" else step + 1))
        u.onboarding_data = data
        u.onboarding_step = next_step
        u.save(update_fields=["onboarding_data", "onboarding_step", "updated_at"])
        return redirect(f"/onboarding/?step={next_step}")

    steps_labels = ["Business", "Products & ICP", "Approved Facts", "Comm Rules", "Channels", "Test Recipients", "Review"]
    return render(request, "onboarding/wizard.html", _ctx(request, "onboarding", {
        "step": step,
        "steps_labels": steps_labels,
        "data": data,
        "integrations": get_provider_status(),
    }))


# ============================================================
# STRATEGY: BUSINESS, KNOWLEDGE, RESEARCH, ICP
# ============================================================
@login_required
def business_view(request):
    profile, _ = BusinessProfile.objects.get_or_create(
        workspace=request.user.workspace,
        defaults={"name": "HireFlow AI", "description": "Fictional recruitment workflow automation software."},
    )
    if request.method == "POST":
        if request.user.role != User.Role.OWNER:
            messages.error(request, "Only a workspace Owner may edit the Business Profile.")
            return redirect("web-business")
        for field in ("name", "industry", "website", "tagline", "description", "value_proposition", "target_region"):
            setattr(profile, field, request.POST.get(field, "").strip())
        profile.save()
        log_audit(request.user.workspace, "BUSINESS_UPDATED", "BusinessProfile", f"Updated {profile.name}.", actor=request.user)
        messages.success(request, "Business profile saved.")
        return redirect("web-business")
    return render(request, "pages/business.html", _ctx(request, "business", {"profile": profile}))


@login_required
def knowledge_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        if request.user.role != User.Role.OWNER:
            messages.error(request, "Only a workspace Owner may add or edit approved knowledge facts.")
            return redirect("web-knowledge")
        code = (request.POST.get("fact_code") or "").strip().upper()
        stmt = (request.POST.get("statement") or "").strip()
        cat = request.POST.get("category") or "capability"
        if code and stmt:
            KnowledgeFact.objects.update_or_create(
                workspace=ws, fact_code=code, defaults={"category": cat, "statement": stmt, "is_approved": True}
            )
            messages.success(request, f"Approved fact {code} saved.")
        return redirect("web-knowledge")
    facts = KnowledgeFact.objects.filter(workspace=ws)
    sources = KnowledgeSource.objects.filter(workspace=ws)
    return render(request, "pages/knowledge.html", _ctx(request, "knowledge", {"facts": facts, "sources": sources}))


@login_required
def research_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "market_agent":
            res = SalesOrchestrator(ws).run_market_research()
            messages.success(request, f"MarketResearchAgent completed ({res.get('model_used', 'done')}).")
            return redirect("web-icp")
        company_name = (request.POST.get("company_name") or "").strip()
        domain = (request.POST.get("domain") or "").strip()
        if company_name:
            norm_domain = domain.lower() or f"{company_name.lower().replace(' ', '')}.example"
            company, _ = Company.objects.get_or_create(
                workspace=ws, domain=norm_domain, defaults={"name": company_name, "is_fictional": False}
            )
            res = run_company_web_research(company.name, company.domain)
            CompanyResearch.objects.create(
                workspace=ws, company=company, query=res.query, provider=res.provider,
                summary=res.summary, sources=res.sources, extracted_facts=res.extracted_facts,
                prompt_injection_detected=res.prompt_injection_detected,
                injection_notes=res.injection_notes, llm_model_used=res.llm_model_used,
            )
            messages.success(request, f"Web research completed for {company.name} via {res.provider}.")
            return redirect("web-research")
    records = CompanyResearch.objects.filter(workspace=ws).select_related("company")[:30]
    return render(request, "pages/research.html", _ctx(request, "research", {"records": records}))


@login_required
def icp_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        icp = get_object_or_404(ICP, workspace=ws, pk=request.POST.get("icp_id"))
        icp.status = ICP.Status.APPROVED
        icp.approved_by = request.user
        icp.approved_at = timezone.now()
        icp.save()
        log_audit(ws, "ICP_APPROVED", "ICP", f"Approved ICP '{icp.name}'.", actor=request.user)
        messages.success(request, f"ICP '{icp.name}' approved.")
        return redirect("web-icp")
    icps = ICP.objects.filter(workspace=ws)
    return render(request, "pages/icp.html", _ctx(request, "icp", {"icps": icps}))


# ============================================================
# LEADS, AGENTS, CAMPAIGNS, APPROVALS
# ============================================================
@login_required
def discovery_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "csv":
            text = request.POST.get("csv_text", "")
            created = duplicates = 0
            for row in csv.DictReader(io.StringIO(text)):
                if not row.get("email"):
                    continue
                _, is_new, _ = ingest_lead(
                    ws,
                    company_name=row.get("company_name", "Imported Corp"),
                    domain=row.get("domain", row["email"].split("@")[-1]),
                    industry=row.get("industry", "SaaS"),
                    employee_count=int(row.get("employee_count") or 100),
                    first_name=row.get("first_name", "Contact"),
                    last_name=row.get("last_name", ""),
                    email=row["email"],
                    phone=(row.get("phone") or "").strip(),
                    job_title=row.get("job_title", "Manager"),
                    source=Lead.Source.CSV_IMPORT,
                    pain_point=row.get("pain_point", ""),
                    actor=request.user,
                )
                if is_new:
                    created += 1
                else:
                    duplicates += 1
            messages.success(request, f"CSV import complete: {created} created, {duplicates} duplicates skipped.")
        else:
            try:
                res = SalesOrchestrator(ws).run_discovery_and_scoring(actor=request.user)
                messages.success(request, f"Discovered {res['discovery']['created_leads']} new lead(s), skipped {res['discovery']['duplicates_skipped']} duplicate(s).")
            except Exception as exc:
                messages.error(request, str(exc))
        return redirect("web-leads")
    return render(request, "pages/discovery.html", _ctx(request, "discovery"))


@login_required
def leads_view(request):
    ws = request.user.workspace
    if request.method == "POST" and request.POST.get("action") == "rescore":
        LeadScoringAgent(ws).run()
        messages.success(request, "All leads rescored deterministically.")
        return redirect("web-leads")
    qs = Lead.objects.filter(workspace=ws).select_related("company", "contact", "score_detail")
    q = (request.GET.get("q") or "").strip()
    status_f = (request.GET.get("status") or "").strip()
    if q:
        qs = qs.filter(company__name__icontains=q) | qs.filter(contact__email__icontains=q)
    if status_f:
        qs = qs.filter(status=status_f)
    page_obj = Paginator(qs, 15).get_page(request.GET.get("page"))
    return render(request, "pages/leads.html", _ctx(request, "leads", {"page_obj": page_obj, "status_f": status_f}))


@login_required
def lead_detail_view(request, pk):
    lead = get_object_or_404(Lead.objects.select_related("company", "contact", "score_detail"), workspace=request.user.workspace, pk=pk)
    if request.method == "POST":
        score_lead(lead)
        messages.success(request, "Lead score refreshed.")
        return redirect("web-lead-detail", pk=pk)
    return render(request, "pages/lead_detail.html", _ctx(request, "leads", {"lead": lead}))


@login_required
def agents_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        key = request.POST.get("agent_key")
        orch = SalesOrchestrator(ws)
        try:
            if key == "market-research":
                orch.run_market_research()
            elif key == "lead-discovery":
                orch.run_discovery_and_scoring(actor=request.user)
            elif key == "lead-scoring":
                LeadScoringAgent(ws).run()
            elif key == "learning":
                orch.run_learning_cycle()
            messages.success(request, f"Agent '{key}' executed successfully.")
        except Exception as exc:
            messages.error(request, str(exc))
        return redirect("web-agents")

    catalog = [
        ("Market Research Agent", "Analyzes business & approved facts to propose ICP", "market-research"),
        ("ICP Research Agent", "Validates target segment fit & buyer personas", "market-research"),
        ("Lead Discovery Agent", "Discovers ICP-matched companies via intake", "lead-discovery"),
        ("Lead Qualification Agent", "Deterministic 0–100 score with explanation", "lead-scoring"),
        ("Email Personalization Agent", "Drafts grounded email outreach", ""),
        ("Campaign Strategy Agent", "Coordinates sequences & daily caps", ""),
        ("Sales Follow-up Agent", "Drafts replies & routes positive intent", ""),
        ("Meeting Scheduling Agent", "Prepares fictional booking slots", ""),
        ("Learning & Optimization Agent", "Generates human-reviewable recommendations", "learning"),
    ]
    executions = AgentExecution.objects.filter(workspace=ws)[:30]
    return render(request, "pages/agents.html", _ctx(request, "agents", {"catalog": catalog, "executions": executions}))


@login_required
def campaigns_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create":
            name = (request.POST.get("name") or "").strip()
            if name:
                Campaign.objects.create(
                    workspace=ws, name=name,
                    description=request.POST.get("description", ""),
                    daily_limit=max(1, int(request.POST.get("daily_limit") or 5)),
                    total_limit=max(1, int(request.POST.get("total_limit") or 40)),
                    created_by=request.user,
                )
                messages.success(request, f"Campaign '{name}' created.")
        elif action == "draft":
            camp = get_object_or_404(Campaign, workspace=ws, pk=request.POST.get("campaign_id"))
            ch = request.POST.get("channel", "email")
            leads = list(Lead.objects.filter(workspace=ws, status=Lead.Status.QUALIFIED)[:4])
            res = SalesOrchestrator(ws).run_outreach_drafting(camp, leads, channel=ch)
            messages.success(request, f"Drafted {res['drafted_count']} {ch} message(s).")
        elif action == "toggle":
            camp = get_object_or_404(Campaign, workspace=ws, pk=request.POST.get("campaign_id"))
            camp.status = Campaign.Status.PAUSED if camp.status == Campaign.Status.ACTIVE else Campaign.Status.ACTIVE
            camp.save()
            messages.success(request, f"Campaign '{camp.name}' is now {camp.status}.")
        return redirect("web-campaigns")
    campaigns = Campaign.objects.filter(workspace=ws)
    return render(request, "pages/campaigns.html", _ctx(request, "campaigns", {"campaigns": campaigns}))


@login_required
def approvals_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        msg = get_object_or_404(Message, workspace=ws, pk=request.POST.get("message_id"))
        action = request.POST.get("action")
        if action == "approve":
            supp = CommunicationGuard.is_suppressed(ws, email=msg.contact.email, domain=msg.company.domain)
            if supp:
                messages.error(request, f"Cannot approve: {msg.contact.email} is on DNC ({supp.get_reason_display()}).")
            else:
                ok, reason = CommunicationGuard.check_no_invention(ws, f"{msg.subject}\n{msg.body}", msg.cited_fact_codes)
                if not ok:
                    messages.error(request, f"No-Invention guard blocked approval: {reason}")
                else:
                    Approval.objects.create(workspace=ws, message=msg, message_version=msg.current_version, decision="approved", reviewer=request.user)
                    msg.status = Message.Status.APPROVED
                    msg.blocked_reason = ""
                    msg.save()
                    messages.success(request, f"Approved v{msg.current_version} for {msg.contact.full_name}.")
        elif action == "reject":
            Approval.objects.create(workspace=ws, message=msg, message_version=msg.current_version, decision="rejected", reviewer=request.user)
            msg.status = Message.Status.REJECTED
            msg.save()
            messages.warning(request, f"Rejected message to {msg.contact.full_name}.")
        elif action == "send":
            res = CommunicationGuard.send_message(msg, actor=request.user)
            if res.allowed:
                messages.success(request, res.reason)
            else:
                messages.error(request, f"[{res.rule}] {res.reason}")
        return redirect("web-approvals")
    msgs = Message.objects.filter(workspace=ws).select_related("company", "contact", "campaign")[:40]
    return render(request, "pages/approvals.html", _ctx(request, "approvals", {"messages_list": msgs}))


# ============================================================
# CHANNELS, INBOX, PIPELINE, MEETINGS, ANALYTICS, LEARNING, GOVERNANCE
# ============================================================
@login_required
def email_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        to_email = (request.POST.get("to_email") or "").strip()
        subject = (request.POST.get("subject") or "Sandbox Test").strip()
        body = (request.POST.get("body") or "").strip()
        if not request.user.onboarding_completed:
            messages.error(request, "Complete Setup Wizard before sending outbound emails.")
        else:
            r = get_providers()["email"].send_email(to_email=to_email, subject=subject, body=body, message_id=f"web-{int(timezone.now().timestamp())}")
            if r.success:
                messages.success(request, r.detail)
            else:
                messages.error(request, f"[{r.status}] {r.detail}")
        return redirect("web-email")
    events = CommunicationEvent.objects.filter(workspace=ws, channel="email").select_related("contact")[:40]
    return render(request, "pages/email.html", _ctx(request, "email", {"events": events}))


@login_required
def linkedin_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        msg = get_object_or_404(Message, workspace=ws, pk=request.POST.get("message_id"))
        is_auto = request.POST.get("action") == "test_auto"
        res = CommunicationGuard.send_message(msg, is_automated_attempt=is_auto, allow_manual_linkedin=not is_auto, actor=request.user)
        if res.allowed:
            messages.success(request, "Manual LinkedIn task marked completed.")
        else:
            messages.error(request, f"[{res.rule}] {res.reason}")
        return redirect("web-linkedin")
    tasks = Message.objects.filter(workspace=ws, channel__startswith="linkedin").select_related("company", "contact")
    return render(request, "pages/linkedin.html", _ctx(request, "linkedin", {"tasks": tasks}))


@login_required
def phone_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        contact = get_object_or_404(Contact, workspace=ws, pk=request.POST.get("contact_id"))
        body = (request.POST.get("body") or "").strip()
        if body:
            reply = process_inbound_reply(ws, contact, body, channel="phone", actor=request.user)
            messages.success(request, f"Call classified as '{reply.classification}'. Sequence paused.")
        return redirect("web-phone")
    contacts = Contact.objects.filter(workspace=ws).select_related("company")
    scripts = Message.objects.filter(workspace=ws, channel="phone").select_related("company", "contact")
    return render(request, "pages/phone.html", _ctx(request, "phone", {"contacts": contacts, "scripts": scripts}))


@login_required
def inbox_view(request):
    ws = request.user.workspace
    convs = Conversation.objects.filter(workspace=ws).select_related("company", "contact").prefetch_related("replies")
    active = convs.filter(pk=request.GET.get("c")).first() or convs.first()
    if request.method == "POST" and active:
        body = (request.POST.get("body") or "").strip()
        if body:
            clock = get_or_create_clock(ws)
            Reply.objects.create(
                workspace=ws, conversation=active, contact=active.contact, channel=active.channel,
                direction="outbound", body=body, classification="positive", confidence=1.0,
                simulated_date=clock.current_date,
            )
            messages.success(request, "Human reply logged.")
        return redirect(f"/inbox/?c={active.id}")
    return render(request, "pages/inbox.html", _ctx(request, "inbox", {"conversations": convs, "active": active}))


@login_required
def pipeline_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        acc = get_object_or_404(PipelineAccount, workspace=ws, pk=request.POST.get("account_id"))
        acc.stage = request.POST.get("stage", acc.stage)
        acc.save(update_fields=["stage", "updated_at"])
        messages.success(request, f"Moved {acc.company.name} to {acc.get_stage_display()}.")
        return redirect("web-pipeline")
    stages = [
        ("new", "New"), ("qualified", "Qualified"), ("outreach_active", "Outreach Active"),
        ("replied", "Replied"), ("interested", "Interested"), ("meeting_booked", "Meeting Booked"),
        ("not_interested", "Not Interested"), ("do_not_contact", "Do Not Contact"),
    ]
    accounts = list(PipelineAccount.objects.filter(workspace=ws).select_related("company", "primary_contact"))
    columns = [(k, lbl, [a for a in accounts if a.stage == k]) for k, lbl in stages]
    return render(request, "pages/pipeline.html", _ctx(request, "pipeline", {"columns": columns, "stages": stages}))


@login_required
def meetings_view(request):
    ws = request.user.workspace
    clock = get_or_create_clock(ws)
    slots = get_providers()["meeting"].list_slots(clock.current_date)
    if request.method == "POST":
        contact = get_object_or_404(Contact, workspace=ws, pk=request.POST.get("contact_id"))
        title = (request.POST.get("title") or "Intro Call").strip()
        scheduled_at = request.POST.get("scheduled_at")
        Meeting.objects.create(workspace=ws, company=contact.company, contact=contact, owner=request.user, title=title, scheduled_at=scheduled_at)
        PipelineAccount.objects.filter(workspace=ws, company=contact.company).update(stage="meeting_booked")
        messages.success(request, f"Meeting '{title}' booked with {contact.full_name}.")
        return redirect("web-meetings")
    meetings = Meeting.objects.filter(workspace=ws).select_related("company", "contact")
    contacts = Contact.objects.filter(workspace=ws).select_related("company")
    return render(request, "pages/meetings.html", _ctx(request, "meetings", {"meetings": meetings, "contacts": contacts, "slots": slots}))


@login_required
def analytics_view(request):
    summary = build_analytics_summary(request.user.workspace)
    return render(request, "pages/analytics.html", _ctx(request, "analytics", {
        "kpis": summary["kpis"],
        "industries_json": json.dumps(summary["industries"]),
        "message_ideas": summary["message_ideas"],
    }))


@login_required
def learning_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "generate":
            SalesOrchestrator(ws).run_learning_cycle()
            messages.success(request, "Learning recommendations updated.")
        else:
            rec = get_object_or_404(LearningRecommendation, workspace=ws, pk=request.POST.get("rec_id"))
            rec.status = "approved" if action == "approve" else "dismissed"
            rec.reviewed_by = request.user
            rec.reviewed_at = timezone.now()
            rec.save()
            messages.success(request, f"Recommendation {rec.status}.")
        return redirect("web-learning")
    recs = LearningRecommendation.objects.filter(workspace=ws)
    return render(request, "pages/learning.html", _ctx(request, "learning", {"recs": recs}))


@login_required
def guided_workflow_view(request):
    ws = request.user.workspace
    counts = {
        "found": Company.objects.filter(workspace=ws).count(),
        "researched": CompanyResearch.objects.filter(workspace=ws).count(),
        "qualified": Lead.objects.filter(workspace=ws, status__in=["qualified", "handoff", "replied", "active"]).count(),
        "approved": Approval.objects.filter(workspace=ws, decision="approved").count(),
        "contacted": CommunicationEvent.objects.filter(workspace=ws, counts_as_touch=True).count(),
        "meetings": Meeting.objects.filter(workspace=ws).count(),
    }
    raw_steps = [
        ("FOUND", "1. Find Company", f"{counts['found']} company record(s) in workspace.", "web-discovery", counts["found"] > 0),
        ("RESEARCHED", "2. Real Web Research", f"{counts['researched']} Tavily/SerpAPI research record(s).", "web-research", counts["researched"] > 0),
        ("QUALIFIED", "3. Explainable Qualification", f"{counts['qualified']} qualified lead(s) scored 0–100.", "web-leads", counts["qualified"] > 0),
        ("APPROVAL", "4. Human Approval", f"{counts['approved']} approved message version(s).", "web-approvals", counts["approved"] > 0),
        ("CONTACTED", "5. Safe Sandbox Send", f"{counts['contacted']} Rule 9-checked touch(es) sent.", "web-email", counts["contacted"] > 0),
        ("MEETING BOOKED", "6. Book Test Meeting", f"{counts['meetings']} meeting(s) booked.", "web-meetings", counts["meetings"] > 0),
    ]
    next_found = False
    steps = []
    next_step = None
    for badge, title, desc, url_name, is_done in raw_steps:
        if is_done:
            state = "done"
        elif not next_found:
            state = "next"
            next_found = True
            next_step = {"title": title, "desc": desc, "url_name": url_name}
        else:
            state = "pending"
        steps.append((badge, title, desc, url_name, state))
    return render(request, "pages/guided_workflow.html", _ctx(request, "guided", {
        "steps": steps,
        "next_step": next_step,
        "completed_count": sum(1 for s in steps if s[4] == "done"),
    }))


@login_required
def governance_view(request):
    ws = request.user.workspace
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add_dnc":
            SuppressionRecord.objects.create(
                workspace=ws,
                email=(request.POST.get("email") or "").strip().lower(),
                domain=(request.POST.get("domain") or "").strip().lower(),
                reason=request.POST.get("reason", "manual"),
                notes=request.POST.get("notes", ""),
            )
            messages.success(request, "Added to Do Not Contact list.")
        elif action == "save_settings":
            s, _ = WorkspaceSettings.objects.get_or_create(workspace=ws)
            s.daily_send_limit = max(1, int(request.POST.get("daily_send_limit") or 10))
            s.monthly_send_limit = max(1, int(request.POST.get("monthly_send_limit") or 200))
            s.save()
            messages.success(request, "Safety limits updated.")
        return redirect("web-governance")
    return render(request, "pages/governance.html", _ctx(request, "governance", {
        "integrations": get_provider_status(),
        "suppressions": SuppressionRecord.objects.filter(workspace=ws),
        "audit_logs": AuditLog.objects.filter(workspace=ws)[:40],
        "ws_settings": WorkspaceSettings.objects.get_or_create(workspace=ws)[0],
        "team": User.objects.filter(workspace=ws),
    }))
