from decimal import Decimal
import re
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agents import task_agent, tools
from app.agents.groq_agent import run_groq_agent
from app.agents.state import AgentState
from app.config import settings
from app.models.agent_approval import AgentApproval
from app.models.conversation import Conversation


EXPENSE_PROPOSAL_PATTERN = re.compile(
    r"^\s*(?:please\s+)?(?:record|add|create)\s+expense\s*:?\s*\$?(\d+(?:\.\d{1,2})?)\s+(.{2,200})\s*$",
    re.IGNORECASE,
)
GREETING_PATTERN = re.compile(
    r"^\s*(?:hi|hello|hey|howdy|good morning|good afternoon|good evening)"
    r"(?:\s+(?:there|lifeos))?[\s,.!?]*$",
    re.IGNORECASE,
)


class GraphState(TypedDict, total=False):
    user_id: int
    conversation_id: int
    user_message: str
    history: list[dict[str, str]]
    mode: Literal["greeting", "groq", "propose_expense", "propose_task", "agents"]
    route: list[str]
    pending_route: list[str]
    tool_results: list[dict[str, object]]
    pending_approval_id: int | None
    proposal: dict[str, Any] | None
    response: str


def route_message(message: str) -> list[str]:
    text = message.casefold()
    route: list[str] = []
    if any(word in text for word in ("document", "knowledge", "notes", "according to", "in my file", "in my files")):
        route.append("knowledge")
    if any(word in text for word in ("task", "todo", "deadline", "due today", "priorit")):
        route.append("tasks")
    if any(word in text for word in ("expense", "spend", "budget", "income", "finance", "money")):
        route.append("finance")
    if any(word in text for word in ("learn", "study", "revision", "quiz", "learning")):
        route.append("learning")
    if any(word in text for word in ("overview", "summary", "how am i doing", "workspace")):
        route.extend(name for name in ("tasks", "finance", "learning") if name not in route)
    return route or ["knowledge"]


def _format_overview(tool_results: list[dict[str, object]]) -> str:
    sections: list[str] = []
    for result in tool_results:
        agent = result["agent"]
        data = result["data"]
        if agent == "tasks":
            sections.append(
                f"Tasks: {data['open_count']} open, "
                f"{data['due_today_count']} due today."
            )
        elif agent == "finance":
            sections.append(
                f"This month: expenses {data['total_expenses']}, "
                f"income {data['total_income']}, net {data['net']}."
            )
        elif agent == "learning":
            sections.append(
                f"Learning: {data['topics_completed']} of {data['topics_total']} "
                f"topics completed, {data['total_session_minutes']} minutes studied, "
                f"{data['quiz_attempts']} quiz attempts."
            )
        elif agent == "knowledge":
            sections.append(str(data["answer"]))
    return "\n".join(sections)


def _next_agent_edge(
    state: GraphState,
) -> Literal["tasks_agent", "finance_agent", "learning_agent", "knowledge_agent", "synthesize"]:
    pending = state.get("pending_route") or []
    if not pending:
        return "synthesize"
    next_name = pending[0]
    if next_name == "tasks":
        return "tasks_agent"
    if next_name == "finance":
        return "finance_agent"
    if next_name == "learning":
        return "learning_agent"
    return "knowledge_agent"


def _classify_edge(
    state: GraphState,
) -> Literal["greeting", "groq_agent", "propose_expense", "propose_task", "tasks_agent", "finance_agent", "learning_agent", "knowledge_agent", "synthesize"]:
    mode = state.get("mode", "agents")
    if mode == "greeting":
        return "greeting"
    if mode == "groq":
        return "groq_agent"
    if mode == "propose_expense":
        return "propose_expense"
    if mode == "propose_task":
        return "propose_task"
    return _next_agent_edge(state)


