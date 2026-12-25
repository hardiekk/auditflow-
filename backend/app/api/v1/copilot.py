from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context
from app.core.database import get_db
from app.models.copilot import AIConversation, AIMessage
from app.services.copilot_service import run_copilot_turn

router = APIRouter(prefix="/copilot", tags=["AI Copilot"])


class CopilotQueryPayload(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None
    shipment_id: str | None = None
    page_context: str | None = None


@router.post("/query")
def query_copilot(
    payload: CopilotQueryPayload,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Conversational, intent-routed AuditFlow AI Copilot with strict tenant isolation & memory."""
    return run_copilot_turn(
        db,
        org=ctx.organization,
        user=ctx.user,
        question=payload.question,
        conversation_id=payload.conversation_id,
        shipment_id=payload.shipment_id,
        page_context=payload.page_context,
    )


@router.get("/conversations")
def list_conversations(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """List current user's Copilot conversations within their organization."""
    rows = (
        db.query(AIConversation)
        .filter(
            AIConversation.organization_id == ctx.organization.id,
            AIConversation.user_id == ctx.user.id,
        )
        .order_by(AIConversation.updated_at.desc())
        .limit(20)
        .all()
    )
    return [
        {
            "id": c.id,
            "title": c.title,
            "last_intent": c.last_intent,
            "context_shipment_id": c.context_shipment_id,
            "updated_at": c.updated_at.isoformat(),
        }
        for c in rows
    ]


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Fetch a single Copilot conversation and its messages, scoped by org & user."""
    conv = (
        db.query(AIConversation)
        .filter(
            AIConversation.id == conversation_id,
            AIConversation.organization_id == ctx.organization.id,
            AIConversation.user_id == ctx.user.id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    msgs = (
        db.query(AIMessage)
        .filter(
            AIMessage.conversation_id == conv.id,
            AIMessage.organization_id == ctx.organization.id,
        )
        .order_by(AIMessage.created_at.asc())
        .all()
    )
    return {
        "id": conv.id,
        "title": conv.title,
        "last_intent": conv.last_intent,
        "context_shipment_id": conv.context_shipment_id,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "intent": m.intent,
                "mode": m.mode,
                "ai_status": m.ai_status,
                "links": m.links_json or [],
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Delete a Copilot conversation owned by the current user in the active organization."""
    conv = (
        db.query(AIConversation)
        .filter(
            AIConversation.id == conversation_id,
            AIConversation.organization_id == ctx.organization.id,
            AIConversation.user_id == ctx.user.id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    db.delete(conv)
    db.commit()
    return {"deleted": True, "id": conversation_id}
