# SalesPilot AI — Cost Note

## Model Configuration

The LLM layer (`backend/apps/agents/llm_client.py`) supports two low-cost, fast production models via environment variables:

- **Default (Gemini Interactions API):** `gemini-4-hydrogen` (configured via `LLM_PROVIDER=gemini`, `GEMINI_API_KEY`, and `GEMINI_MODEL=gemini-4-hydrogen`; `POST /v1beta/interactions`)
- **Alternative (OpenAI):** `gpt-4o-mini` (configured via `LLM_PROVIDER=openai` and `OPENAI_API_KEY`)
- **No-Key / Outage Fallback Mode:** Transparently falls back to deterministic local logic and logs `model_used="deterministic-fallback"` in `AgentExecution`.

---

## Estimated Token Usage & Cost for One Full Run (HireFlow AI)

Assumes **1 market research run**, **10 personalized outreach drafts**, and **5 reply classifications** (scoring, intake, dedupe, suppression, and safety checks use **0 LLM tokens** because they are plain Python).

| Agent / Step | Calls per Run | Est. Input Tokens | Est. Output Tokens | Cost (`gemini-2.0-flash`)* | Cost (`gpt-4o-mini`)* |
|---|---|---|---|---|---|
| `MarketResearchAgent` | 1 | ~600 | ~350 | ~$0.0002 | ~$0.0003 |
| `LeadDiscoveryAgent` | 1 | 0 (deterministic) | 0 | $0.0000 | $0.0000 |
| `LeadScoringAgent` | 1 | 0 (deterministic) | 0 | $0.0000 | $0.0000 |
| `OutreachPersonalizationAgent` | 10 | ~3,500 | ~2,200 | ~$0.0012 | ~$0.0018 |
| `ReplyIntelligenceAgent` | 5 | ~1,200 | ~600 | ~$0.0004 | ~$0.0005 |
| `AnalyticsLearningAgent` | 1 | 0 (DB analytics) | 0 | $0.0000 | $0.0000 |
| **Total per Full Run** | **19** | **~5,300** | **~3,150** | **~$0.0018** | **~$0.0026** |

\* *Estimated based on typical published per-million-token pricing for `gemini-2.0-flash` (~$0.10/1M input, ~$0.40/1M output) and `gpt-4o-mini` (~$0.15/1M input, ~$0.60/1M output). Actual billing depends on provider rates and prompt length.*

---

## Actual Cost During Local Verification

- Automated tests (`tests.test_safety_rules`) and local seeded demo verification run with `deterministic-fallback` (**$0.00 actual API spend**) so safety rules and UI flows are tested deterministically without burning API credits.
- Setting `GEMINI_API_KEY` or `OPENAI_API_KEY` in `.env` immediately switches `MarketResearchAgent`, `OutreachPersonalizationAgent`, and `ReplyIntelligenceAgent` to live LLM calls.

## Cost-Control Measures Built In

- Plain Python handles scoring, deduplication, suppression, rate limiting, and analytics.
- Compact structured JSON prompts avoid bloated chain-of-thought verbosity.
- Daily and monthly workspace limits bound total outreach generation and sending volume.
