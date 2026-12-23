# SalesPilot AI — Round 2 Demo Script (≤ 8 Minutes)

**Branch:** `round-2`  
**URL:** http://localhost:5173

---

## 0:00 – 1:00 · First-Time Onboarding Gate
- Sign in as a **new user** (or `rep@hireflow.example` whose `onboarding_completed=false`).
- Show automatic redirect to the **7-Step Setup Wizard** (`/onboarding`).
- Note the **Safe Mode Locked** badge: outbound sending is blocked in the backend (`ONBOARDING_INCOMPLETE`) until setup completes.
- Step through Business Info → Products & ICP → Approved Facts → Limits → Channels → Test Recipients → Review & Finish.

## 1:00 – 2:30 · Integrations & Rule 9 Allowlist
- Open **Integrations (Rule 9)** (`/integrations`).
- Show `OUTBOUND_MODE = sandbox`, active email/WhatsApp providers (`MailtrapEmailSandboxProvider` / `TwilioWhatsAppSandboxProvider` or safe simulated stand-ins), and the backend `ALLOWED_TEST_EMAILS` / `ALLOWED_TEST_PHONE_NUMBERS` allowlist.
- Emphasize that production mode and missing allowlists fail closed in code.

## 2:30 – 4:00 · Real Web Research & Prompt-Injection Defense
- Open **Web Research** (`/research`).
- Run real web research for a public company (e.g., *Stripe* or *Atlassian*).
- Show saved **source URLs**, grounded summary, `unknown` marking for missing fields, and explain how indirect prompt injection is detected and neutralized before reaching any LLM.

## 4:00 – 5:30 · Guided Account Journey & Approval
- Open **Guided Journey** (`/guided-workflow`): `FOUND → RESEARCHED → QUALIFIED → APPROVAL → CONTACTED → MEETING BOOKED`.
- Review deterministic 0–100 score in **Lead Management**.
- Open **Approval Queue**: edit a draft (shows version bump & approval reset), approve exact version, and show `[DO_NOT_CONTACT]` blocking on `sam.optout@cloudpeak.example`.

## 5:30 – 6:45 · Safe Sandbox Send & Meeting Booking
- Send an approved message to your **allowlisted test email/WhatsApp** (or show the blocked unauthorized attempt).
- Show idempotent duplicate send prevention and provider message ID logging.
- Open **Meeting Calendar** and book a safe test meeting to complete the journey.

## 6:45 – 8:00 · Automated Tests, Measurements & Cost
- Briefly show the **38/38 passing test suite** (`20` Round 1 + `18` Round 2) and `benchmark_round2.py` JSON output (`475.54 ms` scoring, `2.6 ms` prompt-injection sanitizer, `~$0.0018` est. Gemini cost per full run).
- Show **Audit Logs** proving every allow, block, research run, and onboarding completion is recorded.
