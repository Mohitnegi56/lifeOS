import json
import unittest
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.agents.graph import build_supervisor_graph, run_graph
from app.agents.state import AgentState
from app.agents.supervisor import route_message, run_supervisor
from app.api.v1.assistant import resolve_approval
from app.ml.expense_classifier import classify_expense
from app.database import Base
from app.models.agent_approval import AgentApproval
from app.models.conversation import Conversation
from app.models.conversation_message import ConversationMessage
from app.models.expense import Expense
from app.models.learning_quiz import LearningQuiz
from app.models.task import Task
from app.models.user import User
from app.schemas.finance import ExpenseCreate, MonthlyBudgetUpsert
from app.schemas.learning import LearningCreate, LearningSessionCreate, RevisionCreate
from app.schemas.assistant import ApprovalDecision
from app.rag.chunking import chunk_text
from app.rag.ingestion import DocumentIngestionError, process_upload
from app.services import analytics_service, finance_service, learning_service
from app.services.learning_service import grade_quiz_answers
from app.ml.evaluation import (
    evaluate_expense_classifier,
    evaluate_learning_recommendations,
    evaluate_productivity_clustering,
)
from app.ml.expense_classifier import predict_expense_category
from app.ml.productivity_clustering import cluster_productivity_days
from app.ml.recommendations import recommend_learning_actions
from app.ml.spending_forecast import (
    evaluate_spending_forecast,
    forecast_monthly_spending,
)


class ExpenseClassificationTests(unittest.TestCase):
    def test_classifies_using_title_and_notes(self):
        self.assertEqual(classify_expense("Monthly bill", "electricity"), "Utilities")
        self.assertEqual(classify_expense("Unknown purchase"), "Other")


class QuizScoringTests(unittest.TestCase):
    def setUp(self):
        self.questions = [
            {"choices": ["A", "B", "C", "D"], "correct_answer": 2},
            {"choices": ["A", "B", "C", "D"], "correct_answer": 0},
        ]

    def test_counts_only_correct_answers(self):
        self.assertEqual(grade_quiz_answers(self.questions, [2, 1]), 1)

    def test_rejects_missing_or_out_of_range_answers(self):
        with self.assertRaises(ValueError):
            grade_quiz_answers(self.questions, [2])
        with self.assertRaises(ValueError):
            grade_quiz_answers(self.questions, [2, 4])
        with self.assertRaises(ValueError):
            grade_quiz_answers([], [])


class SettingsSecurityTests(unittest.TestCase):
    def test_debug_is_opt_in_and_only_enabled_in_development(self):
        required = {
            "_env_file": None,
            "DB_PASSWORD": "test-password",
            "jwt_secret_key": "test-secret",
        }

        defaults = Settings(**required)
        production = Settings(**required, APP_ENV="production", DEBUG=True)
        development = Settings(**required, APP_ENV="development", DEBUG=True)

        self.assertFalse(defaults.DEBUG)
        self.assertFalse(defaults.debug_enabled)
        self.assertFalse(production.debug_enabled)
        self.assertTrue(development.debug_enabled)

    def test_production_cors_strips_wildcard_origin(self):
        production = Settings(
            _env_file=None,
            DB_PASSWORD="test-password",
            jwt_secret_key="test-secret",
            APP_ENV="production",
            CORS_ORIGINS="*,https://lifeos.example.com",
        )
        self.assertEqual(production.cors_origins_list, ["https://lifeos.example.com"])


