from fastapi import APIRouter, Depends
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Notification, NotificationRead, User
from ..schemas import NotificationOut
from ..services.scope import own_hospital_id

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def visible(user: User):
    """Patients see only their own notifications. Staff see their hospital's broadcasts. Platform admin sees none."""
    if user.role == "patient":
        return Notification.user_id == user.id
    if user.role == "super_admin":
        return Notification.id == -1
    return (Notification.user_id.is_(None)) & (Notification.hospital_id == own_hospital_id(user))


def is_read(user: User):
    return exists().where(NotificationRead.notification_id == Notification.id, NotificationRead.user_id == user.id)


@router.get("", response_model=list[NotificationOut])
def list_notifications(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Newest first, up to 40."""
    rows = db.execute(select(Notification, is_read(user).label("read"))
                      .where(visible(user)).order_by(Notification.id.desc()).limit(40)).all()
    return [NotificationOut(id=n.id, kind=n.kind, message=n.message, appointment_id=n.appointment_id,
                            created_at=n.created_at, read=bool(read)) for n, read in rows]


@router.get("/unread-count")
def unread_count(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    count = db.scalar(select(func.count(Notification.id)).where(visible(user), ~is_read(user))) or 0
    return {"unread": count}


@router.post("/read-all")
def read_all(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    unread_ids = db.scalars(select(Notification.id).where(visible(user), ~is_read(user))).all()
    for nid in unread_ids:
        db.add(NotificationRead(notification_id=nid, user_id=user.id))
    db.commit()
    return {"marked": len(unread_ids)}
