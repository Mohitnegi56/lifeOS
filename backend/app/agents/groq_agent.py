import json
import logging
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from sqlalchemy.orm import Session

from app.agents.state import AgentState
from app.agents.tools import MUTATING_TOOLS, execute_agent_tool
from app.config import settings
from app.ml.expense_classifier import EXPENSE_CATEGORIES
from app.models.conversation import Conversation


logger = logging.getLogger(__name__)
GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"
MAX_TOOL_CALLS_PER_TURN = 4


AGENT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_workspace_overview",
            "description": "Get a concise overview of tasks, this month's finances, and learning progress.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_task_overview",
            "description": "Get the user's active tasks and due-today count.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_finance_overview",
            "description": "Get aggregate income, expense, and category totals for this month.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_learning_progress",
            "description": "Get topic completion, study time, and quiz progress.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": "Search the user's uploaded documents and return cited passages.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 500,
                        "description": "A concise search question or phrase.",
                    }
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_task",
            "description": "Propose adding a task. The user must approve before it is saved.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "minLength": 1, "maxLength": 200},
                    "priority": {"type": "string", "enum": ["low", "medium", "high"]},
                    "due_at": {
                        "type": "string",
                        "format": "date-time",
                        "description": "Optional ISO-8601 deadline with timezone.",
                    },
                },
                "required": ["title"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_expense",
            "description": "Propose recording an expense. The user must approve before it is saved.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "minLength": 1, "maxLength": 200},
                    "amount": {"type": "number", "exclusiveMinimum": 0},
                    "category": {"type": "string", "enum": EXPENSE_CATEGORIES},
                    "transaction_date": {
                        "type": "string",
                        "format": "date",
                        "description": "Transaction date in YYYY-MM-DD format; defaults to today.",
                    },
                },
                "required": ["title", "amount"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_learning_topic",
            "description": "Propose a learning topic. The user must approve before it is saved.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "minLength": 1, "maxLength": 200},
                    "subject": {"type": "string", "minLength": 1, "maxLength": 100},
                    "description": {"type": "string", "maxLength": 4000},
                },
                "required": ["title", "subject"],
                "additionalProperties": False,
            },
        },
    },
]

_TOOL_NAMES = {
    item["function"]["name"]
    for item in AGENT_TOOLS
}


def run_groq_agent(
    db: Session,
    conversation: Conversation,
    user_id: int,
    message: str,
    history: list[dict[str, str]],
) -> tuple[AgentState, str]:
    state = AgentState(
        user_id=user_id,
        conversation_id=conversation.id,
        user_message=message,
        history=history,
    )
    if not settings.GROQ_API_KEY:
        raise RuntimeError("Groq agent is not configured.")

    user_history = [
        {"role": "user", "content": item["content"]}
        for item in history
        if item.get("role") == "user" and isinstance(item.get("content"), str)
    ][-8:]
    payload = {
        "model": settings.GROQ_MODEL,
        "temperature": 0.1,
        "tool_choice": "auto",
        "tools": AGENT_TOOLS,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are LifeOS, a personal workspace assistant. Use the provided tools "
                    "for app data; never invent it. Request all relevant read tools in the "
                    "same response. Use at most one proposal tool per turn. "
                    "All proposal tools stage a change for explicit user approval; never claim "
                    "a change is saved before approval. Search uploaded knowledge for document "
                    "questions. If no tool is needed, answer the user directly. Do not request "
                    "or reveal passwords, API keys, or other credentials."
                ),
            },
            *user_history,
            {"role": "user", "content": message},
        ],
    }

    request = Request(
        GROQ_CHAT_COMPLETIONS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=45) as response:
            response_body = json.loads(response.read().decode("utf-8"))
        assistant_message = response_body["choices"][0]["message"]
        content = assistant_message.get("content")
        tool_calls = assistant_message.get("tool_calls") or []
        if not isinstance(tool_calls, list):
            raise ValueError("Invalid tool calls")
    except HTTPError as exc:
        logger.error("Groq agent request failed with HTTP status %s", exc.code)
        raise RuntimeError("The agent provider rejected the request.") from exc
    except (URLError, TimeoutError) as exc:
        logger.error("Groq agent request failed: %s", type(exc).__name__)
        raise RuntimeError("The agent provider could not be reached.") from exc
    except (KeyError, IndexError, TypeError, json.JSONDecodeError, ValueError) as exc:
        logger.error("Groq returned an invalid agent response.")
        raise RuntimeError("The agent provider returned an invalid response.") from exc

    if not tool_calls:
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("The agent provider returned an empty response.")
        return state, content.strip()

    if len(tool_calls) > MAX_TOOL_CALLS_PER_TURN:
        raise RuntimeError("The agent requested too many tools in one turn.")

    parsed_calls = [_parse_tool_call(call) for call in tool_calls]
    if sum(name in MUTATING_TOOLS for name, _ in parsed_calls) > 1:
        raise RuntimeError("The agent requested multiple changes in one turn.")

    summaries: list[str] = []
    try:
        for name, arguments in parsed_calls:
            agent, data, summary, approval_id = execute_agent_tool(
                db,
                conversation,
                user_id,
                name,
                arguments,
            )
            state.route.append(agent)
            state.tool_results.append({"agent": agent, "data": data})
            state.pending_approval_id = approval_id or state.pending_approval_id
            summaries.append(summary)
    except (TypeError, ValueError) as exc:
        logger.info("Groq agent returned invalid tool arguments.")
        raise RuntimeError("The agent requested a tool with invalid arguments.") from exc

    # Tool results stay in the application and are not sent back to the model.
    return state, "\n\n".join(summaries)


def _parse_tool_call(call: Any) -> tuple[str, dict[str, Any]]:
    try:
        function = call["function"]
        name = function["name"]
        raw_arguments = function["arguments"]
        if not isinstance(name, str) or name not in _TOOL_NAMES:
            raise ValueError("Unsupported tool")
        arguments = json.loads(raw_arguments)
        if not isinstance(arguments, dict):
            raise ValueError("Tool arguments must be an object")
        return name, arguments
    except (KeyError, TypeError, json.JSONDecodeError, ValueError) as exc:
        raise RuntimeError("The agent provider returned an invalid tool call.") from exc
