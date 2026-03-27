"""APScheduler background jobs for TCG Stock Tracker.

This module is run as a standalone process by the scheduler Docker service:
    python -m app.scheduler

Jobs:
  - Price feed refresh for each game at a configurable interval
  - EV recalculation for all sets after price refresh
  - Store inventory auto-sync for stores with inventory URLs
  - Notification trigger checks (price drops, value spikes, stock alerts, EV crossover)
"""

import logging

from apscheduler.schedulers.blocking import BlockingScheduler

from app.config import settings
from app.database import SessionLocal
from app.models.game import Game
from app.models.set import Set
from app.models.store import Store
from app.services.ev_service import recalculate_ev
from app.services.inventory_sync import sync_store_inventory
from app.services.notification_triggers import (
    check_collection_value_spikes,
    check_ev_positive_crossover,
    check_wishlist_price_drops,
    check_wishlist_stock_alerts,
)
from app.services.price_feed import refresh_prices

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def job_refresh_prices_and_ev() -> None:
    """Refresh prices for every game, then recalculate EV for all sets."""
    logger.info("Starting price refresh + EV recalculation job")
    db = SessionLocal()
    try:
        games = db.query(Game).all()
        for game in games:
            logger.info("Refreshing prices for game '%s' (%s)", game.name, game.code)
            try:
                result = refresh_prices(game.code, db)
                logger.info("Price refresh result for %s: %s", game.code, result)
            except Exception:
                logger.exception("Error refreshing prices for game %s", game.code)

        # Recalculate EV for every set
        sets = db.query(Set).all()
        for card_set in sets:
            logger.info("Recalculating EV for set '%s' (%s)", card_set.name, card_set.id)
            try:
                ev_result = recalculate_ev(card_set.id, db)
                logger.info("EV result for %s: %s", card_set.name, ev_result)
            except Exception:
                logger.exception("Error recalculating EV for set %s", card_set.id)
    except Exception:
        logger.exception("Unexpected error in price refresh + EV job")
    finally:
        db.close()


def job_sync_store_inventories() -> None:
    """Sync inventory for all stores that have an inventory URL configured."""
    logger.info("Starting store inventory sync job")
    db = SessionLocal()
    try:
        stores = db.query(Store).filter(Store.inventory_url.isnot(None)).all()
        for store in stores:
            logger.info("Syncing inventory for store '%s' (%s)", store.name, store.id)
            try:
                result = sync_store_inventory(str(store.id), db)
                logger.info("Inventory sync result for %s: %s", store.name, result)
            except Exception:
                logger.exception("Error syncing inventory for store %s", store.id)
    except Exception:
        logger.exception("Unexpected error in store inventory sync job")
    finally:
        db.close()


def job_check_notifications() -> None:
    """Run all notification trigger checks."""
    logger.info("Starting notification trigger checks")
    db = SessionLocal()
    try:
        try:
            alerts = check_wishlist_price_drops(db)
            logger.info("Wishlist price drop alerts created: %d", len(alerts))
        except Exception:
            logger.exception("Error checking wishlist price drops")

        try:
            spikes = check_collection_value_spikes(db)
            logger.info("Collection value spike alerts created: %d", len(spikes))
        except Exception:
            logger.exception("Error checking collection value spikes")

        try:
            stock = check_wishlist_stock_alerts(db)
            logger.info("Wishlist stock alerts created: %d", len(stock))
        except Exception:
            logger.exception("Error checking wishlist stock alerts")

        try:
            crossovers = check_ev_positive_crossover(db)
            logger.info("EV positive crossover alerts created: %d", len(crossovers))
        except Exception:
            logger.exception("Error checking EV positive crossover")
    except Exception:
        logger.exception("Unexpected error in notification trigger job")
    finally:
        db.close()


def main() -> None:
    """Configure and start the blocking scheduler."""
    interval_minutes = max(settings.price_refresh_interval_minutes, 60)
    logger.info(
        "Starting TCG Stock Tracker scheduler (price refresh interval: %d min)",
        interval_minutes,
    )

    scheduler = BlockingScheduler()

    scheduler.add_job(
        job_refresh_prices_and_ev,
        "interval",
        minutes=interval_minutes,
        id="price_refresh_and_ev",
        name="Price refresh + EV recalculation",
    )

    scheduler.add_job(
        job_sync_store_inventories,
        "interval",
        minutes=interval_minutes,
        id="store_inventory_sync",
        name="Store inventory auto-sync",
    )

    scheduler.add_job(
        job_check_notifications,
        "interval",
        minutes=interval_minutes,
        id="notification_triggers",
        name="Notification trigger checks",
    )

    scheduler.start()


if __name__ == "__main__":
    main()
