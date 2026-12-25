from dataclasses import dataclass, field


@dataclass
class AgentState:
    user_id: int
    conversation_id: int
    user_message: str
    history: list[dict[str, str]] = field(default_factory=list)
    route: list[str] = field(default_factory=list)
    tool_results: list[dict[str, object]] = field(default_factory=list)
    pending_approval_id: int | None = None
