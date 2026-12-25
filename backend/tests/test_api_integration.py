import asyncio
import unittest
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.config import settings
from app.database import Base
from app.main import app, reset_rate_limiter
from app.models.document_chunk import DocumentChunk


class ApiIntegrationTests(unittest.TestCase):
    def setUp(self):
        reset_rate_limiter()
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.session_factory = sessionmaker(bind=self.engine)
        Base.metadata.create_all(
            self.engine,
            tables=[
                table for table in Base.metadata.sorted_tables
                if table is not DocumentChunk.__table__
            ],
        )

        def override_get_db():
            with self.session_factory() as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db

        async def idle_scheduler():
            await asyncio.Event().wait()

        self.scheduler_patch = patch("app.main.run_reminder_scheduler", idle_scheduler)
        self.scheduler_patch.start()
        self.client_context = TestClient(app)
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        app.dependency_overrides.clear()
        self.scheduler_patch.stop()
        self.engine.dispose()

    def _register_and_login(self, email: str = "integration@example.com") -> dict[str, str]:
        registration = self.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Integration User",
                "email": email,
                "password": "integration-password",
            },
        )
        self.assertEqual(registration.status_code, 201, registration.text)
        login = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": email,
                "password": "integration-password",
            },
        )
        self.assertEqual(login.status_code, 200, login.text)
        token = login.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def test_auth_finance_classification_and_analytics_flow(self):
        liveness = self.client.get("/api/v1/health/live")
        self.assertEqual(liveness.status_code, 200)
        self.assertTrue(liveness.headers.get("X-Request-ID"))
        self.assertEqual(liveness.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(liveness.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(liveness.headers.get("Cache-Control"), "no-store")
        self.assertEqual(
            self.client.get("/api/v1/health/ready").status_code,
            200,
        )

        unauthenticated = self.client.get("/api/v1/analytics/dashboard")
        self.assertIn(unauthenticated.status_code, {401, 403})

        headers = self._register_and_login()
        profile = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(profile.status_code, 200, profile.text)
        self.assertEqual(profile.json()["email"], "integration@example.com")

        for index, (title, category) in enumerate(
            [
                ("Coffee shop latte", "Dining"),
                ("Cafe lunch", "Dining"),
                ("Restaurant dinner", "Dining"),
                ("Grocery store", "Groceries"),
                ("Supermarket produce", "Groceries"),
                ("Market groceries", "Groceries"),
            ],
            start=1,
        ):
            response = self.client.post(
                "/api/v1/finance/expenses",
                headers=headers,
                json={
                    "title": title,
                    "amount": str(Decimal(index)),
                    "category": category,
                    "transaction_type": "expense",
                    "transaction_date": date.today().isoformat(),
                },
            )
            self.assertEqual(response.status_code, 201, response.text)

        classification = self.client.post(
            "/api/v1/finance/classify",
            headers=headers,
            json={"title": "Coffee shop espresso"},
        )
        self.assertEqual(classification.status_code, 200, classification.text)
        self.assertEqual(classification.json()["category"], "Dining")
        self.assertEqual(classification.json()["source"], "personalized_model")

        analytics = self.client.get("/api/v1/analytics/dashboard", headers=headers)
        self.assertEqual(analytics.status_code, 200, analytics.text)
        model_eval = analytics.json()["model_evaluation"]
        self.assertEqual(analytics.json()["spending_forecast"]["status"], "insufficient_history")
        self.assertEqual(model_eval["expense_categorization"]["training_samples"], 6)
        self.assertIn("productivity_clustering", model_eval)
        self.assertIn("learning_recommendations", model_eval)

    def test_tasks_learning_assistant_approval_and_metrics_flow(self):
        headers = self._register_and_login(email="workflow@example.com")

        # Tasks create & complete
        task_resp = self.client.post(
            "/api/v1/tasks/",
            headers=headers,
            json={"title": "Finish report", "priority": "high"},
        )
        self.assertEqual(task_resp.status_code, 201, task_resp.text)
        task_id = task_resp.json()["id"]
        patch_resp = self.client.patch(
            f"/api/v1/tasks/{task_id}",
            headers=headers,
            json={"status": "completed"},
        )
        self.assertEqual(patch_resp.status_code, 200, patch_resp.text)

        # Learning topic, session, and overdue revision
        topic_resp = self.client.post(
            "/api/v1/learning/topics",
            headers=headers,
            json={"title": "Graph Algorithms", "subject": "CS"},
        )
        self.assertEqual(topic_resp.status_code, 201, topic_resp.text)
        topic_id = topic_resp.json()["id"]
        session_resp = self.client.post(
            f"/api/v1/learning/topics/{topic_id}/sessions",
            headers=headers,
            json={
                "session_date": date.today().isoformat(),
                "duration_minutes": 45,
                "notes": "BFS and DFS",
            },
        )
        self.assertEqual(session_resp.status_code, 201, session_resp.text)
        revision_resp = self.client.post(
            f"/api/v1/learning/topics/{topic_id}/revisions",
            headers=headers,
            json={"scheduled_for": (date.today() - timedelta(days=1)).isoformat()},
        )
        self.assertEqual(revision_resp.status_code, 201, revision_resp.text)

        # Assistant conversation + LangGraph overview + approval workflow
        conv_resp = self.client.post(
            "/api/v1/assistant/conversations",
            headers=headers,
            json={"title": "Integration chat"},
        )
        self.assertEqual(conv_resp.status_code, 201, conv_resp.text)
        conv_id = conv_resp.json()["id"]

        with patch("app.agents.graph.settings.GROQ_API_KEY", None), patch(
            "app.agents.supervisor.settings.GROQ_API_KEY", None
        ):
            overview = self.client.post(
                f"/api/v1/assistant/conversations/{conv_id}/messages",
                headers=headers,
                json={"content": "Give me a workspace overview"},
            )
            self.assertEqual(overview.status_code, 200, overview.text)
            self.assertEqual(overview.json()["agents"], ["tasks", "finance", "learning"])

            proposal = self.client.post(
                f"/api/v1/assistant/conversations/{conv_id}/messages",
                headers=headers,
                json={"content": "create task: Review pull request"},
            )
            self.assertEqual(proposal.status_code, 200, proposal.text)
            approval_id = proposal.json()["pending_approval_id"]
            self.assertIsNotNone(approval_id)

        approvals = self.client.get("/api/v1/assistant/approvals", headers=headers)
        self.assertEqual(approvals.status_code, 200)
        self.assertEqual(len(approvals.json()), 1)

        approved = self.client.post(
            f"/api/v1/assistant/approvals/{approval_id}",
            headers=headers,
            json={"decision": "approve"},
        )
        self.assertEqual(approved.status_code, 200, approved.text)
        self.assertEqual(approved.json()["status"], "approved")

        # Analytics now includes learning recommendation evaluation
        analytics = self.client.get("/api/v1/analytics/dashboard", headers=headers)
        self.assertEqual(analytics.status_code, 200, analytics.text)
        rec_eval = analytics.json()["model_evaluation"]["learning_recommendations"]
        self.assertTrue(rec_eval["available"])
        self.assertTrue(rec_eval["priority_order_valid"])

        # Metrics endpoint exposes Prometheus counters
        metrics = self.client.get("/metrics")
        self.assertEqual(metrics.status_code, 200)
        self.assertIn("lifeos_http_requests_total", metrics.text)

    def test_auth_rate_limit_returns_429(self):
        with patch.object(settings, "AUTH_RATE_LIMIT_REQUESTS_PER_MINUTE", 2):
            reset_rate_limiter()
            for _ in range(2):
                resp = self.client.post(
                    "/api/v1/auth/login",
                    json={"email": "nobody@example.com", "password": "wrong"},
                )
                self.assertEqual(resp.status_code, 401)
            limited = self.client.post(
                "/api/v1/auth/login",
                json={"email": "nobody@example.com", "password": "wrong"},
            )
            self.assertEqual(limited.status_code, 429)
            self.assertTrue(limited.headers.get("Retry-After"))


if __name__ == "__main__":
    unittest.main()
