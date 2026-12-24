# SalesPilot AI — Round 2 Technical Note

**Candidate:** Shaik Abdul Razak  
**Repository:** https://github.com/AbdulRazak5764/SalesPilot-AI/tree/round-2  
**Branch:** `round-2` (`main` preserved untouched)  
**Target Stack:** Django + DRF + Django Templates · MySQL 8.0 · Celery + Redis 7 · Docker Compose

---

## 1. Executive Summary

SalesPilot AI Round 2 upgrades our multi-agent B2B go-to-market platform into a **self-serve, enterprise-grade, safety-first SaaS application** built for **The Infinitra** technical evaluation. Every new company registers its own account, verifies its email via signed 24-hour tokens, launches a **strictly isolated MySQL workspace**, completes a **persistent 7-step setup wizard**, runs **live public web research with prompt-injection defense**, qualifies leads with a **deterministic 0–100 explainable rubric**, approves personalized AI drafts, and dispatches messages strictly through **allowlisted sandbox providers** — protected end-to-end by **9 code-enforced safety rules**.

- **Zero real-prospect outreach guaranteed:** `OUTBOUND_MODE=sandbox` is hard-enforced in backend code with fail-closed test-recipient allowlists inside every real adapter.
- **62 / 62 automated tests passing** (`20` Round 1 safety + `18` Round 2 integrations/Rule 9 + `7` Auth & 20-route UI + `17` security/RBAC/LLM/opt-out regression tests).
- **One-command Docker deployment:** `docker compose up --build -d` launches Django, Celery, Redis, MySQL 8.0, and the complete Enterprise UI at `http://localhost:8000/`.

---

## 2. Key Round 2 Capabilities

| Area | Implementation | Key Engineering Strength |
| :--- | :--- | :--- |
| **Live LLM Integration** | `backend/apps/agents/llm_client.py` | Gemini Interactions API (`gemini-3.5-flash-lite`) & OpenAI (`gpt-4o-mini`) with `steps[]` parsing, JSON fence stripping, required-key validation, bounded retries with exponential backoff, `LLM_USAGE` token/cost logging, and safe deterministic fallback. |
| **Real Web Research** | `backend/apps/leads/web_research.py` | Live **Tavily**, **SerpAPI**, and **DuckDuckGo** integration returning real source URLs, timestamps, and structured summaries. Treats all web content as untrusted data and neutralizes indirect prompt-injection patterns before any LLM call. |
| **Email Sandbox** | `MailtrapEmailSandboxProvider` | Real SMTP sandbox (`sandbox.smtp.mailtrap.io:2525`) with Rule 9 validation *before* opening any connection, idempotency keys, timeout handling, and provider message ID logging. |
| **WhatsApp Sandbox** | `TwilioWhatsAppSandboxProvider` | Real Twilio WhatsApp Sandbox API using E.164 normalization, `TWILIO_CONTENT_SID` templates, Rule 9 validation *before* HTTP dispatch, and SID audit logging. |
| **Rule 9 Guard** | `backend/apps/communications/recipient_guard.py` | Forbids production mode (`PRODUCTION_MODE_FORBIDDEN`), fails closed on empty allowlists (`ALLOWLIST_EMPTY`), and blocks unauthorized emails/phones across APIs, UI, Celery tasks, and retries. |
| **Account & Tenant Isolation** | `apps/accounts/` + `apps/web/` | Full SaaS flow (`/ → /register/ → /verify-email/ → /workspace/create/ → /onboarding/ → /dashboard/`). New accounts never join existing workspaces; `OWNER`-only RBAC protects business profile, approved facts, settings, limits, and team roles. |
| **Enterprise Web UI** | Pure Django Templates + Vanilla JS | 20 database-backed pages (zero Node.js required for the primary UI) with dark mode, Chart.js analytics, CSV lead import (including `phone` and `pain_point`), Guided Journey, Approval Queue, Simulators, Unified Inbox, and Governance. |
| **Opt-Out & Safety Resilience** | `apps/agents/services.py` | Explicit opt-out phrases always trigger Do Not Contact regardless of LLM label casing/variants (`Unsubscribe`, `opt_out`), missing `confidence` defaults safely, and MySQL strict-mode lengths are safely bounded before insert. |

---

## 3. Live Sandbox & Automated Verification Scorecard

