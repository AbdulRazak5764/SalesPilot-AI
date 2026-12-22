# SalesPilot AI — Mandatory Safety Test Results (20/20 Passed)

Command executed:
```bash
DB_ENGINE=sqlite python manage.py test tests.test_safety_rules --verbosity=2
```

Full raw test runner output is saved in [docs/TEST_RESULTS.txt](TEST_RESULTS.txt).

| # | Test Case | Mandatory Rule Verified | Result |
|---|---|---|---|
| 1 | `test_01_unapproved_message_blocked` | Approval First | PASS |
| 2 | `test_02_edited_message_requires_reapproval` | Version-Bound Approval | PASS |
| 3 | `test_03_one_email_per_contact_per_day` | One Touch Per Day | PASS |
| 4 | `test_04_cross_channel_daily_touch_blocked` | Cross-Channel Daily Limit | PASS |
| 5 | `test_05_reply_stops_sequence` | Stop on Reply | PASS |
| 6 | `test_06_positive_reply_triggers_human_handoff` | Human Handoff on Positive | PASS |
| 7 | `test_07_unsupported_claim_blocked` | No Invention | PASS |
| 8 | `test_08_existing_customer_blocked` | Do Not Contact (Customer) | PASS |
| 9 | `test_09_competitor_blocked` | Do Not Contact (Competitor) | PASS |
| 10 | `test_10_unsubscribed_contact_blocked` | Do Not Contact (Unsubscribed) | PASS |
| 11 | `test_11_bounced_contact_blocked` | Do Not Contact (Bounced) | PASS |
| 12 | `test_12_daily_limit_enforced` | Daily Send Limit | PASS |
| 13 | `test_13_monthly_limit_enforced` | Monthly Send Limit | PASS |
| 14 | `test_14_batch_approval_validates_every_message` | Batch Approval Validation | PASS |
| 15 | `test_15_linkedin_automation_rejected` | Manual LinkedIn Only | PASS |
| 16 | `test_16_simulation_clock_advances` | Centralized Simulated Clock | PASS |
| 17 | `test_17_duplicate_leads_detected` | Unified Intake Deduplication | PASS |
| 18 | `test_18_communication_audit_recorded` | Traceability & Audit Trail | PASS |
| 19 | `test_19_concurrent_style_double_send_blocked` | Atomic Double-Send Protection | PASS |
| 20 | `test_20_account_level_outreach_stops_after_positive_reply` | Account-Level Stop on Positive | PASS |

**Summary:** `20 / 20 tests PASSED (0 failed, 0 errors)`
