from typing import Any

from sqlalchemy.orm import Session

from app.agents import finance_agent, knowledge_agent, learning_agent, task_agent
from app.models.agent_approval import AgentApproval
from app.models.conversation import Conversation
from app.ml.expense_classifier import EXPENSE_CATEGORIES
from app.schemas.assistant import (
    AgentExpenseProposal,
    AgentLearningTopicProposal,
    AgentTaskProposal,
)
from app.rag.retrieval import search_chunks


MUTATING_TOOLS = {
    "propose_task",
    "propose_expense",
    "propose_learning_topic",
}


def get_task_overview(db: Session, user_id: int) -> dict[str, object]:
    return task_agent.task_overview(db, user_id)


def get_finance_overview(db: Session, user_id: int) -> dict[str, object]:
    return finance_agent.monthly_finance_overview(db, user_id)


def get_learning_overview(db: Session, user_id: int) -> dict[str, int | float | None]:
    return learning_agent.learning_overview(db, user_id)


def search_knowledge(
    db: Session,
    user_id: int,
    query: str,
) -> list[dict[str, object]]:
    return [
        {
            "file_name": chunk.source_label,
            "chunk_index": chunk.chunk_index,
            "content": chunk.content,
            "similarity": round(max(0.0, 1.0 - distance), 4),
        }
        for chunk, distance in search_chunks(db, user_id, query, limit=3)
    ]


def answer_knowledge(
    db: Session,
    user_id: int,
    question: str,
) -> dict[str, object]:
    return knowledge_agent.answer_document_question(db, user_id, question)


def execute_agent_tool(
    db: Session,
    conversation: Conversation,
    user_id: int,
    tool_name: str,
    arguments: dict[str, Any],
) -> tuple[str, dict[str, object], str, int | None]:
    if tool_name == "get_workspace_overview":
        data: dict[str, object] = {
            "tasks": get_task_overview(db, user_id),
            "finance": get_finance_overview(db, user_id),
            "learning": get_learning_overview(db, user_id),
        }
        return "workspace", data, _format_workspace_overview(data), None

    if tool_name == "get_task_overview":
        data = get_task_overview(db, user_id)
        tasks = data["tasks"]
        return (
            "tasks",
            data,
            f'Tasks: {data["open_count"]} open, {data["due_today_count"]} due today.'
            + (f"\nUpcoming: {', '.join(task['title'] for task in tasks)}" if tasks else ""),
            None,
        )

    if tool_name == "get_finance_overview":
        data = get_finance_overview(db, user_id)
        return (
            "finance",
            data,
            f'This month: expenses {data["total_expenses"]}, '
            f'income {data["total_income"]}, net {data["net"]}.',
            None,
        )

    if tool_name == "get_learning_progress":
        data = get_learning_overview(db, user_id)
        return (
            "learning",
            data,
            f'Learning: {data["topics_completed"]} of {data["topics_total"]} topics '
            f'completed, {data["total_session_minutes"]} minutes studied, '
            f'{data["quiz_attempts"]} quiz attempts.',
            None,
        )

    if tool_name == "search_knowledge":
        query = arguments.get("query")
        if not isinstance(query, str) or not query.strip() or len(query) > 500:
            raise ValueError("Knowledge search query must contain 1 to 500 characters.")
        data = {"sources": search_knowledge(db, user_id, query)}
        sources = data["sources"]
        summary = (
            "\n".join(
                f'{source["content"]} [Source: {source["file_name"]}, '
                f'chunk {source["chunk_index"] + 1}]'
                for source in sources
            )
            if sources
            else "I couldn't find a matching passage in your uploaded documents."
        )
        return "knowledge", data, summary, None

    if tool_name == "propose_task":
        proposal = AgentTaskProposal.model_validate(arguments)
        payload = proposal.model_dump(mode="json")
        approval = _stage_approval(
            db, conversation, user_id, tool_name="create_task", payload=payload
        )
        due_text = f", due {proposal.due_at.isoformat()}" if proposal.due_at else ""
        return (
            "tasks",
            {"approval_id": approval.id, "proposal": payload},
            f'Proposed task "{proposal.title}" (priority: {proposal.priority}{due_text}). '
            "It will be created only after you approve it.",
            approval.id,
        )

    if tool_name == "propose_expense":
        proposal = AgentExpenseProposal.model_validate(arguments)
        if proposal.category and proposal.category not in EXPENSE_CATEGORIES:
            raise ValueError("Choose a supported expense category.")
        payload = proposal.model_dump(mode="json")
        approval = _stage_approval(
            db, conversation, user_id, tool_name="create_expense", payload=payload
        )
        return (
            "finance",
            {"approval_id": approval.id, "proposal": payload},
            f'Proposed expense {proposal.amount} for "{proposal.title}" '
            f'on {proposal.transaction_date.isoformat()}. '
            "It will be recorded only after you approve it.",
            approval.id,
        )

    if tool_name == "propose_learning_topic":
        proposal = AgentLearningTopicProposal.model_validate(arguments)
        payload = proposal.model_dump(mode="json")
        approval = _stage_approval(
            db, conversation, user_id, tool_name="create_learning_topic", payload=payload
        )
        return (
            "learning",
            {"approval_id": approval.id, "proposal": payload},
            f'Proposed learning topic "{proposal.title}" in {proposal.subject}. '
            "It will be added only after you approve it.",
            approval.id,
        )

    raise ValueError("The assistant requested an unsupported tool.")


def _stage_approval(
    db: Session,
    conversation: Conversation,
    user_id: int,
    tool_name: str,
    payload: dict[str, Any],
) -> AgentApproval:
    approval = AgentApproval(
        conversation_id=conversation.id,
        user_id=user_id,
        action=tool_name,
        payload=payload,
    )
    db.add(approval)
    db.flush()
    return approval


def _format_workspace_overview(data: dict[str, object]) -> str:
    tasks = data["tasks"]
    finance = data["finance"]
    learning = data["learning"]
    return "\n".join(
        [
            f'Tasks: {tasks["open_count"]} open, {tasks["due_today_count"]} due today.',
            f'This month: expenses {finance["total_expenses"]}, '
            f'income {finance["total_income"]}, net {finance["net"]}.',
            f'Learning: {learning["topics_completed"]} of {learning["topics_total"]} '
            f'topics completed, {learning["total_session_minutes"]} minutes studied, '
            f'{learning["quiz_attempts"]} quiz attempts.',
        ]
    )
