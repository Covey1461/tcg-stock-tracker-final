from fastapi import FastAPI

from app.routers import catalog, collection, ev, notifications, prices, stores, users, wishlist

app = FastAPI(
    title="TCG Stock Tracker",
    description="Track MTG and Pokemon card inventory, analyze pack EV, and manage collections.",
    version="0.1.0",
)

app.include_router(users.router, prefix="/api")
app.include_router(catalog.router, prefix="/api")
app.include_router(stores.router, prefix="/api")
app.include_router(prices.router, prefix="/api")
app.include_router(ev.router, prefix="/api")
app.include_router(collection.router, prefix="/api")
app.include_router(wishlist.router, prefix="/api")
app.include_router(notifications.router, prefix="/api")


@app.get("/health")
def health_check():
    return {"status": "ok"}
