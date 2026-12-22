# SalesPilot AI — Design Note

## 1. Purpose & Scope

SalesPilot AI implements a complete, end-to-end B2B go-to-market loop for a fictional software business, **HireFlow AI** (recruitment workflow automation). The design prioritizes **deterministic safety enforcement, clean explainability, and honest simulation** over fragile prompt-only rules or fake integrations.

All outreach is strictly simulated. No real person is ever contacted.

---

## 2. Architecture & Agent vs. Plain Code Decisions

A key engineering choice is deciding **what should be an LLM call** versus **what must be deterministic Python code**:

| Stage | Responsibility | Implementation | Rationale |
|---|---|---|---|
| 1. Market & ICP | Analyze product facts, propose ICP | `MarketResearchAgent` (LLM + structured JSON, deterministic fallback) | Benefits from synthesis across free-text facts |
| 2. Lead Discovery | Find fictional ICP-matched companies & contacts | `LeadDiscoveryAgent` behind `LeadProvider` interface | Reproducible, zero external scraping |
| 3. Capture & Score | Normalize, deduplicate, suppress, score (0–100) | Plain Python (`ingest_lead`, `score_lead`) | Must be 100% deterministic, repeatable, and explainable |
| 4. Personalization | Draft email, LinkedIn task, and phone script | `OutreachPersonalizationAgent` (LLM + `No-Invention` guard) | Benefits from tone & context adaptation |
| 5. Safety & Sending | Enforce all 8 rules before any send | Plain Python (`CommunicationGuard`, fail-closed) | Never trust prompts for compliance rules |
| 6. Reply Handling | Classify replies & trigger handoff | `ReplyIntelligenceAgent` + plain Python (`process_inbound_reply`) | LLM/classifier suggests intent; Python deterministically pauses contact/account |
| 7. Reporting & Learning | Aggregate metrics & suggest improvements | Plain Python SQL aggregations + `AnalyticsLearningAgent` | Zero hallucinated numbers; humans approve any ICP/messaging change |

---

## 3. Agent Handoffs

`SalesOrchestrator` coordinates the loop through persisted MySQL tables rather than opaque in-memory chains:

1. `BusinessProfile` + approved `KnowledgeFact` → `MarketResearchAgent` → `ICP (status=pending)`
2. Human approves ICP → `ICP (status=approved)`
3. `LeadDiscoveryAgent` → `ingest_lead()` (dedupe + DNC check + `LeadScore`) → `Lead` + `PipelineAccount`
4. Human starts campaign → `OutreachPersonalizationAgent` → `Message (v1, status=pending_approval)`
5. Human approves exact version → `Approval (message_version=v)` → `CommunicationGuard.send_message()` → `SimulatedProvider` → `CommunicationEvent`
6. Prospect replies (via Simulation Centre / Phone Simulator) → `ReplyIntelligenceAgent` → `process_inbound_reply()` pauses contact (and pauses entire account on positive intent)
7. Human books meeting → `Meeting` + `PipelineAccount (stage=meeting_booked)`
8. `AnalyticsLearningAgent` reads DB metrics → `LearningRecommendation (status=pending)` → Human approves or dismisses.

Every agent execution writes an `AgentExecution` row containing agent name, task, status, model used, input/output references, estimated tokens, duration, and any error.

---

## 4. Safety Engine (`CommunicationGuard`)

All 8 mandatory rules are enforced in code before any simulated send, inside a `transaction.atomic()` block with `SELECT ... FOR UPDATE` on the `Contact` row:

1. **Human Approval** — Messages must be `approved` with an `Approval` record matching the exact `current_version`. Editing a message increments `current_version` and resets status to `pending_approval`.
2. **One Touch Per Day** — Queries `CommunicationEvent` where `counts_as_touch=True` for `(workspace, contact, simulated_date)` across *all* channels.
3. **Stop on Reply** — Any reply sets `contact.sequence_paused=True`. Positive or meeting-request replies set `company.is_paused_for_human=True`, halting outreach to *other* contacts at that account too.
4. **No Invention** — Validates cited `KnowledgeFact` codes and blocks ungrounded dollar prices, percentage claims, multipliers, compliance claims, guarantees, customer name drops, and unapproved integrations.
5. **Do Not Contact** — Checks active `SuppressionRecord`s (customer, competitor, unsubscribed, bounced, manual) by email or domain at ingestion, approval, and sending.
6. **Daily & Monthly Limits** — Checks workspace daily, workspace monthly, and campaign daily touch counts against the centralized `SimulationClock`. Enforced even in automatic mode.
7. **Traceability** — Every `Message` and `CommunicationEvent` records campaign, contact, channel, `message_idea`, `pain_point`, approval version, outcome, and simulated date.
8. **Explainability** — Every allow/block decision returns a human-readable rule code and reason, and writes an immutable `AuditLog` entry.

LinkedIn automation is explicitly rejected by both `CommunicationGuard` and `SimulatedLinkedInTaskProvider.send_automated()`.

---

## 5. Replacing Stand-Ins with Real Providers

Each external service sits behind an abstract base class in `backend/apps/communications/providers.py`:

- **`LeadProvider`** → Swap simulated pool for Apollo, Clay, or Clearbit REST client.
- **`EmailProvider`** → Swap `SimulatedEmailProvider` for AWS SES / SendGrid + webhook endpoint feeding `process_inbound_reply()`.
- **`LinkedInTaskProvider`** → Remains human-only by design (exports tasks to Slack/CRM rather than automating LinkedIn).
- **`PhoneProvider`** → Swap text simulator for Twilio Voice / Connect with recording & transcription webhook.
- **`CRMProvider`** → Swap `SimulatedCRMProvider` for HubSpot or Salesforce REST sync.
- **`MeetingProvider`** → Swap fictional slots for Google Calendar / Microsoft Graph / Calendly API.

---

## 6. AWS Deployment Plan (Future Production Architecture)

*Note: AWS deployment has not been performed for this local take-home submission.*

- **Frontend:** Static Vite build hosted on **Amazon S3** behind **CloudFront** (HTTPS, CDN caching).
- **Backend API:** Containerized Django/Gunicorn service on **Amazon ECS Fargate** (image stored in **ECR**).
- **Database:** **Amazon RDS for MySQL 8.0** (Multi-AZ in production, automated backups).
- **Async Jobs & Caching:** **ElastiCache Redis** + **Amazon SQS** (backing Celery workers for scheduled sequence ticks and batch analytics).
- **Secrets & Config:** **AWS Secrets Manager** (DB credentials, JWT secret, LLM API keys).
- **Observability:** **Amazon CloudWatch** logs, metrics, and alarms on `GUARD_BLOCKED` spikes and API 5xx rates.

---

## 7. What We Cut & Why (Honest Trade-Offs)

- **Real Speech Phone Calls:** Implemented as a clean text-based phone conversation simulator to keep the submission fast, deterministic, and low-cost.
- **Automated Web Scraping:** Excluded so lead discovery stays 100% fictional, safe, and reproducible.
- **No-Invention Fact Verifier:** Uses pattern-based grounding + cited `KnowledgeFact` code validation rather than a second LLM-as-a-judge pass, minimizing latency and cost (and failing closed on risky claims).
- **Multi-Tenant Billing & SSO:** Excluded to focus engineering depth on the core GTM loop, safety invariants, and explainable salesperson UI.
- **Local Test DB Note:** While MySQL 8.0 is the primary configured database in `docker-compose.yml` and `settings.py`, offline unit tests can run with `DB_ENGINE=sqlite` when a local MySQL daemon isn't running.
