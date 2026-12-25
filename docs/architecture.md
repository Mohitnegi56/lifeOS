# LifeOS AI Architecture

LifeOS AI is a full-stack personal operating system combining productivity management, personal finance tracking, learning analytics, local RAG knowledge retrieval, and a LangGraph-orchestrated multi-agent assistant.

## High-Level Components

```mermaid
flowchart LR
    Browser["React + Vite Frontend"] -->|HTTP /api/v1| Nginx["Nginx Reverse Proxy"]
    Nginx --> API["FastAPI Backend"]
    API --> PG["PostgreSQL + pgvector"]
    API --> ML["Local ML Engine\n(Naive Bayes, Linear Trend, Clustering, Recommendations)"]
    API --> RAG["Local Embeddings\n(FastEmbed BAAI/bge-small-en-v1.5)"]
    API --> LG["LangGraph Supervisor\n(StateGraph)"]
    LG --> Tools["Domain Tools\n(Tasks, Finance, Learning, Knowledge)"]
    LG --> Groq["Optional Groq LLM\n(Tool Calling)"]
    API --> Scheduler["Background Reminder Scheduler\n(SMTP)"]
    API --> Metrics["Prometheus /metrics"]
```

## Backend (`backend/app/`)

- **API Layer (`api/v1/`)**: FastAPI routers for authentication, tasks, learning, finance, knowledge, assistant, analytics, and health probes.
- **Middleware (`main.py`)**:
  - Request ID generation and structured access logging (`lifeos.access`).
  - Sliding-window rate limiting (stricter limits on `/api/v1/auth/login` and `/api/v1/auth/register`).
  - Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store`, and `Strict-Transport-Security` in production).
  - Configurable CORS allowlist (wildcards stripped in production).
  - Prometheus-compatible `/metrics` endpoint.
- **Agentic AI (`agents/`)**:
  - Implemented as a real **LangGraph `StateGraph`** in `graph.py`.
  - Conditional routing from `classify` to `groq_agent`, `propose_expense`, `propose_task`, or the cyclic multi-agent loop (`tasks_agent` → `finance_agent` → `learning_agent` → `knowledge_agent` → `synthesize`).
  - Every mutating action is persisted as an `AgentApproval` record and requires explicit user approval before modifying workspace data.
- **Local ML & Evaluation (`ml/`)**:
  - Expense categorization: user-scoped Naive Bayes model with keyword fallback.
  - Spending forecast: linear trend over 6-month history with walk-forward MAE backtesting.
  - Productivity clustering: k-means-like clustering over 30-day completed tasks and study minutes, evaluated via silhouette score, inertia, and cluster balance ratio.
  - Learning recommendations: priority-ranked rules (overdue revisions → low quiz scores → active topics), evaluated via overdue coverage, low-score coverage, priority-order validity, diversity, and actionable ratio.
- **Knowledge RAG (`rag/`)**:
  - Extracts UTF-8 TXT and text-based PDF files, chunks with overlap, embeds locally via FastEmbed (`BAAI/bge-small-en-v1.5`), and searches via PostgreSQL `pgvector` cosine distance.
- **Database (`models/`, `migrations/`)**:
  - SQLAlchemy 2.x ORM with Alembic migrations targeting PostgreSQL 16 + `pgvector`.

## Frontend (`frontend/src/`)

- **React 19 + TypeScript + Vite + Tailwind CSS v4**.
- **Pages**: Dashboard (tasks + personal analytics + all 4 ML evaluations), Tasks, Schedule, Learning, Finance, Knowledge, AI Assistant (with approval UI), Settings (profile, local preferences, session security), and Login.
- **Responsive Layout**: Collapsible mobile sidebar drawer (`lg:hidden` backdrop + `lg:pl-64` shell), responsive CSS grids across workspace pages, and Nginx reverse proxy with security headers in container builds.
