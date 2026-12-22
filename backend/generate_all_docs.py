"""
Generate polished PDF and Word (.docx) submission documents for SalesPilot AI
with live UI screenshots embedded directly from docs/images/.

Outputs:
  - docs/DESIGN_NOTE.pdf & docs/DESIGN_NOTE.docx
  - docs/ARCHITECTURE.pdf & docs/ARCHITECTURE.docx
  - docs/COST_NOTE.pdf & docs/COST_NOTE.docx
  - docs/TEST_RESULTS.pdf & docs/TEST_RESULTS.docx
"""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Inches, Pt, RGBColor
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

DOCS_DIR = Path(r"d:\Desktop\Sales_Project\docs")
IMG_DIR = DOCS_DIR / "images"

IMG_DASHBOARD = IMG_DIR / "executive_dashboard.png"
IMG_APPROVALS = IMG_DIR / "approval_queue.png"
IMG_EMAIL = IMG_DIR / "email_simulator.png"
IMG_INBOX = IMG_DIR / "unified_inbox.png"

NAVY = colors.HexColor("#0B1220")
BLUE = colors.HexColor("#2563EB")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
LIGHT_BG = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
SUCCESS_BG = colors.HexColor("#ECFDF5")
SUCCESS = colors.HexColor("#065F46")

RGB_NAVY = RGBColor(11, 18, 32)
RGB_BLUE = RGBColor(37, 99, 235)
RGB_SLATE = RGBColor(51, 65, 85)
RGB_MUTED = RGBColor(100, 116, 139)


