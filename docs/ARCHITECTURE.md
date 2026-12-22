# SalesPilot AI — System Architecture

```mermaid
flowchart LR
    UI["React 18 SaaS Frontend (Vite + Recharts + Axios)"] --> API["Django REST API (SimpleJWT + drf-spectacular)"]
    API --> ORCH["SalesOrchestrator (6 AI Agents)"]
    ORCH --> A1["MarketResearchAgent"]
    ORCH --> A2["LeadDiscoveryAgent"]
    ORCH --> A3["LeadScoringAgent"]
    ORCH --> A4["OutreachPersonalizationAgent"]
    ORCH --> A5["ReplyIntelligenceAgent"]
    ORCH --> A6["AnalyticsLearningAgent"]

    API --> GUARD["CommunicationGuard (8 Rules, Fail-Closed)"]
    GUARD --> SIM["Simulated Providers (Email / LinkedIn / Phone / CRM / Meeting)"]
    GUARD --> DB["MySQL 8.0 Database"]
    API --> DB
    ORCH --> DB
    CELERY["Celery Worker + Redis"] -.-> DB
```

## Core Django Apps (`backend/apps/`)

| App | Responsibility |
|---|---|
| `accounts` | Custom `User`, `Workspace`, `WorkspaceSettings`, JWT auth, team management |
| `business` | `BusinessProfile`, `KnowledgeSource`, `KnowledgeFact` (No-Invention source of truth) |
| `icp` | `ICP`, `ICPVersion` (versioned approval workflow) |
| `leads` | `Company`, `Contact`, `BuyingSignal`, `Lead`, `LeadScore`, `SuppressionRecord`, `ingest_lead`, `score_lead` |
| `campaigns` | `Campaign`, `CampaignLead`, `OutreachSequence`, `SequenceStep`, `Message`, `MessageVersion`, `Approval` |
| `communications` | Provider ABCs & safe simulated adapters, `CommunicationEvent`, `CommunicationGuard` |
| `conversations` | `Conversation`, `Reply`, `process_inbound_reply` |
| `pipeline` | `PipelineAccount` (12 stages), `Meeting` |
| `agents` | `LLMClient`, 6 specialized agents, `SalesOrchestrator`, `AgentExecution` |
| `simulation` | `SimulationClock`, `SimulationEvent`, time advancement & demo reset |
| `analytics` | Real DB aggregations, `CampaignMetrics`, `LearningRecommendation` |
| `audit` | `AuditLog`, `log_audit` |
