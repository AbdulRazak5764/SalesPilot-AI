"""Generate polished 3-page docs/DESIGN_NOTE.pdf using ReportLab."""

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#0B1220")
BLUE = colors.HexColor("#2563EB")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
LIGHT_BG = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
SUCCESS_BG = colors.HexColor("#ECFDF5")
SUCCESS = colors.HexColor("#065F46")


def footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(1.8 * cm, 1.3 * cm, A4[0] - 1.8 * cm, 1.3 * cm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(1.8 * cm, 0.85 * cm, "SalesPilot AI — Design Note (HireFlow AI Fictional Demo Workspace)")
    canvas.drawRightString(A4[0] - 1.8 * cm, 0.85 * cm, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf(output_path: str):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.8 * cm,
        title="SalesPilot AI — Design Note",
        author="Abdul Razak",
    )

    styles = getSampleStyleSheet()
    s_eyebrow = ParagraphStyle("Eyebrow", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=BLUE, spaceAfter=4)
    s_title = ParagraphStyle("Title", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=22, textColor=NAVY, alignment=0, spaceAfter=4, leading=26)
    s_sub = ParagraphStyle("Sub", parent=styles["Normal"], fontName="Helvetica", fontSize=10, textColor=MUTED, spaceAfter=12)
    s_h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=12.5, textColor=NAVY, spaceBefore=12, spaceAfter=5)
    s_body = ParagraphStyle("Body", parent=styles["Normal"], fontName="Helvetica", fontSize=9.2, textColor=SLATE, leading=13.5, spaceAfter=6)
    s_bullet = ParagraphStyle("Bullet", parent=s_body, leftIndent=12, bulletIndent=4, spaceAfter=3)
    s_cell = ParagraphStyle("Cell", parent=styles["Normal"], fontName="Helvetica", fontSize=8.3, textColor=SLATE, leading=11)
    s_cell_b = ParagraphStyle("CellB", parent=s_cell, fontName="Helvetica-Bold", textColor=NAVY)

    story = []

    # Header block
    story.append(Paragraph("TECHNICAL TAKE-HOME SUBMISSION  ·  DECEMBER 2026", s_eyebrow))
    story.append(Paragraph("SalesPilot AI — Design Note", s_title))
    story.append(Paragraph(
        "Autonomous Multi-Agent B2B Sales Intelligence &amp; Automation Platform  |  Fictional Demo Business: <b>HireFlow AI</b>",
        s_sub,
    ))
    story.append(HRFlowable(width="100%", thickness=1.5, color=BLUE, spaceAfter=10))

    # Section 1
    story.append(Paragraph("1. Purpose, Scope &amp; Safety Posture", s_h2))
    story.append(Paragraph(
        "SalesPilot AI implements a complete B2B go-to-market loop for a fictional recruitment workflow automation product, "
        "<b>HireFlow AI</b>. Every stage is covered end-to-end: market research and ICP approval, fictional lead discovery, "
        "unified intake and deterministic scoring, personalized multi-channel drafting, human-in-the-loop approval, reply "
        "classification with account-level handoff, simulated meeting booking, and closed-loop learning.",
        s_body,
    ))
    callout = Table(
        [[Paragraph(
            "<b>Zero Real Outreach Guarantee:</b> All companies, contacts, emails, LinkedIn tasks, phone calls, and meetings "
            "are simulated behind clean Python provider interfaces. LinkedIn connection requests and DMs are manual human tasks only.",
            ParagraphStyle("Callout", parent=s_body, textColor=SUCCESS, spaceAfter=0),
        )]],
        colWidths=[doc.width],
    )
    callout.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SUCCESS_BG),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#A7F3D0")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(callout)

    # Section 2
    story.append(Paragraph("2. Architecture: Agents vs. Plain Code", s_h2))
    story.append(Paragraph(
        "A core design principle is keeping <b>creative synthesis</b> in LLM agents and <b>compliance, math, and state "
        "transitions</b> in deterministic Python code. Prompts are never trusted to enforce hard business rules.",
        s_body,
    ))

    arch_rows = [
        [Paragraph("Stage", s_cell_b), Paragraph("Component", s_cell_b), Paragraph("Mode", s_cell_b), Paragraph("Reasoning", s_cell_b)],
        [Paragraph("Market &amp; ICP", s_cell), Paragraph("MarketResearchAgent", s_cell), Paragraph("LLM + JSON", s_cell), Paragraph("Synthesizes free-text product facts into structured ICP.", s_cell)],
        [Paragraph("Lead Discovery", s_cell), Paragraph("LeadDiscoveryAgent", s_cell), Paragraph("Provider Adapter", s_cell), Paragraph("Reproducible fictional pool; zero scraping.", s_cell)],
        [Paragraph("Capture &amp; Score", s_cell), Paragraph("ingest_lead / score_lead", s_cell), Paragraph("Plain Python", s_cell), Paragraph("100% deterministic dedupe, DNC &amp; 0–100 rubric.", s_cell)],
        [Paragraph("Outreach Drafts", s_cell), Paragraph("OutreachPersonalizationAgent", s_cell), Paragraph("LLM + Guard", s_cell), Paragraph("Tailors tone to company context &amp; approved facts.", s_cell)],
        [Paragraph("Safety &amp; Sending", s_cell), Paragraph("CommunicationGuard", s_cell), Paragraph("Plain Python", s_cell), Paragraph("Fail-closed enforcement of all 8 rules + row locks.", s_cell)],
        [Paragraph("Reply Handling", s_cell), Paragraph("ReplyIntelligenceAgent + handler", s_cell), Paragraph("LLM + Python", s_cell), Paragraph("Classifies intent; code pauses contact &amp; account.", s_cell)],
        [Paragraph("Report &amp; Learn", s_cell), Paragraph("AnalyticsLearningAgent", s_cell), Paragraph("SQL + Agent", s_cell), Paragraph("Real DB metrics; human approves any ICP/msg change.", s_cell)],
    ]
    t_arch = Table(arch_rows, colWidths=[2.7 * cm, 4.6 * cm, 2.5 * cm, 7.6 * cm])
    t_arch.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_arch)

    # Section 3
    story.append(Paragraph("3. Agent Handoffs &amp; Orchestration", s_h2))
    story.append(Paragraph(
        "<b>SalesOrchestrator</b> coordinates the 6 agents through persisted MySQL tables (via Django ORM) rather than "
        "fragile in-memory chains. Every run records an <b>AgentExecution</b> entry with agent name, task, status, model used, "
        "input/output references, estimated tokens, duration, and errors:",
        s_body,
    ))
    for line in [
        "1. BusinessProfile + approved KnowledgeFact entries → MarketResearchAgent → ICP (status=pending).",
        "2. Human approves ICP → ICP (status=approved) unlocks LeadDiscoveryAgent.",
        "3. LeadDiscoveryAgent → ingest_lead() (normalize, deduplicate, DNC check, deterministic LeadScore) → PipelineAccount.",
        "4. Campaign active → OutreachPersonalizationAgent drafts Email, manual LinkedIn task, or Phone script (v1, pending_approval).",
        "5. Human approves exact version → Approval(message_version=v) → CommunicationGuard.send_message() → SimulatedProvider.",
        "6. Simulated reply → ReplyIntelligenceAgent → process_inbound_reply() pauses contact; positive reply pauses entire account.",
        "7. Human books simulated meeting → Meeting record + PipelineAccount moves to meeting_booked.",
        "8. AnalyticsLearningAgent reads DB aggregations → LearningRecommendation (pending human approval).",
    ]:
        story.append(Paragraph(line, s_bullet))

    # Section 4
    story.append(Paragraph("4. Fail-Closed Safety Engine (CommunicationGuard)", s_h2))
    story.append(Paragraph(
        "All outbound attempts pass through <b>CommunicationGuard.send_message()</b> inside a "
        "<font name='Courier'>transaction.atomic()</font> block with <font name='Courier'>select_for_update()</font> "
        "locking on the Contact row to prevent concurrent bypasses. All 8 mandatory rules are enforced in code and covered "
        "by 20 automated tests (<b>20/20 passing</b>):",
        s_body,
    ))
    rules = [
        [Paragraph("Rule", s_cell_b), Paragraph("Enforcement Mechanism", s_cell_b)],
        [Paragraph("1. Approval First", s_cell_b), Paragraph("Requires status=approved AND an Approval record matching exact current_version. Editing bumps version and resets approval.", s_cell)],
        [Paragraph("2. One Touch / Day", s_cell_b), Paragraph("Checks CommunicationEvent(counts_as_touch=True) for (workspace, contact, simulated_date) across ALL channels.", s_cell)],
        [Paragraph("3. Stop on Reply", s_cell_b), Paragraph("Any reply sets contact.sequence_paused=True. Positive or meeting-request replies set company.is_paused_for_human=True.", s_cell)],
        [Paragraph("4. No Invention", s_cell_b), Paragraph("Validates cited KnowledgeFact codes and blocks unapproved prices ($), %, multipliers, compliance claims, guarantees, customer names &amp; integrations.", s_cell)],
        [Paragraph("5. Do Not Contact", s_cell_b), Paragraph("Blocks active SuppressionRecord entries (customer, competitor, unsubscribed, bounced, manual) by email or domain at every gate.", s_cell)],
        [Paragraph("6. Daily/Monthly Limits", s_cell_b), Paragraph("Enforces workspace daily, workspace monthly, and campaign daily limits against the centralized SimulationClock — even in automatic mode.", s_cell)],
        [Paragraph("7. Traceability", s_cell_b), Paragraph("Every Message and CommunicationEvent stores campaign, contact, channel, message_idea, pain_point, approval version, and outcome.", s_cell)],
        [Paragraph("8. Explainability", s_cell_b), Paragraph("Every allow/block decision returns a clear rule code and plain-English reason, and writes an immutable AuditLog entry.", s_cell)],
    ]
    t_rules = Table(rules, colWidths=[3.8 * cm, 13.6 * cm])
    t_rules.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_rules)

    # Section 5
    story.append(Paragraph("5. Data Model &amp; Deterministic Lead Scoring", s_h2))
    story.append(Paragraph(
        "The backend is organized into 12 Django apps using UUID primary keys, proper foreign keys, indexes, and unique "
        "constraints: <b>accounts</b>, <b>business</b>, <b>icp</b>, <b>leads</b>, <b>campaigns</b>, <b>communications</b>, "
        "<b>conversations</b>, <b>pipeline</b>, <b>agents</b>, <b>simulation</b>, <b>analytics</b>, and <b>audit</b>. "
        "MySQL 8.0 is the primary configured database (<font name='Courier'>docker-compose.yml</font>, "
        "<font name='Courier'>PyMySQL</font>), with an explicit <font name='Courier'>DB_ENGINE=sqlite</font> option "
        "for fast offline test execution.",
        s_body,
    ))
    story.append(Paragraph(
        "<b>Lead Score Rubric (100 points total):</b> Industry Fit (<b>25</b>) + Company Size Fit (<b>20</b>) + "
        "Job Title Relevance (<b>15</b>) + Pain Point Relevance (<b>20</b>) + Buying Signal Strength (<b>20</b>). "
        "Each factor stores its numeric score and a plain-English rationale shown directly on the Lead Detail screen.",
        s_body,
    ))

    # Section 6
    story.append(Paragraph("6. Replacing Stand-Ins with Real Providers", s_h2))
    story.append(Paragraph(
        "Every external dependency sits behind an abstract base class in "
        "<font name='Courier'>backend/apps/communications/providers.py</font>, allowing zero-rewrite swaps:",
        s_body,
    ))
    prov_rows = [
        [Paragraph("Interface", s_cell_b), Paragraph("Current Stand-In", s_cell_b), Paragraph("Production Replacement", s_cell_b)],
        [Paragraph("LeadProvider", s_cell), Paragraph("Curated fictional pool", s_cell), Paragraph("Apollo, Clay, or Clearbit REST API", s_cell)],
        [Paragraph("EmailProvider", s_cell), Paragraph("SimulatedEmailProvider", s_cell), Paragraph("AWS SES / SendGrid + inbound webhook", s_cell)],
        [Paragraph("LinkedInTaskProvider", s_cell), Paragraph("Manual task queue only", s_cell), Paragraph("Remains human-only (Slack/CRM export)", s_cell)],
        [Paragraph("PhoneProvider", s_cell), Paragraph("Simulated text call", s_cell), Paragraph("Twilio Voice / Amazon Connect + transcript webhook", s_cell)],
        [Paragraph("CRMProvider", s_cell), Paragraph("SimulatedCRMProvider", s_cell), Paragraph("HubSpot or Salesforce REST sync", s_cell)],
        [Paragraph("MeetingProvider", s_cell), Paragraph("Fictional slot generator", s_cell), Paragraph("Google Calendar / Microsoft Graph / Calendly API", s_cell)],
    ]
    t_prov = Table(prov_rows, colWidths=[4.2 * cm, 4.8 * cm, 8.4 * cm])
    t_prov.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t_prov)

    # Section 7
    story.append(Paragraph("7. AWS Deployment Plan (Future Production Architecture)", s_h2))
    story.append(Paragraph(
        "<i>Note: AWS deployment has not been performed for this local take-home submission. The architecture is designed to map cleanly to AWS:</i>",
        s_body,
    ))
    aws_items = [
        "<b>Frontend:</b> React/Vite static bundle hosted on <b>Amazon S3</b> behind <b>CloudFront</b> (HTTPS + global CDN).",
        "<b>API Backend:</b> Containerized Django/Gunicorn service on <b>Amazon ECS Fargate</b> (images stored in <b>Amazon ECR</b>).",
        "<b>Database:</b> <b>Amazon RDS for MySQL 8.0</b> (Multi-AZ in production with automated snapshots).",
        "<b>Async Jobs &amp; Cache:</b> <b>ElastiCache Redis</b> + <b>Amazon SQS</b> backing Celery workers for scheduled sequence ticks.",
        "<b>Secrets &amp; Monitoring:</b> <b>AWS Secrets Manager</b> for DB/JWT/LLM keys; <b>CloudWatch</b> logs and alarms on GUARD_BLOCKED spikes and 5xx rates.",
    ]
    for item in aws_items:
        story.append(Paragraph(f"•  {item}", s_bullet))

    # Section 8
    story.append(Paragraph("8. What Was Cut &amp; Honest Trade-Offs", s_h2))
    cuts = [
        "<b>Real Speech Calling:</b> Implemented as a clean text-based phone simulator to stay deterministic, fast, and low-cost.",
        "<b>Web Scraping:</b> Excluded intentionally so all demo data remains fictional, safe, and repeatable.",
        "<b>Second-Pass LLM Fact Judge:</b> The No-Invention guard uses cited KnowledgeFact code verification plus strict regex claim blocking instead of a second LLM call — faster, cheaper, and fail-closed.",
        "<b>Billing &amp; Enterprise SSO:</b> Deferred to prioritize the complete GTM loop, safety invariants, and explainable salesperson UI.",
        "<b>Local Runtime Verification:</b> All 20 safety tests and the Vite production build ran cleanly locally (offline SQLite option). Docker Desktop is not installed on the development machine, so <font name='Courier'>docker compose up --build</font> was authored and reviewed but not executed locally.",
    ]
    for c in cuts:
        story.append(Paragraph(f"•  {c}", s_bullet))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)


if __name__ == "__main__":
    build_pdf(r"d:\Desktop\Sales_Project\docs\DESIGN_NOTE.pdf")
    print("Generated docs/DESIGN_NOTE.pdf successfully.")