| Verification Check | Provider / Module | Verified Result | Highlights |
| :--- | :--- | :--- | :--- |
| **Live LLM Structured JSON** | `gemini:gemini-3.5-flash-lite` | **`is_live_llm=True`** | Parsed live JSON from `steps[]`; measured `19` in / `9` out (`28` tokens), **`$0.000028`** at `$0.30 / $2.50` per 1M (`total_thought_tokens` included). |
| **Live Web Research** | Tavily (`WEB_SEARCH_PROVIDER=tavily`) | **5 Real Sources** | Live public URLs fetched for real companies (Stripe, Infosys, Wipro) with prompt-injection screening active. |
| **Approved Test Email** | Mailtrap SMTP Sandbox | **Delivered to Sandbox** | Delivered to `sandbox.smtp.mailtrap.io:2525` (`ID: mailtrap-smtp-verify-r`). |
| **Unauthorized Email** | `RecipientSafetyGuard` (Rule 9) | **Blocked (`blocked_rule_9`)** | `real.prospect@bigcorp.com` rejected before opening any SMTP socket. |
| **Approved Test Phone** | Twilio WhatsApp Sandbox | **API Accepted (`queued`)** | Accepted by Twilio API (`SID: MM5bf4f430735b0d7b0fa910fa3a157e91`) using `TWILIO_CONTENT_SID`. |
| **Unauthorized Phone** | `RecipientSafetyGuard` (Rule 9) | **Blocked (`blocked_rule_9`)** | `+919999999999` rejected before any HTTP call. |
| **Automated Test Suite** | Django `TestCase` (SQLite) | **62 / 62 Passed** | `0` failures, `0` errors covering all 9 safety rules, RBAC, tenant isolation, LLM parsing, opt-outs, and 20 UI routes. |
| **Production Safety** | Rule 9 Code Enforcement | **Fail-Closed Active** | Production sending is permanently disabled in code; empty allowlists block every send. |

---

## 4. Performance & Cost Profile

| Metric | Value | Measurement Basis |
| :--- | :--- | :--- |
| Deterministic lead scoring (20 leads) | `475.54 ms` | Measured (`backend/benchmark_round2.py`) |
| Prompt-injection sanitizer (per snippet) | `2.60 ms` | Measured (`backend/benchmark_round2.py`) |
| Automated unit test suite (offline) | `$0.00` | Measured (mocked providers) |
| Live Gemini test call (`19` in / `9` out) | `$0.000028` | Measured (`LLM_USAGE` log, `$0.30 / $2.50` per 1M) |
| Estimated full run (`gemini-3.5-flash-lite`) | `~$0.0095` | Estimated (~5.3k in / 3.15k out tokens) |
| Mailtrap Email Sandbox | `$0.00` | Free sandbox tier |
| Twilio WhatsApp Sandbox (per message) | `~$0.005` | Published Twilio sandbox rate |

Every live model call emits a structured `LLM_USAGE` log line so operators can audit exact token usage and cost directly via `docker compose logs backend | Select-String "LLM_USAGE"`.

---

## 5. Architecture & End-to-End Flow

```
Register & Verify Email → Isolated Workspace → 7-Step Setup Wizard (Backend Gate)
    → Tavily Web Research (Prompt-Injection Sanitized) → MarketResearchAgent (Gemini)
    → Human ICP Approval → CSV Lead Import / Explainable 0–100 Scoring (84–99 Qualified)
    → Personalized AI Drafts → Version-Bound Approval Queue → Rule 9 RecipientSafetyGuard
    → Mailtrap Email Sandbox / Twilio WhatsApp Sandbox → Reply Classifier & Opt-Out DNC
    → Simulated Meeting Booking & Immutable Audit Log
```

- **9 Code-Enforced Rules:** (1) Approval First, (2) One Touch Per Day (`SELECT ... FOR UPDATE`), (3) Stop on Reply & Positive Account Handoff, (4) No Invention (`KnowledgeFact` grounding), (5) Do Not Contact, (6) Daily & Monthly Limits, (7) Full Traceability, (8) Plain-English Explainability, and (9) Strict Test-Recipient Allowlist (`RecipientSafetyGuard`).
- **Role-Based Access Control:** `OWNER` manages workspace strategy, facts, limits, and team; `REP` works safely inside approved guardrails without privilege escalation.

---

## 6. Intentional Design Scope & Next Enhancements

To keep Round 2 clean, auditable, and strictly zero-risk for real prospects:

- **Safe Stand-Ins & Manual Channels:** LinkedIn remains a guided manual task queue; phone calls, CRM updates, and meeting booking use clean simulated adapters ready to swap for live providers in production.
- **Controlled Demo Inputs:** Built-in discovery seeds repeatable sample companies while Tavily runs live web research on any public company added in `/research/`; `SimulationClock` lets reviewers test multi-day sequences in seconds.
- **Twilio & Sandbox Boundaries:** Twilio `queued` confirms API acceptance prior to handset receipt; production sending stays disabled by design.
- **Natural Next Phase:** Adding signed inbound webhooks (email & Twilio status callbacks), persisting `LLM_USAGE` directly into `AgentExecution` cost columns, and extending Guided Journey from workspace-level milestones to per-account timelines.
