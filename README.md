## Learning Hub and Finance Manager

Apply database migrations from the `backend` directory before starting the
backend:

```powershell
cd backend
alembic upgrade head
```

The Learning Hub stores topics, study sessions, revision schedules, generated
quizzes, and quiz attempts. Quiz generation uses Groq. Add a Groq API key to the
repository-root `.env` file to enable it:

```env
GROQ_API_KEY=your-groq-api-key
GROQ_MODEL=llama-3.3-70b-versatile
```

Quiz requests send the selected topic title, subject, and description to Groq.
Do not commit API keys.

The Finance Manager stores expenses and income, classifies uncategorized
transactions with local keyword rules, supports per-category monthly budgets,
and reports monthly totals and spending breakdowns. Its charts and reports use
the selected month in the Finance page.

## Knowledge Hub and Agentic AI

The Knowledge Hub accepts UTF-8 TXT and text-based PDF uploads (10 MB/250-page
limits). It stores extracted text and overlapping chunks in PostgreSQL. Chunk
embeddings are generated locally on the first upload using FastEmbed and the
`BAAI/bge-small-en-v1.5` model; model files are downloaded once and cached on
the machine. Scanned PDFs require OCR before they can be indexed.

Knowledge retrieval uses PostgreSQL's `pgvector` extension (cosine distance).
Install the pgvector extension for the installed PostgreSQL server before
running the database migrations:

```powershell
cd backend
alembic upgrade head
```

The Knowledge Hub can return retrieved passages with their document names
without a Groq key. If `GROQ_API_KEY` is configured, it can synthesize
source-cited answers using Groq; the retrieved passages and source metadata
remain in the user's own database.

When `GROQ_API_KEY` is configured, the Agentic AI supervisor uses Groq tool
calling to route requests to task, finance, learning, and knowledge tools. It
can summarize workspace progress, search uploaded documents, and propose tasks,
expenses, or learning topics. Every write proposal requires explicit approval
in the assistant screen; unsupported write actions are not executed.

Conversations are stored per user. The current message and up to eight recent
user messages are sent to Groq for routing. Database tool results are formatted
locally and are not sent back to Groq. Do not include passwords or API keys in
assistant messages. Restart the backend after changing `GROQ_API_KEY`.

## Task email reminders

Configure SMTP in the repository-root `.env` file to send task reminders:

```env
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=your-smtp-username
SMTP_PASSWORD=your-smtp-password
SMTP_FROM_EMAIL=lifeos@example.com
SMTP_USE_TLS=true
REMINDER_POLL_SECONDS=60
```

Do not commit SMTP credentials. In the task form, enable **Email me 15 minutes
before the deadline** for any task that has a deadline. The backend checks for
reminders once per minute by default; reminders are sent to the task owner's
registered email address. When SMTP is not configured, reminders remain disabled
and the backend logs which configuration is missing. Restart the backend after
changing SMTP settings.

## Week 7 – ML and Analytics

The authenticated `GET /api/v1/analytics/dashboard` endpoint powers the
Dashboard's personal insights. It includes a six-month spending forecast, recent
productivity clusters, learning recommendations, and per-user model evaluation.

Expense categorization learns a local Naive Bayes model from manually selected
expense categories. At least six user-labeled examples across two categories are
needed before the personal model is used; until then the existing local keyword
rules are the fallback. Model evaluation uses a chronological holdout and is
shown after enough labeled examples are available. Model-generated labels are
not recycled as training labels.

The forecast uses a simple trend over recent monthly spending, not financial
advice. It is shown after spending is recorded in at least three different
months; forecast backtesting requires four months. Productivity clustering uses
completed-task counts and study-session minutes from the last 30 days.
Recommendations use the user's own revision schedules, learning progress, and
quiz results. Sparse histories are reported as insufficient rather than
presented as confident predictions.

## Week 8 – Testing and Production

Run backend and API integration tests from `backend`:

```powershell
python -m unittest discover -s tests -v
```

Run the frontend type-check/build from `frontend`:

```powershell
npm ci
npm run build
```

The backend defaults to `DEBUG=false`. Debug mode and SQL statement logging are
enabled only when `APP_ENV=development` and `DEBUG=true`; do not enable these in
production. Access logs include a generated request ID, route, status, and
duration, but not request bodies, query strings, or authorization tokens.
`/api/v1/health/live` is a liveness probe and `/api/v1/health/ready` checks the
database connection.

The Docker Compose stack uses PostgreSQL with pgvector, runs migrations before
starting the API, persists PostgreSQL and embedding caches, and binds host ports
to loopback:

```powershell
docker compose up --build -d
```

Set strong `DB_PASSWORD` and `JWT_SECRET_KEY` values in the ignored repository
root `.env` first. The web app is at `http://localhost:8080`; API and PostgreSQL
are available on `http://localhost:8000` and `localhost:5434`. Do not remove the
named database volume to fix credentials. A previously initialized PostgreSQL
volume does not rotate its database user's password when the Compose
environment changes; rotate that role deliberately after backing up its data.

GitHub Actions runs backend tests, frontend tests/build, full PostgreSQL + pgvector
API integration flows, Compose validation, and container builds for pushes and
pull requests. Pushing a `v*` tag publishes backend and frontend images to
GitHub Container Registry. A cloud deployment blueprint (`deploy/render.yaml`)
along with Prometheus scraping (`deploy/prometheus.yml`), alert rules
(`deploy/alerts.yml`), and a Grafana dashboard (`deploy/grafana-dashboard.json`)
are included; see `docs/deployment_and_operations.md` and
`docs/security_review.md` for details.