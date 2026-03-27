"""Notification triggers — functions called by the scheduler or after relevant operations.

Each function scans for conditions that warrant a notification and creates one
via the notification service.
"""

import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models.card import Card
from app.models.collection_entry import CollectionEntry
from app.models.ev_trend import EvTrend
from app.models.price_record import PriceRecord
from app.models.set import Set
from app.models.store_inventory import StoreInventory
from app.models.user import User
from app.models.wishlist_item import WishlistItem
from app.services.notification_service import create_notification

logger = logging.getLogger(__name__)


def check_wishlist_stock_alerts(db: Session) -> list:
    """For each user's wishlist items, check if any registered store now has
    the item in stock and create a 'stock_alert' notification.

    Requirements: 2.6, 7.2
    """
    created = []
    users = db.query(User).all()

    for user in users:
        wishlist_items = (
            db.query(WishlistItem)
            .filter(WishlistItem.user_id == user.id)
            .all()
        )
        for item in wishlist_items:
            # Determine which set_id to check
            target_set_id = item.set_id
            if not target_set_id and item.card_id:
                card = db.query(Card).filter(Card.id == item.card_id).first()
                if card:
                    target_set_id = card.set_id

            if not target_set_id:
                continue

            # Check if any store has this set in stock
            in_stock_entries = (
                db.query(StoreInventory)
                .filter(
                    StoreInventory.set_id == target_set_id,
                    StoreInventory.in_stock.is_(True),
                )
                .all()
            )

            for inv in in_stock_entries:
                store = inv.store
                store_name = store.name if store else "Unknown Store"
                payload = {
                    "wishlist_item_id": str(item.id),
                    "set_id": str(target_set_id),
                    "store_name": store_name,
                    "store_id": str(inv.store_id),
                }
                notif = create_notification(
                    user_id=user.id,
                    notification_type="stock_alert",
                    payload=payload,
                    db=db,
                )
                created.append(notif)

    return created


def check_wishlist_price_drops(db: Session) -> list:
    """For each user's wishlist card with a target_price, check if the current
    price is at or below the target and create a 'price_drop' notification.

    Requirements: 5.3, 7.3
    """
    created = []
    items = (
        db.query(WishlistItem)
        .filter(
            WishlistItem.card_id.isnot(None),
            WishlistItem.target_price_cents.isnot(None),
        )
        .all()
    )

    for item in items:
        latest_price = (
            db.query(PriceRecord)
            .filter(PriceRecord.card_id == item.card_id)
            .order_by(desc(PriceRecord.fetched_at))
            .first()
        )
        if not latest_price:
            continue

        if latest_price.price_cents <= item.target_price_cents:
            card = db.query(Card).filter(Card.id == item.card_id).first()
            card_name = card.name if card else "Unknown Card"
            payload = {
                "wishlist_item_id": str(item.id),
                "card_id": str(item.card_id),
                "card_name": card_name,
                "target_price_cents": item.target_price_cents,
                "current_price_cents": latest_price.price_cents,
            }
            notif = create_notification(
                user_id=item.user_id,
                notification_type="price_drop",
                payload=payload,
                db=db,
            )
            created.append(notif)

    return created


def check_collection_value_spikes(db: Session) -> list:
    """For each user's collection cards, check if the price increased >20%
    in the last 7 days and create a 'value_spike' notification.

    Requirements: 6.3
    """
    created = []
    now = datetime.now(timezone.utc)
    seven_days_ago = now - timedelta(days=7)

    entries = db.query(CollectionEntry).all()

    for entry in entries:
        # Get the oldest price within the 7-day window (price from ~7 days ago)
        old_price = (
            db.query(PriceRecord)
            .filter(
                PriceRecord.card_id == entry.card_id,
                PriceRecord.fetched_at <= seven_days_ago,
            )
            .order_by(desc(PriceRecord.fetched_at))
            .first()
        )
        if not old_price:
            continue

        # Get the latest price
        latest_price = (
            db.query(PriceRecord)
            .filter(PriceRecord.card_id == entry.card_id)
            .order_by(desc(PriceRecord.fetched_at))
            .first()
        )
        if not latest_price:
            continue

        if old_price.price_cents <= 0:
            continue

        pct_change = (
            (latest_price.price_cents - old_price.price_cents) / old_price.price_cents
        ) * 100

        if pct_change > 20:
            card = db.query(Card).filter(Card.id == entry.card_id).first()
            card_name = card.name if card else "Unknown Card"
            payload = {
                "card_id": str(entry.card_id),
                "card_name": card_name,
                "old_price_cents": old_price.price_cents,
                "new_price_cents": latest_price.price_cents,
                "pct_change": round(pct_change, 1),
            }
            notif = create_notification(
                user_id=entry.user_id,
                notification_type="value_spike",
                payload=payload,
                db=db,
            )
            created.append(notif)

    return created


def check_ev_positive_crossover(db: Session) -> list:
    """For each set, check if the latest EV crossed above the pack price
    (previous EV < pack price, current EV >= pack price) and create an
    'ev_positive' notification for all users.

    Requirements: 11.6
    """
    created = []
    sets = db.query(Set).all()

    for card_set in sets:
        # Get the two most recent EV trend points
        trends = (
            db.query(EvTrend)
            .filter(EvTrend.set_id == card_set.id)
            .order_by(desc(EvTrend.calculated_at))
            .limit(2)
            .all()
        )

        if len(trends) < 2:
            continue

        current = trends[0]  # most recent
        previous = trends[1]  # second most recent

        pack_price = current.pack_price_cents
        if pack_price <= 0:
            continue

        # Check crossover: previous EV < pack price AND current EV >= pack price
        if previous.ev_cents < pack_price and current.ev_cents >= pack_price:
            # Notify all users
            users = db.query(User).all()
            for user in users:
                payload = {
                    "set_id": str(card_set.id),
                    "set_name": card_set.name,
                    "ev_cents": current.ev_cents,
                    "pack_price_cents": pack_price,
                }
                notif = create_notification(
                    user_id=user.id,
                    notification_type="ev_positive",
                    payload=payload,
                    db=db,
                )
                created.append(notif)

    return created