def build_supervisor_graph(
    db: Session,
    conversation: Conversation,
    *,
    use_groq: bool | None = None,
):
    """Compile the LifeOS LangGraph multi-agent StateGraph."""

    def classify_node(state: GraphState) -> dict[str, Any]:
        message = state["user_message"]
        if GREETING_PATTERN.fullmatch(message):
            return {"mode": "greeting"}

        groq_enabled = bool(settings.GROQ_API_KEY) if use_groq is None else use_groq
        if groq_enabled:
            return {"mode": "groq"}

        expense_match = EXPENSE_PROPOSAL_PATTERN.match(message)
        if expense_match:
            amount = Decimal(expense_match.group(1))
            title = expense_match.group(2).strip()
            return {
                "mode": "propose_expense",
                "proposal": {"amount": str(amount), "title": title},
            }

        task_proposal = task_agent.task_creation_proposal(message)
        if task_proposal:
            return {
                "mode": "propose_task",
                "proposal": task_proposal,
            }

        planned_route = route_message(message)
        return {
            "mode": "agents",
            "route": planned_route,
            "pending_route": list(planned_route),
            "tool_results": [],
        }

    def groq_agent_node(state: GraphState) -> dict[str, Any]:
        agent_state, answer = run_groq_agent(
            db,
            conversation,
            state["user_id"],
            state["user_message"],
            state.get("history", []),
        )
        return {
            "route": agent_state.route,
            "tool_results": agent_state.tool_results,
            "pending_approval_id": agent_state.pending_approval_id,
            "response": answer,
        }

    def greeting_node(_: GraphState) -> dict[str, Any]:
        return {
            "route": [],
            "response": (
                "Hi! I can help with your tasks, schedule, learning, finances, "
                "and uploaded documents. What would you like to do?"
            ),
        }

    def propose_expense_node(state: GraphState) -> dict[str, Any]:
        proposal = state.get("proposal") or {}
        amount = Decimal(str(proposal["amount"]))
        title = str(proposal["title"])
        if amount <= 0:
            return {
                "route": [],
                "pending_approval_id": None,
                "response": "Expense amount must be greater than zero.",
            }
        approval = AgentApproval(
            conversation_id=conversation.id,
            user_id=state["user_id"],
            action="create_expense",
            payload={"amount": str(amount), "title": title},
        )
        db.add(approval)
        db.flush()
        return {
            "route": ["finance"],
            "pending_approval_id": approval.id,
            "response": (
                f'I can record an expense of {amount} for "{title}". '
                "It will not be added until you approve it below."
            ),
        }

    def propose_task_node(state: GraphState) -> dict[str, Any]:
        proposal = state.get("proposal") or {}
        approval = AgentApproval(
            conversation_id=conversation.id,
            user_id=state["user_id"],
            action="create_task",
            payload=proposal,
        )
        db.add(approval)
        db.flush()
        return {
            "route": ["tasks"],
            "pending_approval_id": approval.id,
            "response": (
                f'I can create the task "{proposal["title"]}". It will not be added '
                "until you approve it below."
            ),
        }

    def _run_domain_agent(state: GraphState, agent_name: str) -> dict[str, Any]:
        user_id = state["user_id"]
        if agent_name == "tasks":
            data: dict[str, object] = tools.get_task_overview(db, user_id)
        elif agent_name == "finance":
            data = tools.get_finance_overview(db, user_id)
        elif agent_name == "learning":
            data = tools.get_learning_overview(db, user_id)
        else:
            data = tools.answer_knowledge(db, user_id, state["user_message"])
        existing = list(state.get("tool_results") or [])
        existing.append({"agent": agent_name, "data": data})
        remaining = list(state.get("pending_route") or [])[1:]
        return {
            "tool_results": existing,
            "pending_route": remaining,
        }

    def tasks_agent_node(state: GraphState) -> dict[str, Any]:
        return _run_domain_agent(state, "tasks")

    def finance_agent_node(state: GraphState) -> dict[str, Any]:
        return _run_domain_agent(state, "finance")

    def learning_agent_node(state: GraphState) -> dict[str, Any]:
        return _run_domain_agent(state, "learning")

    def knowledge_agent_node(state: GraphState) -> dict[str, Any]:
        return _run_domain_agent(state, "knowledge")

    def synthesize_node(state: GraphState) -> dict[str, Any]:
        tool_results = list(state.get("tool_results") or [])
        if len(tool_results) == 1 and tool_results[0]["agent"] == "knowledge":
            answer = str(tool_results[0]["data"]["answer"])
        else:
            answer = _format_overview(tool_results)
        if not answer:
            answer = (
                "I can help with your documents, tasks, finance, and learning progress. "
                "Upload a document or ask for a workspace overview."
            )
        return {"response": answer}

    workflow = StateGraph(GraphState)
    workflow.add_node("classify", classify_node)
    workflow.add_node("greeting", greeting_node)
    workflow.add_node("groq_agent", groq_agent_node)
    workflow.add_node("propose_expense", propose_expense_node)
    workflow.add_node("propose_task", propose_task_node)
    workflow.add_node("tasks_agent", tasks_agent_node)
    workflow.add_node("finance_agent", finance_agent_node)
    workflow.add_node("learning_agent", learning_agent_node)
    workflow.add_node("knowledge_agent", knowledge_agent_node)
    workflow.add_node("synthesize", synthesize_node)

    workflow.add_edge(START, "classify")
    workflow.add_conditional_edges(
        "classify",
        _classify_edge,
        {
            "greeting": "greeting",
            "groq_agent": "groq_agent",
            "propose_expense": "propose_expense",
            "propose_task": "propose_task",
            "tasks_agent": "tasks_agent",
            "finance_agent": "finance_agent",
            "learning_agent": "learning_agent",
            "knowledge_agent": "knowledge_agent",
            "synthesize": "synthesize",
        },
    )
    workflow.add_edge("greeting", END)
    workflow.add_edge("groq_agent", END)
    workflow.add_edge("propose_expense", END)
    workflow.add_edge("propose_task", END)

    for node_name in ("tasks_agent", "finance_agent", "learning_agent", "knowledge_agent"):
        workflow.add_conditional_edges(
            node_name,
            _next_agent_edge,
            {
                "tasks_agent": "tasks_agent",
                "finance_agent": "finance_agent",
                "learning_agent": "learning_agent",
                "knowledge_agent": "knowledge_agent",
                "synthesize": "synthesize",
            },
        )
    workflow.add_edge("synthesize", END)
    return workflow.compile()


def run_graph(
    db: Session,
    conversation: Conversation,
    user_id: int,
    message: str,
    history: list[dict[str, str]],
    *,
    use_groq: bool | None = None,
) -> tuple[AgentState, str]:
    graph = build_supervisor_graph(db, conversation, use_groq=use_groq)
    final_state = graph.invoke(
        {
            "user_id": user_id,
            "conversation_id": conversation.id,
            "user_message": message,
            "history": history,
            "route": [],
            "pending_route": [],
            "tool_results": [],
            "pending_approval_id": None,
            "response": "",
        }
    )
    agent_state = AgentState(
        user_id=user_id,
        conversation_id=conversation.id,
        user_message=message,
        history=history,
        route=list(final_state.get("route") or []),
        tool_results=list(final_state.get("tool_results") or []),
        pending_approval_id=final_state.get("pending_approval_id"),
    )
    return agent_state, str(final_state.get("response") or "")


__all__ = [
    "AgentState",
    "GraphState",
    "build_supervisor_graph",
    "route_message",
    "run_graph",
]
