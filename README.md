<div align="center">

# SalesPilot AI

### Autonomous Multi-Agent B2B Sales Intelligence & Automation Platform

**Safe Simulation Mode · Fictional Demo Business: HireFlow AI · Zero Real Outreach**

![React](https://img.shields.io/badge/Frontend-React%2018%20%2B%20Vite-2563EB?style=for-the-badge&logo=react&logoColor=white)
![Django](https://img.shields.io/badge/Backend-Django%20REST%20%2B%20JWT-0B1220?style=for-the-badge&logo=django&logoColor=white)
![MySQL](https://img.shields.io/badge/Database-MySQL%208.0-00758F?style=for-the-badge&logo=mysql&logoColor=white)
![Tests](https://img.shields.io/badge/Safety%20Tests-20%2F20%20Passing-059669?style=for-the-badge)

</div>

---

SalesPilot AI runs the complete B2B go-to-market loop — from market research and ICP approval to fictional lead discovery, deterministic scoring, personalized multi-channel outreach, human approval, reply classification with account-level handoff, simulated meeting booking, and closed-loop learning — while enforcing **all 8 mandatory safety rules in backend code**.

> **Zero Real Outreach:** All companies, contacts, emails, LinkedIn tasks, phone calls, and meetings are simulated behind clean Python provider interfaces. LinkedIn connection requests and DMs are manual human tasks only.

---

## Live Application Preview

### Executive Overview Dashboard
Real-time database-driven funnel, channel performance charts, simulated clock, and recent safety audit trail.

![Executive Overview Dashboard](docs/images/executive_dashboard.png)

### Outreach Approval Queue & Safety Guardrails
Exact version-bound approvals, edit-resets-approval flow, manual LinkedIn task queue, and live `[DO_NOT_CONTACT]` blocking.

![Outreach Approval Queue](docs/images/approval_queue.png)

### Email Simulator & Unified Inbox
Simulated sends, opens, AI-classified replies, recommended actions, and automatic account-level human handoff.

| Email Simulator | Unified Inbox |
| :---: | :---: |
| ![Email Simulator](docs/images/email_simulator.png) | ![Unified Inbox](docs/images/unified_inbox.png) |

---

## The 6 Specialized AI Agents

| # | Agent | Responsibility | Implementation |
| :-: | :--- | :--- | :--- |
| 1 | **MarketResearchAgent** | Analyzes `BusinessProfile` & approved `KnowledgeFact`s to propose an ICP | LLM + Structured JSON (fallback ready) |
| 2 | **LeadDiscoveryAgent** | Discovers fictional ICP-matched companies & contacts via unified intake | Provider Adapter |
| 3 | **LeadScoringAgent** | Explainable 0–100 score (Industry 25 · Size 20 · Title 15 · Pain 20 · Signal 20) | Deterministic Python |
| 4 | **OutreachPersonalizationAgent** | Drafts email, manual LinkedIn & phone scripts from approved facts only | LLM + No-Invention Guard |
| 5 | **ReplyIntelligenceAgent** | Classifies replies into 8 intents & triggers human handoff on positive intent | LLM + Deterministic Rules |
| 6 | **AnalyticsLearningAgent** | Converts real DB metrics into human-reviewable ICP & messaging updates | SQL Analytics + Agent |

---

## 8 Mandatory Rules Enforced in Code (`CommunicationGuard`)

- **Approval First** — Exact version-bound human approval required; editing resets approval automatically.
- **One Touch Per Day** — Cross-channel atomic limit enforced with `SELECT ... FOR UPDATE` row locking.
- **Stop on Reply** — Any reply pauses the contact sequence; positive/meeting replies pause the entire account.
- **No Invention** — Checks cited `KnowledgeFact` codes and blocks unapproved pricing, %, guarantees, customer names & integrations.
- **Do Not Contact** — Customers, competitors, unsubscribed, bounced, and manual suppressions blocked at every gate.
- **Daily & Monthly Limits** — Workspace & campaign caps enforced against the simulated clock, even in automatic mode.
- **Traceability** — Every message & event records campaign, channel, `message_idea`, `pain_point`, approval version & outcome.
- **Explainability** — Every allow/block returns a clear rule code, plain-English reason, and immutable `AuditLog` entry.

---

## One-Command Run (Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```

| Service | URL |
| :--- | :--- |
| **React Frontend** | http://localhost:5173 |
| **Django REST API** | http://localhost:8000/api/ |
| **Swagger / OpenAPI Docs** | http://localhost:8000/api/docs/ |

---

## Local Setup (Without Docker)

### Backend (Django + MySQL)
```bash
cd backend
pip install -r requirements.txt
# Configure MySQL in .env (or set DB_ENGINE=sqlite for quick offline testing)
python manage.py migrate
python manage.py seed_hireflow
python manage.py runserver 0.0.0.0:8000
```

### Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```

### Demo Credentials (`HireFlow AI` Fictional Workspace)

| Role | Email | Password |
| :--- | :--- | :--- |
| **Owner** | `owner@hireflow.example` | `SalesPilot123!` |
| **Sales Rep** | `rep@hireflow.example` | `SalesPilot123!` |

Reset demo data anytime from **Simulation Control Centre** or run `python manage.py seed_hireflow --reset`.

---

## Automated Safety Verification (20 / 20 Passing)

```bash
cd backend
DB_ENGINE=sqlite python manage.py test tests.test_safety_rules --verbosity=2
```

All 20 mandatory tests pass (`0 failed, 0 errors`). See [docs/TEST_RESULTS.pdf](docs/TEST_RESULTS.pdf) or [docs/TEST_RESULTS.txt](docs/TEST_RESULTS.txt) for full output.

---

## Documentation Pack (Markdown · PDF · Word)

| Document | PDF | Word (`.docx`) | Markdown |
| :--- | :---: | :---: | :---: |
| **Design Note** (architecture, guardrails, AWS plan, cuts) | [PDF](docs/DESIGN_NOTE.pdf) | [DOCX](docs/DESIGN_NOTE.docx) | [MD](docs/DESIGN_NOTE.md) |
| **System Architecture** (apps, providers, data flow) | [PDF](docs/ARCHITECTURE.pdf) | [DOCX](docs/ARCHITECTURE.docx) | [MD](docs/ARCHITECTURE.md) |
| **Cost Note** (models, tokens, cost per run) | [PDF](docs/COST_NOTE.pdf) | [DOCX](docs/COST_NOTE.docx) | [MD](docs/COST_NOTE.md) |
| **Safety Test Results** (20/20 passing report) | [PDF](docs/TEST_RESULTS.pdf) | [DOCX](docs/TEST_RESULTS.docx) | [MD](docs/TEST_RESULTS.md) |
| **10-Minute Demo Script** | — | — | [MD](docs/DEMO_SCRIPT.md) |

---

## Tech Stack

- **Frontend:** HTML5, CSS3, JavaScript (ES6+), React 18 (Vite), React Router, Axios, Recharts, Lucide React
- **Backend:** Python, Django, Django REST Framework, SimpleJWT, drf-spectacular, Celery + Redis
- **Database:** MySQL 8.0 (`PyMySQL`), with explicit `DB_ENGINE=sqlite` option for offline unit tests
- **AI Layer:** Google Gemini Interactions API (`gemini-4-hydrogen`) or OpenAI (`gpt-4o-mini`) with resilient deterministic fallback
- **Containers:** Docker & Docker Compose
