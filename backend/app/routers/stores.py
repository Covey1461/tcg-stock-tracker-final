import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.set import Set
from app.models.store import Store
from app.models.store_inventory import StoreInventory
from app.schemas.store import (
    InventoryResponse,
    InventoryUpdate,
    StoreCreate,
    StoreResponse,
)

router = APIRouter(prefix="/stores", tags=["stores"])


@router.post("/", response_model=StoreResponse, status_code=status.HTTP_201_CREATED)
def create_store(payload: StoreCreate, db: Session = Depends(get_db)):
    """Register a new store."""
    store = Store(
        name=payload.name,
        address=payload.address,
        inventory_url=payload.inventory_url,
        sync_interval_minutes=payload.sync_interval_minutes,
    )
    db.add(store)
    db.commit()
    db.refresh(store)
    return store


@router.get("/", response_model=list[StoreResponse])
def list_stores(db: Session = Depends(get_db)):
    """List all registered stores."""
    return db.query(Store).order_by(Store.name).all()


@router.put("/{store_id}/inventory", response_model=list[InventoryResponse])
def update_inventory(
    store_id: uuid.UUID,
    items: list[InventoryUpdate],
    db: Session = Depends(get_db),
):
    """Manually update inventory for a store (upsert)."""
    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")

    now = datetime.now(timezone.utc)
    results: list[StoreInventory] = []

    for item in items:
        # Validate set exists
        card_set = db.query(Set).filter(Set.id == item.set_id).first()
        if not card_set:
            raise HTTPException(
                status_code=404,
                detail=f"Set {item.set_id} not found",
            )

        # Upsert: find existing record for same store + set + product_format
        existing = (
            db.query(StoreInventory)
            .filter(
                StoreInventory.store_id == store_id,
                StoreInventory.set_id == item.set_id,
                StoreInventory.product_format == item.product_format,
            )
            .first()
        )

        if existing:
            existing.in_stock = item.in_stock
            existing.updated_at = now
            results.append(existing)
        else:
            inv = StoreInventory(
                store_id=store_id,
                set_id=item.set_id,
                product_format=item.product_format,
                in_stock=item.in_stock,
                updated_at=now,
            )
            db.add(inv)
            results.append(inv)

    db.commit()
    for r in results:
        db.refresh(r)

    # Build responses with set_name
    responses = []
    for r in results:
        card_set = db.query(Set).filter(Set.id == r.set_id).first()
        responses.append(
            InventoryResponse(
                id=r.id,
                store_id=r.store_id,
                set_id=r.set_id,
                product_format=r.product_format,
                in_stock=r.in_stock,
                updated_at=r.updated_at,
                set_name=card_set.name if card_set else "Unknown",
            )
        )

    return responses


@router.get("/{store_id}/inventory", response_model=list[InventoryResponse])
def get_inventory(store_id: uuid.UUID, db: Session = Depends(get_db)):
    """Get current inventory for a store."""
    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")

    inventory = (
        db.query(StoreInventory)
        .filter(StoreInventory.store_id == store_id)
        .order_by(StoreInventory.updated_at.desc())
        .all()
    )

    responses = []
    for inv in inventory:
        card_set = db.query(Set).filter(Set.id == inv.set_id).first()
        responses.append(
            InventoryResponse(
                id=inv.id,
                store_id=inv.store_id,
                set_id=inv.set_id,
                product_format=inv.product_format,
                in_stock=inv.in_stock,
                updated_at=inv.updated_at,
                set_name=card_set.name if card_set else "Unknown",
            )
        )

    return responses
