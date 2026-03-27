"""EV Analysis Service — calculates pack EV, records trends, computes trajectory and buy signals."""

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from statistics import mean, stdev

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.card import Card
from app.models.ev_trend import EvTrend
from app.models.price_record import PriceRecord
from app.models.set import Set

# Confidence thresholds (hours)
HIGH_CONFIDENCE_HOURS = 2
MEDIUM_CONFIDENCE_HOURS = 24

# Incomplete data threshold
INCOMPLETE_DATA_THRESHOLD = 0.20

# Trajectory window
TRAJECTORY_WINDOW_DAYS = 14
MIN_DATA_DAYS = 7

# Trajectory percentage threshold
TRAJECTORY_THRESHOLD_PERCENT = 5.0


def recalculate_ev(
    set_id: uuid.UUID,
    db: Session,
) -> dict:
    """Compute EV = Σ(price_cents × pull_rate) for all cards in the set.

    Records an EvTrend data point and returns EV details including confidence
    and incomplete data warning.
    """
    card_set = db.query(Set).filter(Set.id == set_id).first()
    if not card_set:
        return {"error": "Set not found"}

    cards = db.query(Card).filter(Card.set_id == set_id).all()
    if not cards:
        return {"error": "No cards in set"}

    now = datetime.now(timezone.utc)
    ev_cents = 0
    cards_with_price = 0
    cards_with_both = 0
    oldest_price_age_hours: float | None = None

    for card in cards:
        # Get latest price record for this card
        latest_price = (
            db.query(PriceRecord)
            .filter(PriceRecord.card_id == card.id)
            .order_by(PriceRecord.fetched_at.desc())
            .first()
        )

        if latest_price is None:
            continue

        cards_with_price += 1

        # Track oldest price age
        fetched_at = latest_price.fetched_at
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=timezone.utc)
        age_hours = (now - fetched_at).total_seconds() / 3600
        if oldest_price_age_hours is None or age_hours > oldest_price_age_hours:
            oldest_price_age_hours = age_hours

        if card.pull_rate is None:
            continue

        cards_with_both += 1
        ev_cents += int(latest_price.price_cents * Decimal(str(card.pull_rate)))

    # Compute confidence
    if oldest_price_age_hours is None:
        confidence = "low"
    elif oldest_price_age_hours < HIGH_CONFIDENCE_HOURS:
        confidence = "high"
    elif oldest_price_age_hours < MEDIUM_CONFIDENCE_HOURS:
        confidence = "medium"
    else:
        confidence = "low"

    # Incomplete data warning
    total_cards = len(cards)
    cards_without_price = total_cards - cards_with_price
    incomplete_warning = (
        total_cards > 0 and (cards_without_price / total_cards) > INCOMPLETE_DATA_THRESHOLD
    )
    warning_message = None
    if incomplete_warning:
        pct = round(cards_without_price / total_cards * 100, 1)
        warning_message = (
            f"{pct}% of cards lack price data. EV estimate may be incomplete."
        )

    pack_price_cents = card_set.pack_price_cents or 0

    # Record EV trend data point
    trend_point = EvTrend(
        id=uuid.uuid4(),
        set_id=set_id,
        ev_cents=ev_cents,
        pack_price_cents=pack_price_cents,
        calculated_at=now,
    )
    db.add(trend_point)
    db.commit()

    return {
        "ev_cents": ev_cents,
        "pack_price_cents": pack_price_cents,
        "confidence": confidence,
        "incomplete_warning": incomplete_warning,
        "warning_message": warning_message,
        "calculated_at": now,
    }


def compute_trajectory(
    set_id: uuid.UUID,
    db: Session,
) -> str | None:
    """Compute trajectory (rising/falling/stable) over a 14-day rolling window.

    Returns None if fewer than 7 days of data are available.
    """
    now = datetime.now(timezone.utc)
    window_start = now - timedelta(days=TRAJECTORY_WINDOW_DAYS)

    trends = (
        db.query(EvTrend)
        .filter(
            EvTrend.set_id == set_id,
            EvTrend.calculated_at >= window_start,
        )
        .order_by(EvTrend.calculated_at.asc())
        .all()
    )

    if len(trends) < 2:
        return None

    # Check if data spans at least 7 days
    first_at = trends[0].calculated_at
    last_at = trends[-1].calculated_at
    if first_at.tzinfo is None:
        first_at = first_at.replace(tzinfo=timezone.utc)
    if last_at.tzinfo is None:
        last_at = last_at.replace(tzinfo=timezone.utc)

    span_days = (last_at - first_at).total_seconds() / 86400
    if span_days < MIN_DATA_DAYS:
        return None

    first_ev = trends[0].ev_cents
    last_ev = trends[-1].ev_cents

    if first_ev == 0:
        # Avoid division by zero; if starting from 0, any positive is rising
        if last_ev > 0:
            return "rising"
        elif last_ev < 0:
            return "falling"
        return "stable"

    pct_change = ((last_ev - first_ev) / abs(first_ev)) * 100

    if pct_change > TRAJECTORY_THRESHOLD_PERCENT:
        return "rising"
    elif pct_change < -TRAJECTORY_THRESHOLD_PERCENT:
        return "falling"
    return "stable"


def compute_best_time_to_buy(
    set_id: uuid.UUID,
    db: Session,
) -> str | None:
    """Compare current EV to historical mean ± 1 std dev.

    Returns None if fewer than 7 days of data are available.
    """
    now = datetime.now(timezone.utc)

    trends = (
        db.query(EvTrend)
        .filter(EvTrend.set_id == set_id)
        .order_by(EvTrend.calculated_at.asc())
        .all()
    )

    if len(trends) < 2:
        return None

    # Check if data spans at least 7 days
    first_at = trends[0].calculated_at
    last_at = trends[-1].calculated_at
    if first_at.tzinfo is None:
        first_at = first_at.replace(tzinfo=timezone.utc)
    if last_at.tzinfo is None:
        last_at = last_at.replace(tzinfo=timezone.utc)

    span_days = (last_at - first_at).total_seconds() / 86400
    if span_days < MIN_DATA_DAYS:
        return None

    ev_values = [t.ev_cents for t in trends]
    current_ev = ev_values[-1]
    hist_mean = mean(ev_values)

    if len(ev_values) < 2:
        return None

    hist_stdev = stdev(ev_values)

    if current_ev < hist_mean - hist_stdev:
        return "below_average"
    elif current_ev > hist_mean + hist_stdev:
        return "above_average"
    return "near_average"
