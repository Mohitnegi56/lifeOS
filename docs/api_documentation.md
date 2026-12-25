# LifeOS AI API Documentation

Base URL: `/api/v1`

Authentication: Bearer JWT returned by `POST /api/v1/auth/login` (`Authorization: Bearer <token>`).

## Health & Observability

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | No | Service health summary. |
| `GET` | `/api/v1/health/live` | No | Liveness probe. |
| `GET` | `/api/v1/health/ready` | No | Readiness probe (verifies database connectivity). |
| `GET` | `/api/v1/health/database` | No | Database connection check. |
| `GET` | `/metrics` | No | Prometheus metrics (`requests_total`, `4xx`, `5xx`, `429`, average latency). |

## Authentication (`/auth`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register` | No | Register a new user account. |
| `POST` | `/api/v1/auth/login` | No | Authenticate and receive a bearer JWT. |
| `GET` | `/api/v1/auth/me` | Yes | Return the authenticated user's profile. |

## Tasks (`/tasks`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/tasks/` | Yes | List tasks for the current user. |
| `POST` | `/api/v1/tasks/` | Yes | Create a task (optional deadline and email reminder). |
| `PATCH` | `/api/v1/tasks/{task_id}` | Yes | Update task status, priority, schedule, or reminder fields. |
| `DELETE` | `/api/v1/tasks/{task_id}` | Yes | Delete a task. |

## Learning Hub (`/learning`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/learning/progress` | Yes | Aggregate topic completion, study minutes, and quiz scores. |
| `GET` | `/api/v1/learning/revisions` | Yes | List scheduled revisions. |
| `GET` | `/api/v1/learning/topics` | Yes | List learning topics. |
| `POST` | `/api/v1/learning/topics` | Yes | Create a learning topic. |
| `GET` | `/api/v1/learning/topics/{topic_id}` | Yes | Fetch a single topic. |
| `PATCH` | `/api/v1/learning/topics/{topic_id}` | Yes | Update a learning topic. |
| `DELETE` | `/api/v1/learning/topics/{topic_id}` | Yes | Delete a learning topic. |
| `GET` | `/api/v1/learning/topics/{topic_id}/sessions` | Yes | List study sessions for a topic. |
| `POST` | `/api/v1/learning/topics/{topic_id}/sessions` | Yes | Log a study session. |
| `POST` | `/api/v1/learning/topics/{topic_id}/revisions` | Yes | Schedule a revision. |

## Finance Manager (`/finance`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/finance/expenses` | Yes | Record an expense or income transaction. |
| `GET` | `/api/v1/finance/expenses` | Yes | List transactions. |
| `POST` | `/api/v1/finance/classify` | Yes | Classify a transaction title using the user's Naive Bayes model or keyword rules. |
| `GET` | `/api/v1/finance/budgets` | Yes | Get monthly category budgets and spending totals. |
| `PUT/POST` | `/api/v1/finance/budgets` | Yes | Create or update a category budget. |
| `GET` | `/api/v1/finance/report` | Yes | Get monthly income, expense, net, and category breakdown. |

## Knowledge Hub (`/knowledge`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/knowledge/documents` | Yes | List uploaded documents. |
| `POST` | `/api/v1/knowledge/documents` | Yes | Upload a UTF-8 `.txt` or text-based `.pdf` file and index chunks with pgvector. |
| `DELETE` | `/api/v1/knowledge/documents/{document_id}` | Yes | Delete a document and its chunks. |
| `POST` | `/api/v1/knowledge/ask` | Yes | Retrieve cited passages (and optional Groq synthesis) for `{"question": "..."}`. |

## Agentic AI Assistant (`/assistant`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/assistant/conversations` | Yes | List user conversations. |
| `POST` | `/api/v1/assistant/conversations` | Yes | Create a new conversation. |
| `GET` | `/api/v1/assistant/conversations/{conversation_id}/messages` | Yes | List conversation messages. |
| `POST` | `/api/v1/assistant/conversations/{conversation_id}/messages` | Yes | Run the LangGraph supervisor for a user turn. |
| `GET` | `/api/v1/assistant/approvals` | Yes | List pending approval requests. |
| `POST` | `/api/v1/assistant/approvals/{approval_id}` | Yes | Approve or reject a staged write proposal. |

## Analytics (`/analytics`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/analytics/dashboard` | Yes | Return spending forecast, productivity clusters, learning recommendations, and evaluation metrics for all four ML/analytics components. |

## Standard Response Headers

- `X-Request-ID`: Unique identifier for log correlation.
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()`
- `Cache-Control: no-store` (for `/api/` responses)
- `Retry-After` (returned with HTTP `429` when rate limited)
