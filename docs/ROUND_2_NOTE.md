# SalesPilot AI — Round 2 Technical Note

**Branch:** `round-2` (existing `main` branch preserved untouched)  
**Repository:** https://github.com/AbdulRazak5764/SalesPilot-AI/tree/round-2

---

## 1. What Was Implemented in Round 2

Building directly on our Round 1 platform (`React 18 + Vite + Django REST + MySQL 8.0 + Redis/Celery + Docker Compose`), Round 2 replaces key stand-ins with real, safe, sandbox-bounded integrations:

1. **Upgraded Real LLM Client (`backend/apps/agents/llm_client.py`):**
   - Gemini Interactions API (`gemini-4-hydrogen`, `POST /v1beta/interactions`) and OpenAI (`gpt-4o-mini`).
   - Structured JSON extraction (strips markdown fences) + required-key validation.
   - Bounded retries with exponential backoff on HTTP `429`, `5xx`, and request timeouts.
   - Token & USD cost tracking added to `AgentExecution` (`input_tokens`, `output_tokens`, `cost_usd`).
   - Transparent `deterministic-fallback` when credentials are missing or upstream APIs return transient errors.

2. **Real Web Research with Prompt-Injection Defense (`backend/apps/leads/web_research.py`):**
   - Supports `duckduckgo` (default, key-free public API), `tavily`, and `serpapi`.
   - Saves attributed source URLs, snippets, extracted facts, and timestamps in `CompanyResearch`.
   - Treats all retrieved web text as **untrusted data**, neutralizes indirect prompt-injection patterns before passing to any LLM, flags `prompt_injection_detected=True`, and marks missing data as `unknown`.

3. **Two Real Sandbox Communication Channels (`backend/apps/communications/providers.py`):**
   - **Email:** `MailtrapEmailSandboxProvider` (`EMAIL_PROVIDER=mailtrap`) — real Sandbox API, timeout, bounded retries, `Idempotency-Key` header, provider message ID logging.
   - **WhatsApp:** `TwilioWhatsAppSandboxProvider` (`WHATSAPP_PROVIDER=twilio`) — real Twilio Sandbox API, E.164 normalization, timeout, bounded retries, message SID logging.
   - **LinkedIn:** Remains strictly manual (automation raises `PermissionError`).

4. **Ninth Safety Rule — `RecipientSafetyGuard` (`backend/apps/communications/recipient_guard.py`):**
   - Enforces `OUTBOUND_MODE=sandbox` — production mode is forbidden in code (`PRODUCTION_MODE_FORBIDDEN`).
   - Fails closed if `ALLOWED_TEST_EMAILS` or `ALLOWED_TEST_PHONE_NUMBERS` is empty (`ALLOWLIST_EMPTY`).
   - Validates exact normalized email match and E.164 phone match **inside every real adapter** right before HTTP dispatch, so API calls, Celery tasks, retries, and alternate callers cannot bypass Rule 9.

5. **Persistent 7-Step First-Time Onboarding & Backend Gate:**
   - Stored per user on `User` (`onboarding_completed`, `onboarding_step`, `onboarding_data`, `onboarding_completed_at`).
   - Steps: Business Info → Products & ICP → Approved Facts → Comm Rules & Limits → Connected Channels → Test Recipients → Review & Finish.
   - Newly registered users auto-redirect to `/onboarding`. `CommunicationGuard` blocks outbound sends (`ONBOARDING_INCOMPLETE`) until onboarding is completed.

6. **Guided End-to-End Account Journey (`/guided-workflow`):**
   - Walks a user cleanly through `FOUND → RESEARCHED → QUALIFIED → APPROVAL → CONTACTED → MEETING BOOKED`.

7. **Idempotency & Robustness:**
   - Added `idempotency_key`, `provider_name`, `provider_message_id`, and `delivery_status` to `Message`. Re-sending an already-dispatched message returns `IDEMPOTENT_DUPLICATE_SKIPPED` without contacting the provider.

---

## 2. Automated Verification

All Round 1 tests (**20/20**) and Round 2 tests (**18/18**) run offline with mocked provider HTTP responses (no live keys needed for unit tests):

- Command: `DB_ENGINE=sqlite python manage.py test tests.test_safety_rules tests.test_round2 --verbosity=2`
- Round 2 suite verifies: `PRODUCTION_MODE_FORBIDDEN`, empty email/phone allowlist fail-closed, normalized E.164 phone matching, unauthorized email/phone blocking **before HTTP**, Mailtrap & Twilio sandbox happy paths, backend `ONBOARDING_INCOMPLETE` block, idempotent duplicate send skip, LLM JSON fence stripping/key validation, timeout retry backoff + fallback, and indirect prompt-injection neutralization.

---

## 3. Measurements & Cost per Full Run (`backend/benchmark_round2.py`)

| Metric | Value | Type |
|---|---|---|
| Deterministic scoring (20 leads) | `475.54 ms` | **Measured** |
| Prompt-injection sanitizer (per snippet) | `2.6 ms` | **Measured** |
| Automated unit tests (offline fallback) | `$0.00` | **Measured** |
| LLM cost per full run (`gemini-4-hydrogen`, ~5.3k in / 3.15k out) | `~$0.0018` | **Estimated** |
| LLM cost per full run (`gpt-4o-mini`, ~5.3k in / 3.15k out) | `~$0.0026` | **Estimated** |
| Web research (`duckduckgo`) | `$0.00` | **Estimated** |
| Mailtrap Email Sandbox | `$0.00` (free sandbox tier) | **Estimated** |
| Twilio WhatsApp Sandbox (per message) | `~$0.005` | **Estimated** |

---

## 4. Live Sandbox Verification

| Check | Provider / Guard | Result | Notes |
|---|---|---|---|
| Approved test email | `MailtrapEmailSandboxProvider(SMTP)` | **Delivered to Sandbox** | Delivered to Mailtrap Sandbox inbox (`sandbox.smtp.mailtrap.io:2525`, ID: `mailtrap-smtp-verify-r`). |
| Unauthorized email | `RecipientSafetyGuard` (Rule 9) | **Blocked (`blocked_rule_9`)** | `real.prospect@bigcorp.com` rejected before opening SMTP connection. |
| Approved test phone | `TwilioWhatsAppSandboxProvider` | **API Accepted (`queued`)** | Accepted by Twilio API using `TWILIO_CONTENT_SID` (SID: `MM5bf4f430735b0d7b0fa910fa3a157e91`). *Status `queued` confirms API acceptance, not handset delivery.* |
| Unauthorized phone | `RecipientSafetyGuard` (Rule 9) | **Blocked (`blocked_rule_9`)** | `+919999999999` rejected before HTTP request. |
| Automated test suite | Django TestCase | **38 / 38 Passed** | 20 Round 1 safety tests + 18 Round 2 integration & safety tests (`0 failed, 0 errors`). |

---

## 5. What Was Intentionally Left Out

- **Production sending mode:** Explicitly disallowed in code to guarantee zero real-prospect outreach.
- **LinkedIn automation:** Forbidden by brief; kept manual-only.
- **Real speech calling:** Text-based phone simulation retained while email + WhatsApp serve as the two real sandbox providers.
- **Live webhook signature verification UI:** Inbound reply classification works via API & simulation centre; public tunneling (e.g., ngrok) for external Twilio webhooks is left as an optional setup step.
