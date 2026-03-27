# Import all models so Alembic can detect them
from app.models.game import Game  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.set import Set  # noqa: F401
from app.models.card import Card  # noqa: F401
from app.models.product_format import ProductFormat  # noqa: F401
from app.models.price_record import PriceRecord  # noqa: F401
from app.models.store import Store  # noqa: F401
from app.models.store_inventory import StoreInventory  # noqa: F401
from app.models.ev_trend import EvTrend  # noqa: F401
from app.models.collection_entry import CollectionEntry  # noqa: F401
from app.models.wishlist_item import WishlistItem  # noqa: F401
from app.models.notification import Notification  # noqa: F401
from app.models.notification_preference import NotificationPreference  # noqa: F401
