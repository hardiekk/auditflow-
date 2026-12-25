from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context
from app.core.database import get_db
from app.models.system import Notification

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("")
def list_notifications(
    unread_only: bool = Query(False),
    limit: int = Query(30, ge=1, le=100),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    base = db.query(Notification).filter(
        Notification.organization_id == ctx.organization.id,
        Notification.user_id == ctx.user.id,
    )
    unread_count = base.filter(Notification.is_read.is_(False)).count()
    q = base.filter(Notification.is_read.is_(False)) if unread_only else base
    items = q.order_by(Notification.created_at.desc()).limit(limit).all()
    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "link": n.link,
                "is_read": n.is_read,
                "created_at": n.created_at,
            }
            for n in items
        ],
    }


@router.patch("/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(
            Notification.id == notification_id,
            Notification.organization_id == ctx.organization.id,
            Notification.user_id == ctx.user.id,
        )
        .first()
    )
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    return {"id": notif.id, "is_read": notif.is_read}


@router.post("/read-all")
def mark_all_read(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(
        Notification.organization_id == ctx.organization.id,
        Notification.user_id == ctx.user.id,
        Notification.is_read.is_(False),
    ).update({"is_read": True}, synchronize_session=False)
    db.commit()
    return {"status": "ok"}