def make_footer(label: str):
    def _footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.5)
        canvas.line(1.6 * cm, 1.2 * cm, A4[0] - 1.6 * cm, 1.2 * cm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(1.6 * cm, 0.78 * cm, f"SalesPilot AI — {label} (HireFlow AI Fictional Demo Workspace)")
        canvas.drawRightString(A4[0] - 1.6 * cm, 0.78 * cm, f"Page {doc.page}")
        canvas.restoreState()
    return _footer


def rl_styles():
    base = getSampleStyleSheet()
    return {
        "eyebrow": ParagraphStyle("Eyebrow", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=BLUE, spaceAfter=3),
        "title": ParagraphStyle("Title", parent=base["Title"], fontName="Helvetica-Bold", fontSize=20, textColor=NAVY, alignment=0, spaceAfter=3, leading=24),
        "sub": ParagraphStyle("Sub", parent=base["Normal"], fontName="Helvetica", fontSize=9.5, textColor=MUTED, spaceAfter=8),
        "h2": ParagraphStyle("H2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, textColor=NAVY, spaceBefore=10, spaceAfter=4),
        "body": ParagraphStyle("Body", parent=base["Normal"], fontName="Helvetica", fontSize=9, textColor=SLATE, leading=13, spaceAfter=5),
        "bullet": ParagraphStyle("Bullet", parent=base["Normal"], fontName="Helvetica", fontSize=8.8, textColor=SLATE, leading=12.5, leftIndent=12, spaceAfter=2.5),
        "caption": ParagraphStyle("Caption", parent=base["Normal"], fontName="Helvetica-Oblique", fontSize=8, textColor=MUTED, alignment=1, spaceBefore=2, spaceAfter=8),
        "cell": ParagraphStyle("Cell", parent=base["Normal"], fontName="Helvetica", fontSize=8, textColor=SLATE, leading=10.5),
        "cell_b": ParagraphStyle("CellB", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=NAVY, leading=10.5),
        "cell_ok": ParagraphStyle("CellOK", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=SUCCESS, leading=10.5),
    }


def rl_image(path: Path, max_width_cm: float = 17.2, max_height_cm: float = 9.0):
    with PILImage.open(path) as im:
        w, h = im.size
    ratio = h / float(w)
    width = max_width_cm * cm
    height = width * ratio
    if height > max_height_cm * cm:
        height = max_height_cm * cm
        width = height / ratio
    img = RLImage(str(path), width=width, height=height)
    img.hAlign = "CENTER"
    return img


def rl_table(rows, col_widths):
    t = Table(rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def build_pdf_doc(filename: str, title: str, subtitle: str, footer_label: str, sections: list):
    s = rl_styles()
    out = DOCS_DIR / filename
    doc = SimpleDocTemplate(
        str(out), pagesize=A4,
        leftMargin=1.6 * cm, rightMargin=1.6 * cm,
        topMargin=1.4 * cm, bottomMargin=1.6 * cm,
        title=f"SalesPilot AI — {title}", author="Abdul Razak",
    )
    story = [
        Paragraph("SALESPILOT AI  ·  TECHNICAL TAKE-HOME SUBMISSION  ·  DECEMBER 2026", s["eyebrow"]),
        Paragraph(title, s["title"]),
        Paragraph(subtitle, s["sub"]),
        HRFlowable(width="100%", thickness=1.5, color=BLUE, spaceAfter=8),
    ]
    for kind, payload in sections:
        if kind == "h2":
            story.append(Paragraph(payload, s["h2"]))
        elif kind == "p":
            story.append(Paragraph(payload, s["body"]))
        elif kind == "callout":
            ct = Table(
                [[Paragraph(payload, ParagraphStyle("Callout", parent=s["body"], textColor=SUCCESS, spaceAfter=0))]],
                colWidths=[doc.width],
            )
            ct.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), SUCCESS_BG),
                ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#A7F3D0")),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.append(ct)
            story.append(Spacer(1, 4))
        elif kind == "bullets":
            for b in payload:
                story.append(Paragraph(f"•  {b}", s["bullet"]))
        elif kind == "table":
            headers, data, widths_cm = payload
            rows = [[Paragraph(h, s["cell_b"]) for h in headers]]
            for r in data:
                row_cells = []
                for idx, val in enumerate(r):
                    st = s["cell_ok"] if val == "PASS" else (s["cell_b"] if idx == 0 else s["cell"])
                    row_cells.append(Paragraph(val, st))
                rows.append(row_cells)
            story.append(rl_table(rows, [w * cm for w in widths_cm]))
            story.append(Spacer(1, 4))
        elif kind == "image":
            img_path, caption, max_h = payload
            story.append(Spacer(1, 4))
            story.append(rl_image(img_path, max_width_cm=17.4, max_height_cm=max_h))
            story.append(Paragraph(caption, s["caption"]))
        elif kind == "code":
            ct = Table(
                [[Paragraph(payload.replace("\n", "<br/>").replace(" ", "&nbsp;"), ParagraphStyle("Code", fontName="Courier", fontSize=7.4, leading=10, textColor=NAVY))]],
                colWidths=[doc.width],
            )
            ct.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.append(ct)
            story.append(Spacer(1, 4))

    doc.build(story, onFirstPage=make_footer(footer_label), onLaterPages=make_footer(footer_label))
    return out


def build_docx_doc(filename: str, title: str, subtitle: str, sections: list):
    out = DOCS_DIR / filename
    doc = Document()
    for section in doc.sections:
        section.top_margin = Cm(1.5)
        section.bottom_margin = Cm(1.5)
        section.left_margin = Cm(1.8)
        section.right_margin = Cm(1.8)

    eyebrow = doc.add_paragraph()
    er = eyebrow.add_run("SALESPILOT AI  ·  TECHNICAL TAKE-HOME SUBMISSION  ·  DECEMBER 2026")
    er.bold = True
    er.font.size = Pt(8)
    er.font.color.rgb = RGB_BLUE

    hp = doc.add_paragraph()
    hr = hp.add_run(title)
    hr.bold = True
    hr.font.size = Pt(22)
    hr.font.color.rgb = RGB_NAVY

    sp = doc.add_paragraph()
    sr = sp.add_run(subtitle)
    sr.font.size = Pt(10)
    sr.font.color.rgb = RGB_MUTED

    def clean_html(txt: str) -> str:
        return (
            txt.replace("<b>", "").replace("</b>", "")
            .replace("<i>", "").replace("</i>", "")
            .replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        )

    for kind, payload in sections:
        if kind == "h2":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(clean_html(payload))
            r.bold = True
            r.font.size = Pt(13)
            r.font.color.rgb = RGB_NAVY
        elif kind in ("p", "callout"):
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(5)
            r = p.add_run(clean_html(payload))
            r.font.size = Pt(9.5)
            r.font.color.rgb = RGB_SLATE
            if kind == "callout":
                r.bold = True
        elif kind == "bullets":
            for b in payload:
                p = doc.add_paragraph(clean_html(b), style="List Bullet")
                p.paragraph_format.space_after = Pt(2)
                for run in p.runs:
                    run.font.size = Pt(9.5)
                    run.font.color.rgb = RGB_SLATE
        elif kind == "table":
            headers, data, _ = payload
            table = doc.add_table(rows=1 + len(data), cols=len(headers))
            table.style = "Table Grid"
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            for i, h in enumerate(headers):
                cell = table.rows[0].cells[i]
                cell.text = clean_html(h)
                for r in cell.paragraphs[0].runs:
                    r.bold = True
                    r.font.size = Pt(8.5)
            for ri, row in enumerate(data, start=1):
                for ci, val in enumerate(row):
                    cell = table.rows[ri].cells[ci]
                    cell.text = clean_html(val)
                    for r in cell.paragraphs[0].runs:
                        r.font.size = Pt(8.5)
                        if val == "PASS":
                            r.bold = True
                            r.font.color.rgb = RGBColor(6, 95, 70)
            doc.add_paragraph()
        elif kind == "code":
            p = doc.add_paragraph()
            r = p.add_run(payload)
            r.font.name = "Courier New"
            r.font.size = Pt(8)
        elif kind == "image":
            img_path, caption, _ = payload
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run().add_picture(str(img_path), width=Inches(6.5))
            cp = doc.add_paragraph()
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cr = cp.add_run(caption)
            cr.italic = True
            cr.font.size = Pt(8.5)
            cr.font.color.rgb = RGB_MUTED

    doc.save(str(out))
    return out


# ==============================================================================
# CONTENT DEFINITIONS
# ==============================================================================

DESIGN_NOTE_SECTIONS = [
    ("h2", "1. Purpose, Scope & Safety Posture"),
    ("p", "SalesPilot AI implements a complete B2B go-to-market loop for a fictional recruitment workflow automation product, <b>HireFlow AI</b>. Every stage runs end-to-end: market research and ICP approval, fictional lead discovery, unified intake and deterministic scoring, personalized multi-channel drafting, human-in-the-loop approval, reply classification with account-level handoff, simulated meeting booking, and closed-loop learning."),
    ("callout", "Zero Real Outreach Guarantee: All companies, contacts, emails, LinkedIn tasks, phone calls, and meetings are simulated behind clean Python provider interfaces. LinkedIn connection requests and DMs are manual human tasks only."),
    ("image", (IMG_DASHBOARD, "Figure 1: Live Executive Overview Dashboard showing database-driven funnel, channel performance, and audit logs.", 8.2)),
    ("h2", "2. Architecture: Agents vs. Plain Code"),
    ("p", "Creative synthesis is delegated to LLM agents while compliance, math, and state transitions are enforced in deterministic Python code."),
    ("table", (
        ["Stage", "Component", "Mode", "Reasoning"],
        [
            ["Market & ICP", "MarketResearchAgent", "LLM + JSON", "Synthesizes approved product facts into structured ICP."],
            ["Lead Discovery", "LeadDiscoveryAgent", "Provider Adapter", "Reproducible fictional pool; zero web scraping."],
            ["Capture & Score", "ingest_lead / score_lead", "Plain Python", "100% deterministic dedupe, DNC check & 0–100 rubric."],
            ["Outreach Drafts", "OutreachPersonalizationAgent", "LLM + Guard", "Tailors copy to context using approved facts only."],
            ["Safety & Sending", "CommunicationGuard", "Plain Python", "Fail-closed enforcement of all 8 rules + row locks."],
            ["Reply Handling", "ReplyIntelligenceAgent + handler", "LLM + Python", "Classifies intent; code pauses contact & account."],
            ["Report & Learn", "AnalyticsLearningAgent", "SQL + Agent", "Real DB metrics; human approves any ICP/msg change."],
        ],
        [2.7, 4.7, 2.5, 7.5],
    )),
    ("h2", "3. Fail-Closed Safety Engine (CommunicationGuard)"),
    ("table", (
        ["Rule", "Code Enforcement"],
        [
            ["1. Approval First", "Requires status=approved AND Approval matching exact current_version. Editing resets approval."],
            ["2. One Touch / Day", "Checks CommunicationEvent(counts_as_touch=True) per (workspace, contact, simulated_date) across ALL channels."],
            ["3. Stop on Reply", "Any reply pauses contact sequence. Positive/meeting reply pauses the ENTIRE account for human handoff."],
            ["4. No Invention", "Validates cited KnowledgeFact codes; blocks unapproved prices, %, multipliers, compliance & customer claims."],
            ["5. Do Not Contact", "Blocks active SuppressionRecord entries (customer, competitor, unsubscribed, bounced, manual) at every gate."],
            ["6. Limits", "Workspace daily, monthly & campaign daily limits enforced against SimulationClock even in automatic mode."],
            ["7. Traceability", "Every send stores campaign, contact, channel, message_idea, pain_point, approval version & outcome."],
            ["8. Explainability", "Returns clear rule code + plain-English reason and writes immutable AuditLog entry."],
        ],
        [3.8, 13.6],
    )),
    ("image", (IMG_APPROVALS, "Figure 2: Outreach Approval Queue showing versioned human approvals, manual LinkedIn tasks, and live [DO_NOT_CONTACT] block.", 8.2)),
    ("h2", "4. AWS Deployment Plan & Honest Cuts"),
    ("bullets", [
        "<b>Future AWS Architecture (not yet deployed):</b> React/Vite on S3 + CloudFront, Django API on ECS Fargate (ECR), MySQL 8.0 on RDS, Redis/SQS + Celery, Secrets Manager, and CloudWatch alarms.",
        "<b>Honest Trade-Offs:</b> Text-based phone simulation instead of real speech, no web scraping, pattern + fact-code grounding instead of second-pass LLM judge, and Docker Desktop not installed on the local dev PC (offline SQLite option verified alongside MySQL config).",
    ]),
]

ARCHITECTURE_SECTIONS = [
    ("h2", "1. High-Level System Architecture"),
    ("p", "SalesPilot AI follows a clean decoupled architecture: a React 18 SPA (Vite + Axios + Recharts) communicates over JWT-authenticated REST APIs with a modular Django backend (12 apps), backed by MySQL 8.0, Redis/Celery for async tasks, and a fail-closed safety guard wrapping all simulated providers."),
    ("code", (
        "React 18 SaaS Frontend (Vite + Recharts + Axios)\n"
        "              │  REST API (JWT Bearer)\n"
        "              ▼\n"
        "Django REST API (SimpleJWT + drf-spectacular /api/docs/)\n"
        "   ├──► SalesOrchestrator (6 AI Agents + AgentExecution Log)\n"
        "   ├──► CommunicationGuard (8 Rules, Fail-Closed, SELECT FOR UPDATE)\n"
        "   │         └──► Simulated Providers (Email / LinkedIn / Phone / CRM / Meeting)\n"
        "   └──► MySQL 8.0 Database  ◄──  Celery Worker + Redis"
    )),
    ("h2", "2. Core Django Applications (backend/apps/)"),
    ("table", (
        ["Django App", "Primary Models & Responsibility"],
        [
            ["accounts", "Custom User (UUID, RBAC), Workspace, WorkspaceSettings, JWT auth, team management"],
            ["business", "BusinessProfile, KnowledgeSource, KnowledgeFact (No-Invention source of truth)"],
            ["icp", "ICP, ICPVersion (versioned approval workflow)"],
            ["leads", "Company, Contact, BuyingSignal, Lead, LeadScore, SuppressionRecord, ingest_lead, score_lead"],
            ["campaigns", "Campaign, CampaignLead, OutreachSequence, SequenceStep, Message, MessageVersion, Approval"],
            ["communications", "Provider ABCs + safe simulated adapters, CommunicationEvent, CommunicationGuard"],
            ["conversations", "Conversation, Reply, process_inbound_reply (stop-on-reply & human handoff)"],
            ["pipeline", "PipelineAccount (12 Kanban stages), Meeting (fictional slot booking)"],
            ["agents", "LLMClient (Gemini Interactions API / OpenAI / fallback), 6 agents, SalesOrchestrator"],
            ["simulation", "SimulationClock (centralized time), SimulationEvent, +1/+3/+7/+30d & demo reset"],
            ["analytics", "Database-driven KPI & chart aggregations, CampaignMetrics, LearningRecommendation"],
            ["audit", "AuditLog, log_audit (immutable trail of approvals, sends & blocks)"],
        ],
        [3.6, 13.8],
    )),
    ("image", (IMG_EMAIL, "Figure 1: Email Simulator displaying live simulated sends, opens, AI-classified replies, and DNC blocks.", 7.8)),
    ("h2", "3. Provider Interfaces & Replaceability"),
    ("table", (
        ["Interface", "Simulated Stand-In", "Production Swap"],
        [
            ["LeadProvider", "Fictional discovery pool", "Apollo / Clay / Clearbit API"],
            ["EmailProvider", "SimulatedEmailProvider", "AWS SES / SendGrid + webhook"],
            ["LinkedInTaskProvider", "Manual human task queue", "Human-only (Slack/CRM task export)"],
            ["PhoneProvider", "Simulated text call", "Twilio Voice / Amazon Connect"],
            ["CRMProvider", "SimulatedCRMProvider", "HubSpot / Salesforce REST API"],
            ["MeetingProvider", "Fictional slot generator", "Google Calendar / Calendly API"],
        ],
        [4.2, 4.9, 8.3],
    )),
    ("image", (IMG_INBOX, "Figure 2: Unified Inbox showing AI-classified replies, recommended actions, and human handoff thread.", 7.8)),
]

COST_NOTE_SECTIONS = [
    ("h2", "1. Model Configuration"),
    ("bullets", [
        "<b>Default (Gemini Interactions API):</b> gemini-4-hydrogen via POST /v1beta/interactions (x-goog-api-key header).",
        "<b>Alternative (OpenAI):</b> gpt-4o-mini via Chat Completions JSON mode.",
        "<b>Resilient Fallback:</b> When no API key is set or the upstream endpoint returns 503/error, agents transparently fall back to deterministic local logic and record model_used='deterministic-fallback' in AgentExecution.",
    ]),
    ("h2", "2. Estimated Token Usage & Cost per Full Run (HireFlow AI)"),
    ("p", "Assumes 1 Market Research run, 10 personalized outreach drafts, and 5 reply classifications. Lead discovery, scoring, deduplication, suppression, safety checks, and analytics use <b>0 LLM tokens</b> (plain Python)."),
    ("table", (
        ["Agent / Step", "Calls", "Est. Input Tokens", "Est. Output Tokens", "Est. Cost (Gemini)*", "Est. Cost (gpt-4o-mini)*"],
        [
            ["MarketResearchAgent", "1", "~600", "~350", "~$0.0002", "~$0.0003"],
            ["LeadDiscoveryAgent", "1", "0 (Python)", "0", "$0.0000", "$0.0000"],
            ["LeadScoringAgent", "1", "0 (Python)", "0", "$0.0000", "$0.0000"],
            ["OutreachPersonalizationAgent", "10", "~3,500", "~2,200", "~$0.0012", "~$0.0018"],
            ["ReplyIntelligenceAgent", "5", "~1,200", "~600", "~$0.0004", "~$0.0005"],
            ["AnalyticsLearningAgent", "1", "0 (SQL)", "0", "$0.0000", "$0.0000"],
            ["TOTAL PER FULL RUN", "19", "~5,300", "~3,150", "~$0.0018", "~$0.0026"],
        ],
        [4.9, 1.3, 2.7, 2.8, 2.8, 2.9],
    )),
    ("p", "<i>*Illustrative estimates based on typical low-cost tier pricing (~$0.10–$0.15 / 1M input tokens, ~$0.40–$0.60 / 1M output tokens). Actual billing depends on provider rates and prompt length.</i>"),
    ("h2", "3. Cost-Control Engineering"),
    ("bullets", [
        "All deterministic logic (scoring, dedupe, suppression, daily/monthly limits, SQL analytics) runs with zero API cost.",
        "Compact structured JSON prompts minimize output token spend and parsing overhead.",
        "Workspace daily and monthly send limits bound both outreach generation and simulated execution volume.",
        "Local automated testing (20/20 safety suite) uses deterministic fallback ($0.00 actual spend).",
    ]),
    ("image", (IMG_DASHBOARD, "Figure 1: Live Executive Overview tracking touches, open/reply rates, and guard blocks from real DB data.", 7.8)),
]

TEST_RESULTS_SECTIONS = [
    ("h2", "1. Test Execution Summary"),
    ("callout", "RESULT:  20 / 20 Mandatory Safety Rule Tests PASSED  (0 failed, 0 errors  ·  Ran in 15.991s  ·  System check identified no issues)"),
    ("p", "Command executed: <font name='Courier'>DB_ENGINE=sqlite python manage.py test tests.test_safety_rules --verbosity=2</font> (raw output saved in <b>docs/TEST_RESULTS.txt</b>)."),
    ("h2", "2. Detailed Test Matrix"),
    ("table", (
        ["#", "Test Case", "Mandatory Rule Verified", "Result"],
        [
            ["1", "test_01_unapproved_message_blocked", "Approval First", "PASS"],
            ["2", "test_02_edited_message_requires_reapproval", "Version-Bound Approval", "PASS"],
            ["3", "test_03_one_email_per_contact_per_day", "One Touch Per Day", "PASS"],
            ["4", "test_04_cross_channel_daily_touch_blocked", "Cross-Channel Daily Limit", "PASS"],
            ["5", "test_05_reply_stops_sequence", "Stop on Reply", "PASS"],
            ["6", "test_06_positive_reply_triggers_human_handoff", "Human Handoff on Positive", "PASS"],
            ["7", "test_07_unsupported_claim_blocked", "No Invention", "PASS"],
            ["8", "test_08_existing_customer_blocked", "Do Not Contact (Customer)", "PASS"],
            ["9", "test_09_competitor_blocked", "Do Not Contact (Competitor)", "PASS"],
            ["10", "test_10_unsubscribed_contact_blocked", "Do Not Contact (Unsubscribed)", "PASS"],
            ["11", "test_11_bounced_contact_blocked", "Do Not Contact (Bounced)", "PASS"],
            ["12", "test_12_daily_limit_enforced", "Daily Send Limit", "PASS"],
            ["13", "test_13_monthly_limit_enforced", "Monthly Send Limit", "PASS"],
            ["14", "test_14_batch_approval_validates_every_message", "Batch Approval Validation", "PASS"],
            ["15", "test_15_linkedin_automation_rejected", "Manual LinkedIn Only", "PASS"],
            ["16", "test_16_simulation_clock_advances", "Centralized Simulated Clock", "PASS"],
            ["17", "test_17_duplicate_leads_detected", "Unified Intake Deduplication", "PASS"],
            ["18", "test_18_communication_audit_recorded", "Traceability & Audit Trail", "PASS"],
            ["19", "test_19_concurrent_style_double_send_blocked", "Atomic Double-Send Protection", "PASS"],
            ["20", "test_20_account_level_outreach_stops_after_positive_reply", "Account-Level Stop on Positive", "PASS"],
        ],
        [0.9, 8.7, 5.8, 2.0],
    )),
    ("image", (IMG_APPROVALS, "Figure 1: Live UI proof — unsubscribed contact sam.optout@cloudpeak.example blocked with [DO_NOT_CONTACT] in Approval Queue.", 7.8)),
]


def main():
    docs = [
        ("DESIGN_NOTE", "Design Note", "Architecture, Safety Guardrails, Provider Strategy & Trade-Offs", DESIGN_NOTE_SECTIONS),
        ("ARCHITECTURE", "System Architecture", "Components, Django Apps, Provider Interfaces & Data Flow", ARCHITECTURE_SECTIONS),
        ("COST_NOTE", "Cost Note", "AI Models, Estimated Token Usage & Cost-Control Design", COST_NOTE_SECTIONS),
        ("TEST_RESULTS", "Mandatory Safety Test Results", "Automated Verification Report — 20 / 20 Rules Passing", TEST_RESULTS_SECTIONS),
    ]
    for base, title, subtitle, sections in docs:
        pdf_path = build_pdf_doc(f"{base}.pdf", title, subtitle, title, sections)
        docx_path = build_docx_doc(f"{base}.docx", title, subtitle, sections)
        print(f"Created {pdf_path.name} ({pdf_path.stat().st_size:,} bytes) & {docx_path.name} ({docx_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
