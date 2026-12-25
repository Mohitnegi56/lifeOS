from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.supervisor import persist_exchange, run_supervisor
from app.api.deps import get_current_user, get_db
from app.models.agent_approval import AgentApproval
from app.models.conversation import Conversation
from app.models.conversation_message import ConversationMessage
from app.models.expense import Expense
from app.models.learning import Learning
from app.models.task import Task
from app.ml.expense_classifier import EXPENSE_CATEGORIES, classify_expense
from app.models.user import User
from app.schemas.assistant import (
    AgentExpenseProposal,
    AgentLearningTopicProposal,
    AgentTaskProposal,
    AgentApprovalResponse,
    AgentTurnResponse,
    ApprovalDecision,
    ConversationCreate,
    ConversationMessageCreate,
    ConversationMessageResponse,
    ConversationResponse,
)


router = APIRouter(prefix="/assistant", tags=["Agentic AI"])


def _conversation_or_404(
    db: Session,
    user_id: int,
    conversation_id: int,
) -> Conversation:
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.user_id == user_id,
    ).first()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


@router.get("/conversations", response_model=list[ConversationResponse])
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(50)
        .all()
    )


@router.post(
    "/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    data: ConversationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = Conversation(
        user_id=current_user.id,
        title=data.title.strip() or "New Conversation",
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[ConversationMessageResponse],
)
def list_messages(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _conversation_or_404(db, current_user.id, conversation_id)
    messages = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conversation_id)
        .order_by(ConversationMessage.created_at.desc(), ConversationMessage.id.desc())
        .limit(100)
        .all()
    )
    return list(reversed(messages))


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=AgentTurnResponse,
)
def send_message(
    conversation_id: int,
    data: ConversationMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = _conversation_or_404(db, current_user.id, conversation_id)
    previous_messages = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conversation.id)
        .order_by(ConversationMessage.created_at.desc(), ConversationMessage.id.desc())
        .limit(20)
        .all()
    )
    history = [
        {"role": item.role, "content": item.content}
        for item in reversed(previous_messages)
    ]

    try:
        state, answer = run_supervisor(
            db,
            conversation,
            current_user.id,
            data.content.strip(),
            history,
        )
    except RuntimeError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    persist_exchange(
        db,
        conversation,
        data.content.strip(),
        answer,
        ",".join(state.route) or "supervisor",
        state.pending_approval_id,
    )
    messages = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conversation.id)
        .order_by(ConversationMessage.created_at.desc(), ConversationMessage.id.desc())
        .limit(2)
        .all()
    )
    by_role = {item.role: item for item in messages}
    return {
        "conversation": conversation,
        "user_message": by_role["user"],
        "assistant_message": by_role["assistant"],
        "agents": state.route,
        "pending_approval_id": state.pending_approval_id,
    }


@router.get("/approvals", response_model=list[AgentApprovalResponse])
def list_approvals(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(AgentApproval)
        .filter(
            AgentApproval.user_id == current_user.id,
            AgentApproval.status == "pending",
        )
        .order_by(AgentApproval.created_at.asc())
        .all()
    )


@router.post(
    "/approvals/{approval_id}",
    response_model=AgentApprovalResponse,
)
def resolve_approval(
    approval_id: int,
    data: ApprovalDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    approval = (
        db.query(AgentApproval)
        .filter(
            AgentApproval.id == approval_id,
            AgentApproval.user_id == current_user.id,
        )
        .with_for_update()
        .first()
    )
    if approval is None:
        raise HTTPException(status_code=404, detail="Approval request not found.")
    if approval.status != "pending":
        raise HTTPException(
            status_code=409,
            detail=f"This action was already {approval.status}.",
        )

    if data.decision == "approve":
        if approval.action == "create_task":
            try:
                proposal = AgentTaskProposal.model_validate(approval.payload)
            except ValueError as exc:
                raise HTTPException(
                    status_code=422,
                    detail="Proposed task details are invalid.",
                ) from exc
            db.add(Task(
                user_id=current_user.id,
                title=proposal.title,
                status="pending",
                priority=proposal.priority,
                due_at=proposal.due_at,
            ))
            approval.result = f'Task "{proposal.title}" was created.'
        elif approval.action == "create_expense":
            try:
                proposal = AgentExpenseProposal.model_validate(approval.payload)
            except ValueError as exc:
                raise HTTPException(
                    status_code=422,
                    detail="Proposed expense details are invalid.",
                ) from exc
            if proposal.category and proposal.category not in EXPENSE_CATEGORIES:
                raise HTTPException(
                    status_code=422,
                    detail="Proposed expense category is invalid.",
                )
            db.add(Expense(
                user_id=current_user.id,
                title=proposal.title,
                amount=proposal.amount,
                category=proposal.category or classify_expense(proposal.title),
                category_source=(
                    "user" if proposal.category else "keyword_rules"
                ),
                transaction_type="expense",
                transaction_date=proposal.transaction_date,
            ))
            approval.result = (
                f'Expense "{proposal.title}" was recorded for {proposal.amount}.'
            )
        elif approval.action == "create_learning_topic":
            try:
                proposal = AgentLearningTopicProposal.model_validate(approval.payload)
            except ValueError as exc:
                raise HTTPException(
                    status_code=422,
                    detail="Proposed learning topic details are invalid.",
                ) from exc
            db.add(Learning(
                user_id=current_user.id,
                title=proposal.title,
                subject=proposal.subject,
                description=proposal.description,
                status="not_started",
                progress=0,
            ))
            approval.result = f'Learning topic "{proposal.title}" was added.'
        else:
            raise HTTPException(status_code=422, detail="Unsupported approved action.")
        approval.status = "approved"
        db.add(ConversationMessage(
            conversation_id=approval.conversation_id,
            role="assistant",
            content=approval.result,
            message_metadata={"approval_id": approval.id, "status": "approved"},
        ))
    else:
        approval.status = "rejected"
        approval.result = "The proposed change was rejected and was not applied."
        db.add(ConversationMessage(
            conversation_id=approval.conversation_id,
            role="assistant",
            content=approval.result,
            message_metadata={"approval_id": approval.id, "status": "rejected"},
        ))

    approval.resolved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(approval)
    return approval