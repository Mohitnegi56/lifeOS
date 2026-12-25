from sqlalchemy.orm import Session

from app.agents.graph import route_message, run_graph
from app.agents.state import AgentState
from app.config import settings
from app.models.conversation import Conversation
from app.models.conversation_message import ConversationMessage


def run_supervisor(
    db: Session,
    conversation: Conversation,
    user_id: int,
    message: str,
    history: list[dict[str, str]],
) -> tuple[AgentState, str]:
    return run_graph(
        db,
        conversation,
        user_id,
        message,
        history,
        use_groq=bool(settings.GROQ_API_KEY),
    )


def persist_exchange(
    db: Session,
    conversation: Conversation,
    user_message: str,
    assistant_message: str,
    agent_type: str,
    approval_id: int | None,
) -> None:
    db.add_all([
        ConversationMessage(
            conversation_id=conversation.id,
            role="user",
            content=user_message,
        ),
        ConversationMessage(
            conversation_id=conversation.id,
            role="assistant",
            content=assistant_message,
            message_metadata={
                "agent": agent_type,
                "approval_id": approval_id,
            },
        ),
    ])
    conversation.agent_type = agent_type
    db.commit()


__all__ = ["AgentState", "persist_exchange", "route_message", "run_supervisor"]
