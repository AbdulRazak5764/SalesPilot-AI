# SalesPilot AI

**Autonomous Multi-Agent B2B Sales Intelligence & Automation Platform**  
*(Safe Simulation Mode — Fictional Demo Business: **HireFlow AI**)*

SalesPilot AI runs the full B2B go-to-market loop — from market research and ICP approval to lead discovery, explainable scoring, personalized multi-channel outreach, human-in-the-loop approval, reply classification, pipeline & meeting booking, and closed-loop learning — while enforcing all safety rules **in backend code**.

> **Zero Real Outreach:** All companies, contacts, emails, LinkedIn tasks, phone calls, and meetings are simulated. LinkedIn connection requests and DMs are manual human tasks only.

---

## Tech Stack

- **Frontend:** HTML5, CSS3, JavaScript (ES6+), React 18 (Vite), React Router, Axios, Recharts, Lucide React
- **Backend:** Python, Django, Django REST Framework, SimpleJWT, drf-spectacular (OpenAPI/Swagger), Celery + Redis (optional async worker in Docker)
- **Database:** MySQL 8.0 (primary database via PyMySQL; explicit `DB_ENGINE=sqlite` option supported for quick offline tests)
- **AI Layer:** Google Gemini API or OpenAI API (configurable via `.env`), with transparent deterministic fallback when no API key is set
- **DevOps:** Docker & Docker Compose (`docker compose up --build`)

---

## Architecture Overview

```
React SPA (Vite) ──► Django REST API (JWT) ──► SalesOrchestrator (6 AI Agents)
                                            ├──► CommunicationGuard (8 Rules, Fail-Closed)
                                            ├──► Simulated Providers (Email / LinkedIn / Phone / CRM / Meeting)
                                            └──► MySQL 8.0 + Redis / Celery
```

### The 6 AI Agents
1. **MarketResearchAgent** — Analyzes `BusinessProfile` + approved `KnowledgeFact`s to propose an ICP.
2. **LeadDiscoveryAgent** — Discovers fictional ICP-matched companies & contacts through the unified intake service.
3. **LeadScoringAgent** — Deterministic 0–100 rubric (Industry 25, Size 20, Title 15, Pain Point 20, Buying Signal 20).
4. **OutreachPersonalizationAgent** — Drafts personalized email, manual LinkedIn, and simulated phone scripts grounded strictly in approved facts.
5. **ReplyIntelligenceAgent** — Classifies replies into 8 categories, pauses sequences on any reply, and triggers account-level human handoff on positive intent.
6. **AnalyticsLearningAgent** — Turns DB-backed campaign metrics into human-reviewable ICP and messaging recommendations.

---

## One-Command Local Run (Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```

- **Frontend:** http://localhost:5173
- **Backend API:** http://localhost:8000/api/
- **Swagger / OpenAPI Docs:** http://localhost:8000/api/docs/

---

## Non-Docker Local Setup

### 1. Backend
```bash
cd backend
pip install -r requirements.txt
# Configure MySQL in .env (or set DB_ENGINE=sqlite for quick offline testing)
python manage.py migrate
python manage.py seed_hireflow
python manage.py runserver 0.0.0.0:8000
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```

---

## Demo Credentials (Fictional Workspace: HireFlow AI)

| Role | Email | Password |
|---|---|---|
| Owner | `owner@hireflow.example` | `SalesPilot123!` |
| Sales Rep | `rep@hireflow.example` | `SalesPilot123!` |

Reset demo data anytime from **Simulation Control Centre** or run:
```bash
python manage.py seed_hireflow --reset
```

---

## Running Mandatory Safety Tests

```bash
cd backend
# With SQLite (fast offline verification) or your running MySQL database:
DB_ENGINE=sqlite python manage.py test tests.test_safety_rules --verbosity=2
```

Tests verify all 20 mandatory assertions: unapproved blocking, version-bound approval after edit, one-touch-per-day (single & cross-channel), stop-on-reply, account-level human handoff on positive reply, no-invention blocking, DNC blocking (customer, competitor, unsubscribed, bounced), daily & monthly limits, batch approval validation, LinkedIn automation rejection, simulated clock advancement, duplicate detection, audit logging, and double-send prevention.

---

## Documentation

- [docs/DESIGN_NOTE.md](docs/DESIGN_NOTE.md) — 2–3 page architectural design note, trade-offs, provider replacement, and AWS deployment plan
- [docs/COST_NOTE.md](docs/COST_NOTE.md) — Model selection, token estimates, and cost per full run
- [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) — 10-minute end-to-end walkthrough script
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Component and data-flow diagram
