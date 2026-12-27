# Tomato AI Platform – The LLM Gateway 40 Teams Ship On

Welcome to **Tomato AI Platform**, a centralized, secure, multi-tenant AI infrastructure gateway built for 40+ product teams.

---

## 🚀 Product Overview & Problem Statement

Today, different teams integrate AI models independently, resulting in scattered API keys, uncontrolled spending, provider downtime interruptions, and compliance risks.

Tomato solves these issues through a centralized gateway that manages:
- **Authentication & Isolation**: Secure team API keys with per-team budgets and strict data isolation.
- **Model Routing & Resilience**: Intelligent routing (`cheapest`, `fastest`, `quality`), automatic fallback, jittered retries, and circuit breakers.
- **Multi-Tenant Budgets & Rate Limiting**: Atomic database updates for token and INR spending alongside Redis-backed RPM enforcement.
- **Semantic Caching**: Embedding-based PostgreSQL (`pgvector`) caching with TTL to eliminate redundant token consumption.
- **AI Guardrails**: Automated PII redaction (email, phone, Aadhaar, PAN) and restricted-topic filtering.
- **Prompt Registry & Evaluations**: Centralized prompt templates, versioning, promotion, and test dataset evaluations.
- **Observability**: Real-time aggregated telemetry on requests, tokens, latencies, and INR spending.
- **Reference Application (Refund Agent)**: Demonstrates secure integration where business rules govern eligibility and Tomato handles LLM explanations.

---

## 🛠️ Technology Stack

- **Backend**: Python 3.12, FastAPI, Pydantic, SQLAlchemy, PostgreSQL (`pgvector`), Redis, OpenAI SDK, Google GenAI SDK, HTTPX, Pytest.
- **Frontend**: React, Vite, Tailwind CSS, Axios, Lucide Icons.
- **Infrastructure**: Docker Compose.

---

## ⚙️ Environment Setup & Quick Start

1. **Clone & Configure Environment**:
   Copy `.env.example` to `.env` and configure your keys:
   ```bash
   cp .env.example .env
   ```

2. **Start Infrastructure (PostgreSQL & Redis)**:
   ```bash
   docker-compose up -d
   ```

3. **Initialize Database Tables**:
   ```bash
   python -m backend.app.database.init_db
   ```

4. **Run Backend API**:
   ```bash
   uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
   ```

5. **Run Frontend Dashboard**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

---

## 🧪 Testing

Run the complete automated test suite using pytest:
```bash
python -m pytest backend/tests
```
*(All 88 automated tests pass successfully)*
