import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.notification import Notification
from app.models.notification_preference import NotificationPreference
from app.models.user import User
from app.schemas.notification import (
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
)

router = APIRouter(prefix="/users", tags=["notifications"])


def _get_user_or_404(user_id: uuid.UUID, db: Session) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/{user_id}/notifications", response_model=list[NotificationResponse])
def list_notifications(user_id: uuid.UUID, db: Session = Depends(get_db)):
    """Return notification history for a user, newest first."""
    _get_user_or_404(user_id, db)
    notifications = (
        db.query(Notification)
        .filter(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    return notifications


@router.put(
    "/{user_id}/notifications/preferences",
    response_model=list[NotificationPreferenceResponse],
)
def upsert_preferences(
    user_id: uuid.UUID,
    payload: list[NotificationPreferenceUpdate],
    db: Session = Depends(get_db),
):
    """Configure notification preferences (upsert by user_id + alert_type)."""
    _get_user_or_404(user_id, db)

    results = []
    for pref_update in payload:
        existing = (
            db.query(NotificationPreference)
            .filter(
                NotificationPreference.user_id == user_id,
                NotificationPreference.alert_type == pref_update.alert_type,
            )
            .first()
        )
        if existing:
            existing.enabled = pref_update.enabled
            existing.email_enabled = pref_update.email_enabled
            results.append(existing)
        else:
            new_pref = NotificationPreference(
                user_id=user_id,
                alert_type=pref_update.alert_type,
                enabled=pref_update.enabled,
                email_enabled=pref_update.email_enabled,
            )
            db.add(new_pref)
            results.append(new_pref)

    db.commit()
    for r in results:
        db.refresh(r)
    return results


@router.get(
    "/{user_id}/notifications/preferences",
    response_model=list[NotificationPreferenceResponse],
)
def get_preferences(user_id: uuid.UUID, db: Session = Depends(get_db)):
    """Get current notification preferences for a user."""
    _get_user_or_404(user_id, db)
    prefs = (
        db.query(NotificationPreference)
        .filter(NotificationPreference.user_id == user_id)
        .all()
    )
    return prefs
