# SalesPilot AI — 10-Minute Demo Script

**Workspace:** HireFlow AI (100% fictional B2B recruitment workflow automation product)  
**Login:** `owner@hireflow.example` / `SalesPilot123!`

---

## 0:00 – 1:00 · Overview & Safety Posture
- Open **Executive Dashboard**.
- Point out the **Simulation Safe Mode** banner (zero real outreach) and the **Simulated Clock** (`Day 1 · 2026-12-22`) in the top bar.
- Show the database-driven funnel and channel performance charts.

## 1:00 – 2:30 · Market, Approved Facts & ICP
- Open **Business Profile** & **Knowledge Base** — show the 4 approved facts (`HF-001` to `HF-004`). Highlight that pricing, customer names, and percentage claims are intentionally *not* approved.
- Open **Market Research** and click **Run Market Research Agent**.
- Open **ICP Builder** and show the approved **Mid-Market SaaS & Tech Hiring Teams** ICP (and approve any newly proposed ICP).

## 2:30 – 4:00 · Lead Discovery, Scoring & Explainability
- Open **Lead Discovery** and run **Lead Discovery Agent** (creates new fictional leads and skips duplicates automatically).
- Open **Lead Management** and click **Explain →** on a qualified lead (e.g., *Priya Nair @ CloudPeak Labs*) to show the full 0–100 deterministic score breakdown (Industry 25, Size 20, Title 15, Pain Point 20, Buying Signals 20).

## 4:00 – 6:00 · Campaigns, Approval Queue & Blocked Messages
- Open **Campaigns** and click **Draft Emails** or **Queue LinkedIn**.
- Open **Approval Queue**:
  - Show a **Pending Approval** message (`Rachel Gomez @ FinBridge Systems`), click **Edit** to show version increments (`v1 → v2`) and approval reset, then **Approve**.
  - Show the **Blocked Message** for `sam.optout@cloudpeak.example` with the red `[DO_NOT_CONTACT]` guard explanation.
  - Click **Send (Simulated)** on an approved message to show it succeeds and increments today's touch count.
- Open **LinkedIn Tasks** — show manual-only tasks and click **Test Auto-Block** to demonstrate automated LinkedIn sending is rejected in code.

## 6:00 – 8:00 · Replies, Human Handoff & Meeting Booking
- Open **Simulation Control Centre** — advance the clock **+1 Day**, then trigger a **Positive Reply** for a contact.
- Open **Unified Inbox** — show *Priya Nair's* `meeting_request` reply, the AI recommended action, and account-level human handoff status.
- Open **Sales Pipeline** (Kanban) — confirm *CloudPeak Labs* is in **Meeting Booked** with the `handoff` badge.
- Open **Meeting Calendar** — show the booked simulated meeting and available fictional slots.

## 8:00 – 9:00 · Analytics & Closed-Loop Learning
- Open **Campaign Analytics** — show open rate, reply rate, industry chart, and message-idea traceability table.
- Open **AI Learning Centre** — run **Learning Agent** and show pending recommendations requiring human approval.

## 9:00 – 10:00 · Audit Trail & Automated Tests
- Open **Audit Logs**, filter by **Blocked**, and show immutable records for `[DO_NOT_CONTACT]` and `[LINKEDIN_NO_AUTOMATION]`.
- Mention that all 20 mandatory safety tests pass via `python manage.py test tests.test_safety_rules`.