class AnalyticsModelTests(unittest.TestCase):
    def test_spending_forecast_and_walk_forward_evaluation(self):
        history = [
            ("2026-01", 100.0),
            ("2026-02", 150.0),
            ("2026-03", 200.0),
            ("2026-04", 250.0),
            ("2026-05", 300.0),
        ]

        forecast = forecast_monthly_spending(history)
        evaluation = evaluate_spending_forecast(history)

        self.assertEqual(forecast["forecast_month"], "2026-06")
        self.assertEqual(forecast["forecast_amount"], 350.0)
        self.assertEqual(forecast["method"], "linear_trend")
        self.assertEqual(evaluation["mae"], 0.0)
        self.assertEqual(evaluation["backtest_months"], 2)

    def test_personalized_category_model_has_holdout_evaluation(self):
        examples = [
            ("Cafe coffee", "latte", "Dining"),
            ("Restaurant meal", "dinner", "Dining"),
            ("Coffee shop", "espresso", "Dining"),
            ("Grocery store", "produce", "Groceries"),
            ("Supermarket", "fruit", "Groceries"),
            ("Market groceries", "vegetables", "Groceries"),
            ("Cafe lunch", "sandwich", "Dining"),
            ("Food delivery", "takeout", "Dining"),
            ("Grocery market", "fresh food", "Groceries"),
            ("Supermarket produce", "apples", "Groceries"),
        ]

        evaluation = evaluate_expense_classifier(examples)
        fallback = predict_expense_category("Unknown item", None, examples[:2])

        self.assertTrue(evaluation["available"])
        self.assertEqual(evaluation["training_samples"], 8)
        self.assertEqual(evaluation["evaluation_samples"], 2)
        self.assertEqual(fallback["source"], "keyword_rules")

    def test_productivity_clustering_and_learning_recommendations(self):
        today = date.today()
        activity = [
            (today - timedelta(days=6), 0, 0),
            (today - timedelta(days=5), 0, 0),
            (today - timedelta(days=4), 1, 25),
            (today - timedelta(days=3), 1, 30),
            (today - timedelta(days=2), 4, 120),
            (today - timedelta(days=1), 5, 150),
        ]

        clusters = cluster_productivity_days(activity)
        recommendations = recommend_learning_actions(
            [{"title": "Statistics", "status": "in_progress", "progress": 30}],
            [{"title": "Statistics", "scheduled_for": today - timedelta(days=1)}],
            [{"title": "Statistics", "average_score": 55}],
            today,
        )

        self.assertEqual(clusters["status"], "ready")
        self.assertEqual(clusters["sample_days"], 6)
        self.assertEqual(clusters["clusters"][-1]["label"], "High activity")
        self.assertEqual(
            [recommendation["kind"] for recommendation in recommendations],
            ["revision", "quiz", "topic"],
        )

        cluster_eval = evaluate_productivity_clustering(activity)
        self.assertTrue(cluster_eval["available"])
        self.assertEqual(cluster_eval["sample_days"], 6)
        self.assertGreaterEqual(cluster_eval["cluster_count"], 2)
        self.assertIsNotNone(cluster_eval["silhouette_score"])
        self.assertGreater(cluster_eval["silhouette_score"], 0.0)
        self.assertGreaterEqual(cluster_eval["inertia"], 0.0)
        self.assertGreater(cluster_eval["balance_ratio"], 0.0)

        rec_eval = evaluate_learning_recommendations(
            [{"title": "Statistics", "status": "in_progress", "progress": 30}],
            [{"title": "Statistics", "scheduled_for": today - timedelta(days=1)}],
            [{"title": "Statistics", "average_score": 55}],
            today,
            recommendations=recommendations,
        )
        self.assertTrue(rec_eval["available"])
        self.assertEqual(rec_eval["recommendation_count"], 3)
        self.assertEqual(rec_eval["overdue_coverage"], 1.0)
        self.assertEqual(rec_eval["low_score_coverage"], 1.0)
        self.assertTrue(rec_eval["priority_order_valid"])
        self.assertEqual(rec_eval["diversity_score"], 1.0)
        self.assertEqual(rec_eval["actionable_ratio"], 1.0)

    def test_clustering_and_recommendation_evaluation_handle_sparse_data(self):
        today = date.today()
        sparse_activity = [(today, 0, 0), (today - timedelta(days=1), 0, 0)]
        cluster_eval = evaluate_productivity_clustering(sparse_activity)
        self.assertFalse(cluster_eval["available"])
        self.assertIsNone(cluster_eval["silhouette_score"])

        rec_eval = evaluate_learning_recommendations([], [], [], today)
        self.assertFalse(rec_eval["available"])
        self.assertEqual(rec_eval["recommendation_count"], 0)


class FeaturePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(
            self.engine,
            tables=[
                table for table in Base.metadata.sorted_tables
                if table.name != "document_chunks"
            ],
        )
        self.session = sessionmaker(bind=self.engine)()
        self.session.add(User(
            full_name="Test User",
            email="test@example.com",
            hashed_password="not-a-real-password-hash",
        ))
        self.session.commit()
        self.user_id = self.session.query(User.id).scalar()

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_learning_sessions_revisions_quiz_scores_and_progress(self):
        topic = learning_service.create_topic(
            self.session,
            self.user_id,
            LearningCreate(title="Algebra", subject="Math"),
        )
        learning_service.create_session(
            self.session,
            topic,
            LearningSessionCreate(
                session_date=date(2026, 12, 24),
                duration_minutes=45,
                notes="Linear equations",
            ),
        )
        learning_service.create_revision(
            self.session,
            topic,
            RevisionCreate(scheduled_for=date(2026, 12, 27)),
        )
        quiz = LearningQuiz(
            learning_id=topic.id,
            questions=[
                {"prompt": "2 + 2?", "choices": ["3", "4", "5", "6"], "correct_answer": 1}
            ],
        )
        self.session.add(quiz)
        self.session.commit()
        learning_service.create_quiz_attempt(self.session, quiz, [1])

        progress = learning_service.get_progress(self.session, self.user_id)
        self.assertEqual(progress["sessions_total"], 1)
        self.assertEqual(progress["total_session_minutes"], 45)
        self.assertEqual(progress["average_quiz_score"], 100.0)
        self.assertEqual(len(learning_service.list_revisions(self.session, self.user_id)), 1)

    def test_expense_classification_budget_and_monthly_report(self):
        finance_service.create_expense(
            self.session,
            self.user_id,
            ExpenseCreate(
                title="Market groceries",
                amount=Decimal("45.50"),
                transaction_date=date(2026, 12, 5),
            ),
        )
        finance_service.upsert_budget(
            self.session,
            self.user_id,
            MonthlyBudgetUpsert(
                year=2026,
                month=12,
                category="Groceries",
                amount=Decimal("100.00"),
            ),
        )

        report = finance_service.monthly_report(self.session, self.user_id, 2026, 12)
        budgets = finance_service.get_monthly_budgets(
            self.session, self.user_id, 2026, 12
        )
        self.assertEqual(report["total_expenses"], Decimal("45.50"))
        self.assertEqual(report["categories"][0]["category"], "Groceries")
        self.assertEqual(budgets[0]["spent"], Decimal("45.50"))

    def test_expense_labels_train_a_user_scoped_category_model(self):
        examples = [
            ("Coffee shop latte", "espresso", "Dining"),
            ("Cafe lunch", "sandwich", "Dining"),
            ("Restaurant dinner", "pasta", "Dining"),
            ("Grocery store", "fresh fruit", "Groceries"),
            ("Supermarket", "vegetables", "Groceries"),
            ("Market groceries", "produce", "Groceries"),
        ]
        for index, (title, notes, category) in enumerate(examples, start=1):
            finance_service.create_expense(
                self.session,
                self.user_id,
                ExpenseCreate(
                    title=title,
                    amount=Decimal(index),
                    category=category,
                    transaction_date=date(2026, 12, index),
                    notes=notes,
                ),
            )

        result = finance_service.classify(
            self.session,
            self.user_id,
            "Coffee shop espresso",
        )

        self.assertEqual(result["source"], "personalized_model")
        self.assertEqual(result["category"], "Dining")
        self.assertEqual(result["training_samples"], 6)

    def test_dashboard_analytics_handles_empty_personal_history(self):
        result = analytics_service.get_dashboard_analytics(
            self.session,
            self.user_id,
        )

        self.assertEqual(result["spending_forecast"]["status"], "insufficient_history")
        self.assertIsNone(result["spending_forecast"]["forecast_amount"])
        self.assertEqual(
            result["learning_recommendations"][0]["kind"],
            "getting_started",
        )
        self.assertFalse(
            result["model_evaluation"]["expense_categorization"]["available"]
        )


