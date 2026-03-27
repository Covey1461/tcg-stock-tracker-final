"""Store inventory auto-sync service.

Provides a scheduler hook that fetches inventory data from a store's
inventory_url and updates store_inventory records accordingly.
"""

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.store import Store

logger = logging.getLogger(__name__)


def sync_store_inventory(store_id: str, db: Session) -> dict:
    """Sync inventory for a store from its inventory_url.

    Args:
        store_id: UUID of the store to sync.
        db: SQLAlchemy database session.

    Returns:
        A dict summarising the sync result.
    """
    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        logger.warning("sync_store_inventory: store %s not found", store_id)
        return {"status": "error", "detail": "Store not found"}

    if not store.inventory_url:
        logger.info(
            "sync_store_inventory: store %s (%s) has no inventory_url, skipping",
            store_id,
            store.name,
        )
        return {"status": "skipped", "detail": "No inventory URL configured"}

    # --- Placeholder: fetch and parse inventory feed ---
    logger.info(
        "sync_store_inventory: attempting to fetch inventory from %s for store %s (%s)",
        store.inventory_url,
        store_id,
        store.name,
    )

    # TODO: Implement actual HTTP fetch + parsing once feed format is defined.
    # For now, log the attempt and return a stub response.

    return {
        "status": "stub",
        "detail": f"Inventory sync attempted for store '{store.name}' from {store.inventory_url}",
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }
