# SalesPilot AI — Round 2 Technical Note

**Branch:** `round-2` (existing `main` branch preserved untouched)  
**Repository:** https://github.com/AbdulRazak5764/SalesPilot-AI/tree/round-2

---

## 1. What Was Implemented in Round 2

Building directly on our Round 1 platform (`React 18 + Vite + Django REST + MySQL 8.0 + Redis/Celery + Docker Compose`), Round 2 replaces key stand-ins with real, safe, sandbox-bounded integrations:

1. **Upgraded Real LLM Client (`backend/apps/agents/llm_client.py`):**
   - Gemini Interactions API (`gemini-3.5-flash-lite`, `POST /v1beta/interactions`) and OpenAI (`gpt-4o-mini`).
   - Structured JSON extraction (strips markdown fences) + required-key validation.
   - Bounded retries with exponential backoff on HTTP `429`, `5xx`, and request timeouts.
   - Token & USD cost logging emitted per live call via `LLM_USAGE` log lines (`$0.30 / $2.50` per 1M tokens for `gemini-3.5-flash-lite`, including `total_thought_tokens`). *(Note: `AgentExecution.cost_usd` DB columns exist for future wiring; current measured cost is collected from `LLM_USAGE` logs.)*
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
| LLM test call (`gemini-3.5-flash-lite`, `19` in / `9` out) | `$0.000028` | **Measured** (`$0.30/$2.50` per 1M) |
| Est. full run (`gemini-3.5-flash-lite`, ~5.3k in / 3.15k out) | `~$0.0095` | **Estimated** |
| Est. full run (`gpt-4o-mini`, ~5.3k in / 3.15k out) | `~$0.0026` | **Estimated** |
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
| Automated test suite | Django TestCase | **62 / 62 Passed** | 20 Round 1 safety + 18 Round 2 integrations/Rule 9 + 7 auth/UI + 17 review regression tests (`0 failed, 0 errors`). |
| Live LLM verification | `gemini:gemini-3.5-flash-lite` | **`is_live_llm=True`** | Structured JSON `{'ok': True}` parsed from `steps[]`, **measured** `19` input / `9` output (`28` total tokens), **`$0.000028`** (`$0.30/$2.50` per 1M), `7,705 ms`. |
| Live web research | Tavily (`WEB_SEARCH_PROVIDER=tavily`) | **5 sources returned** | Real public URLs fetched for `Stripe` with prompt-injection sanitization active. |

---

## 5. Known Limitations (Honest Disclosure)

- **Lead Discovery vs. Web Research:** `LeadDiscoveryAgent` seeds a curated fictional candidate pool for repeatable demo intake; **real web research** (Tavily / SerpAPI / DuckDuckGo) runs live on any company manually added in `/research/`.
- **Guided Journey Scope:** `/guided-workflow/` displays **workspace-level counts** per stage rather than tracking one single named account end-to-end.
- **Fallback Reply Classifier:** When the LLM is unavailable, reply classification uses keyword/regex rules; phrasing like `"Stop. Never message me again"` currently falls back to `unclear` (still pausing the sequence safely).
- **Other LLM Models Tried:** `gemini-4-hydrogen` and `gemini-3.8-flash` returned `HTTP 503` (high demand); `openai:gpt-4o-mini` returned `HTTP 429 (no credits remaining)`. Switching default to **`gemini-3.5-flash-lite`** achieved live structured JSON output (`is_live_llm=True`).
- **Phone, CRM & Meeting Booking:** Remain simulated stand-ins while Email (Mailtrap SMTP) and WhatsApp (Twilio Sandbox) use real provider sandboxes.
- **Twilio `queued` Status:** Confirms API acceptance by Twilio, not final handset delivery receipt.
- **No Inbound Webhooks:** Replies currently enter through the UI / simulator rather than public email/WhatsApp webhook endpoints.
- **Simulated Clock:** Daily/monthly send limits evaluate against the workspace's `SimulationClock`, which can be advanced via the UI button for testing multi-day sequences.
- **LinkedIn:** Intentionally manual-only (automation is blocked in code).
- **Email Verification Delivery:** Uses signed 24-hour `TimestampSigner` tokens; in `DEBUG=True` / sandbox mode the link is shown directly on screen for easy local testing.
- **WhatsApp ContentSid Mode:** Uses Twilio's template `ContentSid` (`ContentVariables`), which truncates the body snippet to fit the approved template placeholder.
- **Estimated vs. Measured Costs:** Latency metrics (`475.54 ms` scoring, `2.6 ms` sanitizer) and unit-test cost (`$0.00`) are measured; full-run LLM/provider dollar costs are indicative estimates based on published tier rates.
- **Production Mode Disabled:** Intentionally disallowed in code to guarantee zero real-prospect outreach.
