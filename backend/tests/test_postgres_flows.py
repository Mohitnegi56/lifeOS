import asyncio
import os
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import engine
from app.main import app, reset_rate_limiter


@unittest.skipUnless(
    os.getenv("RUN_POSTGRES_TESTS") == "1",
    "Set RUN_POSTGRES_TESTS=1 with a PostgreSQL + pgvector DATABASE_URL to run.",
)
class PostgresEndToEndTests(unittest.TestCase):
    def setUp(self):
        reset_rate_limiter()

        async def idle_scheduler():
            await asyncio.Event().wait()

        self.scheduler_patch = patch("app.main.run_reminder_scheduler", idle_scheduler)
        self.scheduler_patch.start()
        self.client_context = TestClient(app)
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        self.scheduler_patch.stop()

    def test_full_postgres_and_pgvector_api_flow(self):
        with engine.connect() as connection:
            distance = connection.execute(
                text("SELECT '[1,2]'::vector <=> '[1,2]'::vector")
            ).scalar_one()
            self.assertEqual(distance, 0)

        email = "pg-e2e@example.com"
        reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Postgres E2E User",
                "email": email,
                "password": "pg-e2e-password",
            },
        )
        self.assertIn(reg.status_code, {201, 409}, reg.text)
        login = self.client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "pg-e2e-password"},
        )
        self.assertEqual(login.status_code, 200, login.text)
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # Auth profile
        me = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(me.status_code, 200, me.text)

        # Tasks flow
        task = self.client.post(
            "/api/v1/tasks/",
            headers=headers,
            json={"title": "Verify Postgres E2E", "priority": "high"},
        )
        self.assertEqual(task.status_code, 201, task.text)

        # Finance flow
        expense = self.client.post(
            "/api/v1/finance/expenses",
            headers=headers,
            json={
                "title": "PostgreSQL test lunch",
                "amount": "14.50",
                "category": "Dining",
                "transaction_type": "expense",
                "transaction_date": date.today().isoformat(),
            },
        )
        self.assertEqual(expense.status_code, 201, expense.text)

        # Learning flow
        topic = self.client.post(
            "/api/v1/learning/topics",
            headers=headers,
            json={"title": "pgvector Indexing", "subject": "Databases"},
        )
        self.assertEqual(topic.status_code, 201, topic.text)
        topic_id = topic.json()["id"]
        self.assertEqual(
            self.client.post(
                f"/api/v1/learning/topics/{topic_id}/revisions",
                headers=headers,
                json={"scheduled_for": (date.today() - timedelta(days=1)).isoformat()},
            ).status_code,
            201,
        )

        # Knowledge upload (mocked embeddings to avoid model download in CI)
        with patch("app.rag.ingestion.embed_texts", return_value=[[0.1] * 384]), patch(
            "app.rag.retrieval.embed_texts", return_value=[[0.1] * 384]
        ):
            upload = self.client.post(
                "/api/v1/knowledge/documents",
                headers=headers,
                files={"file": ("notes.txt", b"PostgreSQL pgvector stores embeddings.", "text/plain")},
            )
            self.assertEqual(upload.status_code, 201, upload.text)
            ask = self.client.post(
                "/api/v1/knowledge/ask",
                headers=headers,
                json={"question": "Where are embeddings stored?"},
            )
            self.assertEqual(ask.status_code, 200, ask.text)
            self.assertGreaterEqual(len(ask.json()["sources"]), 1)

        # Assistant + LangGraph + approval
        conv = self.client.post(
            "/api/v1/assistant/conversations",
            headers=headers,
            json={"title": "PG Assistant"},
        )
        self.assertEqual(conv.status_code, 201, conv.text)
        with patch("app.agents.graph.settings.GROQ_API_KEY", None), patch(
            "app.agents.supervisor.settings.GROQ_API_KEY", None
        ):
            turn = self.client.post(
                f"/api/v1/assistant/conversations/{conv.json()['id']}/messages",
                headers=headers,
                json={"content": "Give me a workspace overview"},
            )
            self.assertEqual(turn.status_code, 200, turn.text)
            self.assertEqual(turn.json()["agents"], ["tasks", "finance", "learning"])

        # Analytics dashboard
        analytics = self.client.get("/api/v1/analytics/dashboard", headers=headers)
        self.assertEqual(analytics.status_code, 200, analytics.text)
        model_eval = analytics.json()["model_evaluation"]
        self.assertIn("productivity_clustering", model_eval)
        self.assertIn("learning_recommendations", model_eval)


if __name__ == "__main__":
    unittest.main()
