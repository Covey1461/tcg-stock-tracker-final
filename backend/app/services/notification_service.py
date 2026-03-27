"""Notification Service — creates notifications and attempts email delivery."""

import logging
import uuid

from sqlalchemy.orm import Session

from app.models.notification import Notification
from app.models.notification_preference import NotificationPreference

logger = logging.getLogger(__name__)


def _attempt_email_delivery(user_id: uuid.UUID, notification_type: str, payload: dict) -> bool:
    """Stub/placeholder for email delivery.

    Logs the attempt and simulates success. In production this would integrate
    with an SMTP service or email API.
    """
    logger.info(
        "Email delivery attempt: user=%s type=%s payload=%s",
        user_id,
        notification_type,
        payload,
    )
    # Simulate success — return True for delivered, False for failure
    return True


def create_notification(
    user_id: uuid.UUID,
    notification_type: str,
    payload: dict,
    db: Session,
) -> Notification:
    """Create a notification, check user preferences, and attempt email if enabled.

    If email delivery fails the notification is still stored but marked as
    undelivered.
    """
    # Check if the user has this alert type enabled
    pref = (
        db.query(NotificationPreference)
        .filter(
            NotificationPreference.user_id == user_id,
            NotificationPreference.alert_type == notification_type,
        )
        .first()
    )

    # If a preference exists and the alert type is disabled, skip notification
    if pref and not pref.enabled:
        # Still record the notification but mark as delivered (silenced)
        notification = Notification(
            user_id=user_id,
            type=notification_type,
            payload=payload,
            delivered=True,
        )
        db.add(notification)
        db.commit()
        db.refresh(notification)
        return notification

    # Determine if email should be attempted
    email_enabled = pref.email_enabled if pref else False

    delivered = True
    if email_enabled:
        email_success = _attempt_email_delivery(user_id, notification_type, payload)
        if not email_success:
            delivered = False

    notification = Notification(
        user_id=user_id,
        type=notification_type,
        payload=payload,
        delivered=delivered,
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification
