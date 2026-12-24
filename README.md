<div align="center">

# SalesPilot AI

### Autonomous Multi-Agent B2B Sales Intelligence & Automation Platform

**Round 2 · Real AI · Real Web Research · Real Email & WhatsApp Sandboxes · Rule 9 Safe**

![Django](https://img.shields.io/badge/Backend-Django%20%2B%20DRF%20%2B%20Templates-0B1220?style=for-the-badge&logo=django&logoColor=white)
![MySQL](https://img.shields.io/badge/Database-MySQL%208.0-00758F?style=for-the-badge&logo=mysql&logoColor=white)
![Celery](https://img.shields.io/badge/Async-Celery%20%2B%20Redis%207-DC382D?style=for-the-badge&logo=redis&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-62%2F62%20Passing-16A34A?style=for-the-badge)

</div>

---

SalesPilot AI is an enterprise-grade, account-based B2B sales automation platform built for **The Infinitra** technical evaluation. New companies register their own account, verify their email, launch an **isolated workspace**, complete the **7-step setup wizard**, research real public companies with **prompt-injection defense**, qualify leads deterministically, review human-approval queues, and send safely via **Mailtrap Email Sandbox** and **Twilio WhatsApp Sandbox** — all protected by **9 code-enforced safety rules**.

> **Zero Real-Prospect Outreach:** `OUTBOUND_MODE=sandbox` is strictly enforced in backend code. Real providers send **only** to allowlisted test recipients (`ALLOWED_TEST_EMAILS` / `ALLOWED_TEST_PHONE_NUMBERS`). LinkedIn stays strictly manual-only.

---

## Round 2 Live Screenshots (Django Templates + Vanilla JS + MySQL)

### Enterprise SaaS Landing Page
Infinitra-aligned branding, clear value proposition, dark mode support, and self-serve account onboarding.

![SalesPilot AI Landing Page](docs/images/r2_landing_page.jpg)

### Account Onboarding: Create Account, Sign In & 7-Step Setup Wizard

| Create Free Account | Split-Screen Sign In |
| :---: | :---: |
| ![Create Account](docs/images/r2_register_page.jpg) | ![Split-Screen Sign In](docs/images/r2_signin_page.png) |

![7-Step Setup Wizard](docs/images/r2_setup_wizard.png)

### Real Web Research, ICP Approval & Explainable Lead Scoring

| Real Web Research (Tavily + Source URLs) | Approved ICP Builder |
| :---: | :---: |
| ![Real Web Research](docs/images/r2_web_research.png) | ![ICP Builder](docs/images/r2_icp_builder.png) |

![Lead Management & Scoring](docs/images/r2_lead_management.png)

### Human Approval Queue & Mailtrap Email Sandbox

| Approval Queue (`Send (Guard Checked)`) | Email Simulator & Mailtrap Sandbox |
| :---: | :---: |
| ![Outreach Approval Queue](docs/images/r2_approval_queue.png) | ![Email Simulator & Mailtrap Sandbox](docs/images/r2_email_sandbox.png) |

### Phone Simulator & Unified Inbox

| Phone Simulator (AI Reply Classification) | Unified Inbox (Human Handoff) |
| :---: | :---: |
| ![Phone Simulator](docs/images/r2_phone_simulator.png) | ![Unified Inbox](docs/images/r2_unified_inbox.png) |

### Live Real-Time Sandbox Delivery Proof (Email & WhatsApp)

Real end-to-end delivery verified via **Mailtrap SMTP Sandbox** and **Twilio WhatsApp Sandbox** (personal recipient details & account URLs redacted for privacy).

| Mailtrap SMTP Sandbox (`Delivered`) | Twilio WhatsApp Sandbox (`Read` & `Received`) |
| :---: | :---: |
| ![Mailtrap Live Sandbox Delivery](docs/images/r2_mailtrap_live.png) | ![Twilio WhatsApp Sandbox Logs](docs/images/r2_twilio_live.png) |

---

## Self-Serve Account Onboarding Flow

```
/ (Landing Page) → /register/ (Create Account) → /verify-email/ (Signed 24h Token)
   → /workspace/create/ (Isolated Workspace) → /onboarding/ (7-Step Setup Wizard)
   → /dashboard/ (Protected Enterprise Dashboard)
```

- Unauthenticated users cannot access `/dashboard/` or any protected page.
- Newly registered accounts **never** join an existing workspace.
- Only workspace `OWNER` accounts may modify business profiles, approved knowledge facts, workspace limits, or team roles.
- Outbound communication stays disabled in the backend (`ONBOARDING_INCOMPLETE`) until onboarding finishes.

---

## Real Integrations (Round 2)

| Capability | Provider | Safety / Resilience | Status |
| :--- | :--- | :--- | :--- |
| **LLM** | Gemini (`gemini-3.5-flash-lite`) / OpenAI (`gpt-4o-mini`) | Bounded retries, backoff, JSON validation, `LLM_USAGE` token/cost logging, deterministic fallback | **Live Verified (`gemini-3.5-flash-lite`)** |
| **Web Research** | **Tavily** / **SerpAPI** / DuckDuckGo | Source URLs saved, `unknown` marking, indirect prompt-injection sanitization | **Live Verified (Tavily)** |
| **Email Sandbox** | **Mailtrap SMTP Sandbox** (or API) | Rule 9 allowlist checked *before* SMTP/HTTP, idempotency key | **Live Verified** |
| **WhatsApp Sandbox** | **Twilio WhatsApp Sandbox** (`ContentSid`) | Rule 9 E.164 allowlist checked *before* HTTP, SID logging | **Live Verified (`Read` & `Received`)** |
| **LinkedIn** | Manual Human Task Queue | Automation raises `PermissionError` in code | Manual Only |

---

## 9 Mandatory Safety Rules Enforced in Code

1. **Approval First** — Version-bound human approval; editing resets approval automatically.
2. **One Touch Per Day** — Cross-channel atomic limit (`SELECT ... FOR UPDATE`).
3. **Stop on Reply** — Any reply pauses the contact; positive replies pause the entire account for human handoff.
4. **No Invention** — Checks cited `KnowledgeFact` codes and blocks unapproved pricing, %, guarantees, customer names & integrations.
5. **Do Not Contact** — Customers, competitors, unsubscribed, bounced, and manual suppressions blocked at every gate.
6. **Daily & Monthly Limits** — Enforced against the workspace clock, even in automatic mode.
7. **Traceability** — Records campaign, channel, `message_idea`, `pain_point`, approval version & provider ID.
8. **Explainability** — Clear rule code + plain-English reason written to immutable `AuditLog`.
9. **Rule 9: Test-Recipient Allowlist (`RecipientSafetyGuard`)** — Only `OUTBOUND_MODE=sandbox` permitted; empty allowlists fail closed; validated inside every real sandbox adapter before dispatch.

---

## One-Command Local Run (Docker Compose)

```bash
cp .env.example .env
# Add your own sandbox API keys & ALLOWED_TEST_EMAILS / ALLOWED_TEST_PHONE_NUMBERS in .env
docker compose up --build -d
docker compose ps
```

| Service | URL |
| :--- | :--- |
| **Enterprise Web UI (Django Templates)** | http://localhost:8000/ |
| **Register New Company Account** | http://localhost:8000/register/ |
| **Swagger / OpenAPI Docs** | http://localhost:8000/api/docs/ |
| **MySQL 8.0** | `localhost:3307` (internal: `mysql:3306`) |
| **Redis 7 + Celery** | `localhost:6379` |

---

## Automated Verification (`62 / 62 Passing`)

```bash
cd backend
DB_ENGINE=sqlite python manage.py test tests.test_safety_rules tests.test_round2 tests.test_web_ui tests.test_round2_fixes --verbosity=2
```

- **20** Round 1 safety tests (`tests.test_safety_rules`)
- **18** Round 2 Rule 9 / Mailtrap / Twilio / LLM / prompt-injection tests (`tests.test_round2`)
- **7** Account lifecycle & 20-route Django Templates UI tests (`tests.test_web_ui`)
- **17** Security, RBAC, LLM parsing & opt-out regression tests (`tests.test_round2_fixes`)

Measure live LLM token usage & cost from Docker logs:
```powershell
docker compose logs backend | Select-String "LLM_USAGE"
```


---

## Documentation Pack

| Document | Link |
| :--- | :--- |
| **Round 2 Technical Note (≤ 2 pages)** | [docs/ROUND_2_NOTE.md](docs/ROUND_2_NOTE.md) |
| **Round 2 Demo Script (≤ 8 min)** | [docs/ROUND_2_DEMO_SCRIPT.md](docs/ROUND_2_DEMO_SCRIPT.md) |
| **Design Note** | [PDF](docs/DESIGN_NOTE.pdf) · [DOCX](docs/DESIGN_NOTE.docx) · [MD](docs/DESIGN_NOTE.md) |
| **System Architecture** | [PDF](docs/ARCHITECTURE.pdf) · [DOCX](docs/ARCHITECTURE.docx) · [MD](docs/ARCHITECTURE.md) |
| **Cost Note** | [PDF](docs/COST_NOTE.pdf) · [DOCX](docs/COST_NOTE.docx) · [MD](docs/COST_NOTE.md) |
| **Test Results Report** | [PDF](docs/TEST_RESULTS.pdf) · [DOCX](docs/TEST_RESULTS.docx) · [MD](docs/TEST_RESULTS.md) |
