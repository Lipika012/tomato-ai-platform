# Tomato AI Platform – Architecture & System Design

## 🏛️ System Architecture

Tomato AI Platform acts as the centralized reverse proxy and governance layer between 40+ internal product teams and external LLM providers (OpenAI, Google Gemini).

```
+-------------------------------------------------------------------------+
|                        Product Teams (1-40)                             |
|      (Applications making OpenAI-compatible API requests)               |
+-------------------------------------------------------------------------+
                                     │
                                     ▼
+-------------------------------------------------------------------------+
|                       TOMATO AI GATEWAY (FastAPI)                       |
|  1. API Key Authentication & Tenant Resolution                          |
|  2. Redis Rate Limiting (RPM Enforcement)                               |
|  3. Semantic Cache Lookup (PostgreSQL + pgvector)                       |
|  4. Input Guardrails & PII Redaction                                    |
|  5. Model Routing & Resilience (Cheapest / Fastest / Quality)           |
|  6. Budget Reservation (Atomic PostgreSQL)                              |
+-------------------------------------------------------------------------+
           │                                          │
           ▼                                          ▼
+-----------------------+                  +-----------------------+
|    OpenAI Provider    |                  |    Gemini Provider    |
+-----------------------+                  +-----------------------+
           │                                          │
           +--------------------+---------------------+
                                │
                                ▼
+-------------------------------------------------------------------------+
|                        Post-Request Settlement                          |
|  1. Actual Usage Validation & Cost Calculation (INR)                    |
|  2. Budget Settlement & Usage Recording                                 |
|  3. Semantic Cache Storage                                              |
|  4. Real-Time Observability Metrics                                     |
+-------------------------------------------------------------------------+
```

---

## 💾 Database Design & Multi-Tenancy

- **Teams**: Stores team metadata, active status, token budgets, INR monthly spending budgets, and RPM limits.
- **Usage Records**: Tracks granular execution details (team, provider, model, tokens, INR cost, latency, status).
- **Semantic Cache Entries**: Stores embedded prompt hashes and response JSON with vector indexing and TTL expiration.
- **Prompt Registry & Evaluations**: Maintains prompt templates, versioning, datasets, test cases, and evaluation results.
- **Mock Orders & Refund Decisions**: Powers the Tomato Refund Resolution Agent reference application.

---

## 🛡️ Security & Tenant Isolation

- **API Key Hashing**: API keys are securely stored using cryptographic hashing.
- **Tenant Isolation**: Every request and cache lookup is strictly scoped by `team_id`, ensuring Team A cannot access Team B's data or cache.
- **No Secret Leaks**: Provider API keys remain strictly server-side and are never exposed to frontend clients.
