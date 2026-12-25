# Deployment and Operations Guide

## Cloud Deployment Target

A ready-to-use Render blueprint is provided at [deploy/render.yaml](../deploy/render.yaml):

- **`lifeos-backend`**: Docker web service built from `backend/Dockerfile`, health-checked at `/api/v1/health/ready`, configured with `APP_ENV=production`, `DEBUG=false`, rate limiting, and `/metrics`.
- **`lifeos-frontend`**: Docker web service built from `frontend/Dockerfile` serving the SPA through hardened Nginx.
- **`lifeos-postgres`**: Managed PostgreSQL 16 database (`lifeos_db`). Ensure the `pgvector` extension is enabled before running `alembic upgrade head`.

Before deploying, set required environment secrets in the hosting dashboard: `CORS_ORIGINS`, optional `GROQ_API_KEY`, and optional `SMTP_*` settings.

## Release Process

1. Push changes to `main` or open a pull request — GitHub Actions (`.github/workflows/ci.yml`) validates backend unit/integration tests, frontend typecheck/build, full PostgreSQL + `pgvector` API flows, Compose config, and container builds.
2. Tag a release (`git tag v1.0.0 && git push origin v1.0.0`) to publish versioned backend and frontend images to GitHub Container Registry (`ghcr.io`).
3. Deploy the tagged images to the cloud target and run `alembic upgrade head`.

## Monitoring, Alerting & Dashboards

- **Metrics Endpoint**: `GET /metrics` exposes Prometheus-format counters and gauges:
  - `lifeos_http_requests_total`
  - `lifeos_http_requests_4xx_total`
  - `lifeos_http_requests_5xx_total`
  - `lifeos_rate_limited_requests_total`
  - `lifeos_http_request_duration_ms_sum`
  - `lifeos_http_request_duration_ms_avg`
- **Prometheus Scrape Config**: [deploy/prometheus.yml](../deploy/prometheus.yml)
- **Alert Rules**: [deploy/alerts.yml](../deploy/alerts.yml) (API down, 5xx error rate > 5%, avg latency > 1000 ms, 429 rate-limit spike).
- **Grafana Dashboard**: Import [deploy/grafana-dashboard.json](../deploy/grafana-dashboard.json).

## Health Checks

- Liveness: `GET /api/v1/health/live`
- Readiness: `GET /api/v1/health/ready`