class KnowledgeIngestionTests(unittest.TestCase):
    def test_chunks_text_with_overlap_and_respects_chunk_size(self):
        chunks = chunk_text("one two three four five six", chunk_size=12, overlap=3)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 12 for chunk in chunks))
        self.assertEqual(chunks[0].split()[-1], chunks[1].split()[0])

    def test_rejects_bad_uploads_and_extracts_utf8_txt(self):
        with patch("app.rag.ingestion.embed_texts", return_value=[[0.0] * 384]):
            uploaded = process_upload("notes.txt", b"Local embeddings stay local.")
        self.assertEqual(uploaded.file_type, "text/plain")
        self.assertEqual(uploaded.chunks, ["Local embeddings stay local."])

        with self.assertRaises(DocumentIngestionError):
            process_upload("notes.exe", b"no")
        with self.assertRaises(DocumentIngestionError):
            process_upload("notes.txt", b"\xff")


@patch("app.agents.supervisor.settings.GROQ_API_KEY", None)
class AgentWorkflowTests(unittest.TestCase):
    def test_supervisor_routes_workspace_overview_to_multiple_agents(self):
        self.assertEqual(
            route_message("Give me a workspace overview"),
            ["tasks", "finance", "learning"],
        )

    def test_greeting_gets_a_conversational_response_without_agent_routing(self):
        engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(
            engine,
            tables=[
                table for table in Base.metadata.sorted_tables
                if table.name != "document_chunks"
            ],
        )
        db = sessionmaker(bind=engine)()
        try:
            user = User(
                full_name="Greeting User",
                email="greeting@example.com",
                hashed_password="not-a-real-password-hash",
            )
            db.add(user)
            db.commit()
            conversation = Conversation(user_id=user.id)
            db.add(conversation)
            db.commit()

            with patch("app.agents.groq_agent.urlopen") as groq_request, patch(
                "app.agents.tools.answer_knowledge"
            ) as knowledge_search:
                state, answer = run_graph(
                    db,
                    conversation,
                    user.id,
                    "hello",
                    history=[],
                    use_groq=True,
                )

            self.assertIn("Hi!", answer)
            self.assertEqual(state.route, [])
            groq_request.assert_not_called()
            knowledge_search.assert_not_called()
        finally:
            db.close()
            engine.dispose()

    def test_langgraph_compiles_with_expected_nodes_and_multi_step_flow(self):
        engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(
            engine,
            tables=[
                table for table in Base.metadata.sorted_tables
                if table.name != "document_chunks"
            ],
        )
        db = sessionmaker(bind=engine)()
        try:
            user = User(
                full_name="Graph User",
                email="graph@example.com",
                hashed_password="not-a-real-password-hash",
            )
            db.add(user)
            db.commit()
            conversation = Conversation(user_id=user.id)
            db.add(conversation)
            db.commit()

            compiled = build_supervisor_graph(db, conversation, use_groq=False)
            node_names = set(compiled.get_graph().nodes.keys())
            self.assertTrue(
                {
                    "classify",
                    "groq_agent",
                    "propose_expense",
                    "propose_task",
                    "tasks_agent",
                    "finance_agent",
                    "learning_agent",
                    "knowledge_agent",
                    "synthesize",
                }.issubset(node_names)
            )

            with patch(
                "app.agents.tools.answer_knowledge",
                return_value={"answer": "Found matching note.", "sources": []},
            ):
                state, answer = run_graph(
                    db,
                    conversation,
                    user.id,
                    "Check my notes, tasks, budget, and study progress",
                    history=[{"role": "user", "content": "hi"}],
                    use_groq=False,
                )
            self.assertEqual(state.route, ["knowledge", "tasks", "finance", "learning"])
            self.assertEqual(len(state.tool_results), 4)
            self.assertIn("Found matching note.", answer)
            self.assertIn("Tasks:", answer)
            self.assertIn("This month:", answer)
            self.assertIn("Learning:", answer)

            zero_state, zero_answer = run_graph(
                db,
                conversation,
                user.id,
                "record expense: 0 coffee",
                history=[],
                use_groq=False,
            )
            self.assertIsNone(zero_state.pending_approval_id)
            self.assertIn("greater than zero", zero_answer)
        finally:
            db.close()
            engine.dispose()

    def test_task_creation_is_persisted_as_pending_approval_only(self):
        engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(
            engine,
            tables=[
                table for table in Base.metadata.sorted_tables
                if table.name != "document_chunks"
            ],
        )
        db = sessionmaker(bind=engine)()
        try:
            user = User(
                full_name="Approval Test",
                email="approval@example.com",
                hashed_password="not-a-real-password-hash",
            )
            db.add(user)
            db.commit()
            conversation = Conversation(user_id=user.id)
            db.add(conversation)
            db.commit()

            state, response = run_supervisor(
                db,
                conversation,
                user.id,
                "create task: review the draft",
                history=[],
            )
            approval = db.query(AgentApproval).filter(
                AgentApproval.id == state.pending_approval_id
            ).one()
            self.assertIn("approve", response)
            self.assertEqual(approval.status, "pending")
            self.assertEqual(
                db.query(ConversationMessage).filter(
                    ConversationMessage.conversation_id == conversation.id
                ).count(),
                0,
            )
            result = resolve_approval(
                approval.id,
                ApprovalDecision(decision="approve"),
                db,
                user,
            )
            self.assertEqual(result.status, "approved")
            self.assertEqual(
                db.query(Task).filter(Task.user_id == user.id).count(),
                1,
            )
        finally:
            db.close()
            engine.dispose()

    def test_expense_requires_approval_and_multi_agent_overview_runs_all_agents(self):
        engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(
            engine,
            tables=[
                table for table in Base.metadata.sorted_tables
                if table.name != "document_chunks"
            ],
        )
        db = sessionmaker(bind=engine)()
        try:
            user = User(
                full_name="Workflow Test",
                email="workflow@example.com",
                hashed_password="not-a-real-password-hash",
            )
            db.add(user)
            db.commit()
            conversation = Conversation(user_id=user.id)
            db.add(conversation)
            db.commit()

            state, response = run_supervisor(
                db,
                conversation,
                user.id,
                "record expense: 12.50 groceries",
                history=[],
            )
            approval = db.query(AgentApproval).filter(
                AgentApproval.id == state.pending_approval_id
            ).one()
            self.assertIn("approve", response)
            self.assertEqual(
                db.query(Expense).filter(Expense.user_id == user.id).count(),
                0,
            )
            resolve_approval(
                approval.id,
                ApprovalDecision(decision="approve"),
                db,
                user,
            )
            saved_expense = db.query(Expense).filter(
                Expense.user_id == user.id
            ).one()
            self.assertEqual(saved_expense.amount, Decimal("12.50"))
            self.assertEqual(saved_expense.category, "Groceries")

            overview_state, answer = run_supervisor(
                db,
                conversation,
                user.id,
                "give me a workspace overview",
                history=[{"role": "user", "content": "how am I doing?"}],
            )
            self.assertEqual(
                overview_state.route,
                ["tasks", "finance", "learning"],
            )
            self.assertEqual(len(overview_state.tool_results), 3)
            self.assertIn("Tasks:", answer)
            self.assertIn("This month:", answer)
            self.assertIn("Learning:", answer)
            self.assertEqual(len(overview_state.history), 1)
        finally:
            db.close()
            engine.dispose()

    def test_learning_topic_proposal_requires_approval(self):
        engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(
            engine,
            tables=[
                table for table in Base.metadata.sorted_tables
                if table.name != "document_chunks"
            ],
        )
        db = sessionmaker(bind=engine)()
        try:
            user = User(
                full_name="Learning Approval",
                email="learning-approval@example.com",
                hashed_password="not-a-real-password-hash",
            )
            db.add(user)
            db.commit()
            conversation = Conversation(user_id=user.id)
            db.add(conversation)
            db.commit()
            approval = AgentApproval(
                conversation_id=conversation.id,
                user_id=user.id,
                action="create_learning_topic",
                payload={"title": "Linear algebra", "subject": "Mathematics"},
            )
            db.add(approval)
            db.commit()

            result = resolve_approval(
                approval.id,
                ApprovalDecision(decision="approve"),
                db,
                user,
            )

            self.assertEqual(result.status, "approved")
            topic = db.query(User).filter(User.id == user.id).one().learning_items[0]
            self.assertEqual(topic.title, "Linear algebra")
            self.assertEqual(topic.subject, "Mathematics")
        finally:
            db.close()
            engine.dispose()


class GroqAgentToolTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(
            self.engine,
            tables=[
                table for table in Base.metadata.sorted_tables
                if table.name != "document_chunks"
            ],
        )
        self.db = sessionmaker(bind=self.engine)()
        self.user = User(
            full_name="Groq Tool Test",
            email="groq-tool-test@example.com",
            hashed_password="not-a-real-password-hash",
        )
        self.db.add(self.user)
        self.db.commit()
        self.conversation = Conversation(user_id=self.user.id)
        self.db.add(self.conversation)
        self.db.commit()
        self.key_patch = patch("app.agents.groq_agent.settings.GROQ_API_KEY", "unit-test-key")
        self.key_patch.start()

    def tearDown(self):
        self.key_patch.stop()
        self.db.close()
        self.engine.dispose()

    @staticmethod
    def provider_response(message):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"choices": [{"message": message}]}
        ).encode()
        return response

    @staticmethod
    def function_call(name, arguments):
        return {
            "id": "call-test",
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(arguments)},
        }

    def test_groq_task_tool_stages_approval_and_executes_only_after_approval(self):
        response = self.provider_response({
            "content": None,
            "tool_calls": [
                self.function_call(
                    "propose_task",
                    {
                        "title": "Review project plan",
                        "priority": "high",
                        "due_at": "2026-12-27T09:00:00+05:30",
                    },
                )
            ],
        })
        history = [
            {"role": "user", "content": "I need to stay organized."},
            {"role": "assistant", "content": "Private tool output must stay local."},
        ]
        with patch("app.agents.groq_agent.urlopen", return_value=response) as request:
            state, answer = run_supervisor(
                self.db,
                self.conversation,
                self.user.id,
                "Add a high priority task to review the project plan by Sunday.",
                history,
            )

        payload = json.loads(request.call_args.args[0].data)
        self.assertNotIn(
            "Private tool output must stay local.",
            json.dumps(payload["messages"]),
        )
        self.assertEqual(request.call_count, 1)
        self.assertEqual(state.route, ["tasks"])
        self.assertIn("only after you approve", answer)
        self.assertEqual(self.db.query(Task).filter(Task.user_id == self.user.id).count(), 0)
        approval = self.db.query(AgentApproval).filter(
            AgentApproval.id == state.pending_approval_id
        ).one()
        self.assertEqual(approval.payload["priority"], "high")
        self.assertEqual(
            approval.payload["due_at"],
            "2026-12-27T09:00:00+05:30",
        )

        resolve_approval(
            approval.id,
            ApprovalDecision(decision="approve"),
            self.db,
            self.user,
        )
        task = self.db.query(Task).filter(Task.user_id == self.user.id).one()
        self.assertEqual(task.title, "Review project plan")
        self.assertEqual(task.priority, "high")
        self.assertEqual(task.due_at.isoformat(), "2026-12-27T09:00:00")

    def test_knowledge_tool_results_are_returned_locally_without_a_second_groq_call(self):
        response = self.provider_response({
            "content": None,
            "tool_calls": [
                self.function_call(
                    "search_knowledge",
                    {"query": "project goals"},
                )
            ],
        })
        passages = [{
            "file_name": "plan.txt",
            "chunk_index": 0,
            "content": "The project goal is to organize daily work.",
            "similarity": 0.9,
        }]
        with (
            patch("app.agents.groq_agent.urlopen", return_value=response) as request,
            patch("app.agents.tools.search_knowledge", return_value=passages),
        ):
            state, answer = run_supervisor(
                self.db,
                self.conversation,
                self.user.id,
                "Search my notes for the project goals.",
                [],
            )

        self.assertEqual(request.call_count, 1)
        self.assertEqual(state.route, ["knowledge"])
        self.assertIn("[Source: plan.txt, chunk 1]", answer)
        self.assertIn("project goal is to organize", answer)

    def test_unknown_groq_tool_is_rejected(self):
        response = self.provider_response({
            "content": None,
            "tool_calls": [self.function_call("delete_everything", {})],
        })
        with patch("app.agents.groq_agent.urlopen", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "invalid tool call"):
                run_supervisor(
                    self.db,
                    self.conversation,
                    self.user.id,
                    "Do something.",
                    [],
                )
        self.assertEqual(self.db.query(AgentApproval).count(), 0)


if __name__ == "__main__":
    unittest.main()
