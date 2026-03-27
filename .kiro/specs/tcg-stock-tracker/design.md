# Design Document: TCG Stock Tracker

## Overview

The TCG Stock Tracker is a locally-hosted web application for tracking Magic: The Gathering and Pokemon card inventory at local stores, analyzing pack expected value (EV), managing personal collections, and making informed purchasing decisions. It runs entirely on a single machine using Docker Compose, with a Python/FastAPI backend, a React frontend, a PostgreSQL database, and scheduled background jobs for price feed synchronization.

The system integrates with external pricing APIs (Scryfall for MTG, TCGPlayer for both MTG and Pokemon) to maintain up-to-date card prices, and uses those prices to compute EV metrics, trend analysis, and notifications. Multiple user profiles (parent/child) are supported within a single installation.

### Key Design Decisions

1. **Python + FastAPI backend**: Async-friendly, lightweight, good ecosystem for data processing and API integration. Well-suited for scheduled jobs via APScheduler or Celery.
2. **React + TypeScript frontend**: Component-based UI with strong charting library support (Recharts) for EV trend and price history visualizations.
3. **PostgreSQL**: Robust relational database for structured card/set/price data, time-series EV trends, and multi-user isolation. Runs locally in Docker.
4. **Docker Compose**: Single-command startup for app, database, and scheduler. Meets the "operational in 10 minutes" requirement.
5. **Scryfall API (MTG) + TCGPlayer API (Pokemon/MTG)**: Scryfall is free and comprehensive for MTG card data. TCGPlayer provides pricing for both games.

---

## Architecture

```mermaid
graph TB
    subgraph Docker Compose
        FE[React Frontend<br/>:3000]
        API[FastAPI Backend<br/>:8000]
        DB[(PostgreSQL<br/>:5432)]
        SCHED[Scheduler<br/>APScheduler]
    end

    subgraph External APIs
        SCRY[Scryfall API]
        TCGP[TCGPlayer API]
    end

    FE -->|REST API| API
    API --> DB
    SCHED --> API
    SCHED -->|fetch prices| SCRY
    SCHED -->|fetch prices| TCGP
    API -->|on-demand fetch| SCRY
    API -->|on-demand fetch| TCGP
```

### Request Flow

1. The React frontend communicates with the FastAPI backend over REST.
2. The backend reads/writes to PostgreSQL for all persistent data.
3. A scheduler process runs periodic jobs: price feed refresh, EV recalculation, inventory sync, and notification generation.
4. External API calls are made by the scheduler (periodic) and by the backend (on-demand for cache misses).

### Deployment Architecture

```mermaid
graph LR
    GH[GitHub Repo] -->|git clone| LOCAL[Local Machine]
    LOCAL -->|docker compose up| DC[Docker Compose]
    DC --> FE2[Frontend Container]
    DC --> API2[Backend Container]
    DC --> DB2[PostgreSQL Container]
```

---

## Components and Interfaces

### Backend Components

#### 1. Set Catalog Service (`catalog_service`)
- **Purpose**: Manages game types, sets, and card lists.
- **Interface**:
  - `GET /api/games` → list supported games
  - `GET /api/games/{game_id}/sets` → list sets for a game
  - `GET /api/sets/{set_id}` → set detail with card list, rarity breakdown, product formats
  - `POST /api/sets/sync` → trigger catalog sync from external APIs

#### 2. Store Inventory Service (`inventory_service`)
- **Purpose**: CRUD for stores and their inventory.
- **Interface**:
  - `POST /api/stores` → register a store (name, address, inventory URL)
  - `GET /api/stores` → list registered stores
  - `PUT /api/stores/{store_id}/inventory` → manually update inventory
  - `GET /api/stores/{store_id}/inventory` → current inventory for a store
  - Scheduler hook: `sync_store_inventory(store_id)` for auto-sync

#### 3. EV Analysis Service (`ev_service`)
- **Purpose**: Calculates pack EV, maintains EV trends, computes trajectory and "best time to buy" signals.
- **Interface**:
  - `GET /api/sets/{set_id}/ev` → current EV, pack price, ratio, confidence, trajectory
  - `GET /api/sets/{set_id}/ev/trend` → EV trend time series
  - `GET /api/games/{game_id}/sets/ranking` → sets ranked by EV-to-pack-price ratio
  - Internal: `recalculate_ev(set_id)` called by scheduler after price updates

#### 4. Price Feed Service (`price_feed_service`)
- **Purpose**: Fetches, caches, normalizes, and serves card price data.
- **Interface**:
  - `GET /api/cards/{card_id}/price` → current price (from cache or fresh fetch)
  - `GET /api/cards/{card_id}/price/history` → 30-day price history
  - Internal: `refresh_prices(game)` called by scheduler
  - Internal: `parse_price_record(raw) → PriceRecord` and `serialize_price_record(record) → str`

#### 5. Collection Service (`collection_service`)
- **Purpose**: Manages per-user card collections.
- **Interface**:
  - `POST /api/users/{user_id}/collection` → add card (deduplicates by set+condition)
  - `GET /api/users/{user_id}/collection` → list collection with current values
  - `GET /api/users/{user_id}/collection/value` → total collection value
  - `GET /api/users/{user_id}/collection/export` → CSV export
  - `DELETE /api/users/{user_id}/collection/{entry_id}` → remove entry

#### 6. Wishlist Service (`wishlist_service`)
- **Purpose**: Manages per-user wishlists for cards and sets.
- **Interface**:
  - `POST /api/users/{user_id}/wishlist` → add card or set
  - `GET /api/users/{user_id}/wishlist` → list with current prices and store availability
  - `DELETE /api/users/{user_id}/wishlist/{item_id}` → remove item

#### 7. Notification Service (`notification_service`)
- **Purpose**: Generates, stores, and delivers notifications.
- **Interface**:
  - `GET /api/users/{user_id}/notifications` → notification history
  - `PUT /api/users/{user_id}/notifications/preferences` → configure alert types, email toggle
  - Internal: `create_notification(user_id, type, payload)` → stores and optionally emails

#### 8. User Profile Service (`user_service`)
- **Purpose**: Multi-user profile management.
- **Interface**:
  - `POST /api/users` → create profile (display name, role: parent/child)
  - `GET /api/users` → list profiles
  - `GET /api/users/{user_id}` → profile detail
  - `GET /api/users/{user_id}/view/{target_user_id}` → parent read-only view of another profile

### Frontend Components

| Component | Purpose |
|---|---|
| `GameSelector` | Switch between MTG and Pokemon |
| `SetCatalog` | Browse sets, view card lists and rarity breakdowns |
| `SetDetail` | Set info, EV, trajectory, EV trend chart, EV-vs-pack-price chart |
| `BestValueList` | Ranked sets by EV ratio, budget filter |
| `StoreManager` | Register/edit stores, view/update inventory |
| `CardPriceView` | Individual card price + 30-day chart |
| `CollectionManager` | Add/view/export collection, total value display |
| `WishlistManager` | Add/remove wishlist items, price + availability display |
| `NotificationCenter` | View notification history, configure preferences |
| `ProfileSwitcher` | Switch between user profiles |

---

## Data Models

### Entity Relationship Diagram

```mermaid
erDiagram
    GAME ||--o{ SET : contains
    SET ||--o{ CARD : contains
    SET ||--o{ PRODUCT_FORMAT : offers
    CARD ||--o{ PRICE_RECORD : has
    CARD ||--o{ COLLECTION_ENTRY : tracked_in
    CARD ||--o{ WISHLIST_ITEM : wanted_as
    SET ||--o{ WISHLIST_ITEM : wanted_as
    SET ||--o{ EV_TREND : tracked_by
    SET ||--o{ STORE_INVENTORY : stocked_at
    STORE ||--o{ STORE_INVENTORY : holds
    USER ||--o{ COLLECTION_ENTRY : owns
    USER ||--o{ WISHLIST_ITEM : wants
    USER ||--o{ NOTIFICATION : receives
    USER ||--o{ NOTIFICATION_PREF : configures
```

### Core Tables

#### `game`
| Column | Type | Description |
|---|---|---|
| id | UUID (PK) | Unique identifier |
| name | VARCHAR | "Magic: The Gathering" or "Pokemon" |
| code | VARCHAR | "mtg" or "pokemon" |

#### `set`
| Column | Type | Description |
|---|---|---|
| id | UUID (PK) | Unique identifier |
| game_id | UUID (FK) | Reference to game |
| name | VARCHAR | Set name (e.g., "Bloomburrow") |
| code | VARCHAR | Set code (e.g., "blb") |
| release_date | DATE | Official release date |
| pack_price_cents | INTEGER | Retail pack price in cents |
| last_synced_at | TIMESTAMP | Last catalog sync time |

#### `card`
| Column | Type | Description |
|---|---|---|
| id | UUID (PK) | Unique identifier |
| set_id | UUID (FK) | Reference to set |
| name | VARCHAR | Card name |
| rarity | VARCHAR | common, uncommon, rare, mythic, etc. |
| pull_rate | DECIMAL | Probability of pulling from a pack |
| external_id | VARCHAR | ID from external API (Scryfall/TCGPlayer) |

#### `price_record`
| Column | Type | Description |
|---|---|---|
| id | UUID (PK) | Unique identifier |
| card_id | UUID (FK) | Reference to card |
| price_cents | INTEGER | Price in cents |
| currency | VARCHAR(3) | "USD" |
| source | VARCHAR | "scryfall" or "tcgplayer" |
| fetched_at | TIMESTAMP | When the price was fetched |

#### `ev_trend`
| Column | Type | Description |
|---|---|---|
| id | UUID (PK) | Unique identifier |
| set_id | UUID (FK) | Reference to set |
| ev_cents | INTEGER | Calculated EV in cents |
| pack_price_cents | INTEGER | Pack price at time of calculation |
| calculated_at | TIMESTAMP | When EV was calculated |

#### `store`
| Column | Type | Description |
|---|---|---|
| id | UUID (PK) | Unique identifier |
| name | VARCHAR | Store name |
| address | TEXT | Store address |
| inventory_url | VARCHAR | Optional online inventory feed URL |
| sync_interval_minutes | INTEGER | Auto-sync interval (min 60) |

#### `store_inventory`
| Column | Type | Description |
|---|---|---|
| id | UUID (PK) | Unique identifier |
| store_id | UUID (FK) | Reference to store |
| set_id | UUID (FK) | Reference to set |
| product_format | VARCHAR | "booster", "bundle", etc. |
| in_stock | BOOLEAN | Whether currently in stock |
| updated_at | TIMESTAMP | Last update time |

#### `user`
| Column | Type | Description |
|---|---|---|
| id | UUID (PK) | Unique identifier |
| display_name | VARCHAR | User's display name |
| role | VARCHAR | "parent" or "child" |
| created_at | TIMESTAMP | Profile creation time |

#### `collection_entry`
| Column | Type | Description |
|---|---|---|
| id | UUID (PK) | Unique identifier |
| user_id | UUID (FK) | Reference to user |
| card_id | UUID (FK) | Reference to card |
| condition | VARCHAR | "mint", "near_mint", "played", etc. |
| quantity | INTEGER | Number of copies |
| added_at | TIMESTAMP | When first added |

**Unique constraint**: (user_id, card_id, condition) — enforces deduplication per Requirement 6.5.

#### `wishlist_item`
| Column | Type | Description |
|---|---|---|
| id | UUID (PK) | Unique identifier |
| user_id | UUID (FK) | Reference to user |
| card_id | UUID (FK, nullable) | Reference to card (if card wishlist) |
| set_id | UUID (FK, nullable) | Reference to set (if set wishlist) |
| target_price_cents | INTEGER | Optional target price for alerts |

#### `notification`
| Column | Type | Description |
|---|---|---|
| id | UUID (PK) | Unique identifier |
| user_id | UUID (FK) | Reference to user |
| type | VARCHAR | Alert type (price_drop, stock_alert, ev_positive, value_spike, etc.) |
| payload | JSONB | Notification details |
| delivered | BOOLEAN | Whether successfully delivered |
| created_at | TIMESTAMP | When generated |

#### `notification_preference`
| Column | Type | Description |
|---|---|---|
| id | UUID (PK) | Unique identifier |
| user_id | UUID (FK) | Reference to user |
| alert_type | VARCHAR | Notification type |
| enabled | BOOLEAN | Whether this alert type is on |
| email_enabled | BOOLEAN | Whether to also send email |


---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Set data completeness

*For any* set in the catalog, the returned data shall contain the set name, release date, product types, card list, rarity breakdown, and available product formats.

**Validates: Requirements 1.2, 1.4**

### Property 2: Store registration round-trip

*For any* valid store name, address, and optional inventory URL, registering the store and then retrieving it shall return a store with all three fields matching the input.

**Validates: Requirements 2.1, 2.2**

### Property 3: Inventory update records timestamp

*For any* manual inventory update on a registered store, the recorded inventory entry shall have an `updated_at` timestamp that is at or after the time the update was initiated.

**Validates: Requirements 2.4**

### Property 4: Inventory display completeness

*For any* store with inventory entries, the inventory response shall include the set name and product format (pack type) for each entry.

**Validates: Requirements 2.3**

### Property 5: Minimum sync interval enforcement

*For any* configurable sync interval (store inventory sync or price feed refresh), setting the interval to a value less than 60 minutes shall be rejected by the system.

**Validates: Requirements 2.5, 8.6**

### Property 6: EV calculation correctness

*For any* set with known card prices and pull rates, the calculated EV shall equal the sum of (card price × pull rate) for all cards in the set.

**Validates: Requirements 3.1**

### Property 7: EV response completeness

*For any* set's EV response, the data shall include the calculated EV, the current retail pack price, the EV-to-pack-price ratio, a confidence indicator, and (when sufficient data exists) a trajectory indicator.

**Validates: Requirements 3.2, 11.4, 11.5**

### Property 8: EV confidence reflects data staleness

*For any* EV calculation, the confidence indicator shall decrease as the age of the oldest price data used in the calculation increases.

**Validates: Requirements 3.4**

### Property 9: Incomplete price data warning

*For any* set where more than 20% of cards lack price data, the EV response shall include a warning indicating the estimate is incomplete.

**Validates: Requirements 3.5**

### Property 10: Set ranking is sorted by EV ratio

*For any* game's set ranking list, the sets shall be sorted in descending order by EV-to-pack-price ratio, and any set with a ratio exceeding 1.0 shall be flagged as a positive-value buy.

**Validates: Requirements 4.1, 4.3**

### Property 11: Budget filter correctness

*For any* budget value and set of sets, the filtered "Best Value" list shall contain only sets whose pack price is less than or equal to the specified budget.

**Validates: Requirements 4.5**

### Property 12: Card price matches latest record

*For any* card with price data, the displayed current price shall match the most recent price record in the cache for that card.

**Validates: Requirements 5.1**

### Property 13: Price history spans up to 30 days

*For any* card with price records spanning more than 30 days, the price history endpoint shall return data points covering at least 30 days.

**Validates: Requirements 5.2**

### Property 14: Wishlist price drop notification

*For any* user with a wishlist card that has a target price, when the card's current market price drops to or below the target price, the system shall generate a notification for that user.

**Validates: Requirements 5.3, 7.3**

### Property 15: Price feed unavailability fallback

*For any* card price request when the external price feed is unavailable, the system shall return the most recently cached price along with an indicator of the cache age.

**Validates: Requirements 5.5**

### Property 16: Collection add round-trip with deduplication

*For any* valid card, set, condition, and quantity, adding the entry to a user's collection and then retrieving the collection shall return an entry with matching fields. If the same card+set+condition is added again, the quantity shall be incremented rather than creating a duplicate entry.

**Validates: Requirements 6.1, 6.5**

### Property 17: Collection total value correctness

*For any* user's collection with known card prices, the total estimated value shall equal the sum of (current price × quantity) for all collection entries.

**Validates: Requirements 6.2**

### Property 18: Collection value spike notification

*For any* card in a user's collection whose price increases by more than 20% within a 7-day period, the system shall generate a notification for that user.

**Validates: Requirements 6.3**

### Property 19: Collection CSV export round-trip

*For any* user's collection, exporting to CSV and then parsing the CSV shall recover all entries with card name, set, condition, quantity, and current price.

**Validates: Requirements 6.4**

### Property 20: Wishlist add and remove round-trip

*For any* card or set added to a user's wishlist, the item shall be retrievable from the wishlist with its current market price and nearest store availability. After removing the item, it shall no longer appear in the wishlist.

**Validates: Requirements 7.1, 7.4, 7.5**

### Property 21: Wishlist stock notification

*For any* user with a wishlist item (card or set) and any registered store that receives that item in stock, the system shall generate a notification for the user including the store name.

**Validates: Requirements 2.6, 7.2**

### Property 22: Price record normalization

*For any* raw API response from an external pricing source, the parsed price record shall contain card name, set, game, price, currency, and timestamp fields.

**Validates: Requirements 8.3**

### Property 23: Price record serialization round-trip

*For any* valid normalized price record, serializing and then parsing the record shall produce an equivalent record.

**Validates: Requirements 8.4**

### Property 24: Price feed cache round-trip

*For any* fetched price record, the record shall be stored in the local cache and retrievable without an additional external API call.

**Validates: Requirements 8.2**

### Property 25: Notification creation and history

*For any* alert type and user, generating a notification shall result in that notification appearing in the user's notification history.

**Validates: Requirements 9.1, 9.4**

### Property 26: Email notification respects preferences

*For any* user with email notifications enabled for a given alert type, generating that alert shall trigger an email delivery attempt. For any user with email disabled for that type, no email shall be sent.

**Validates: Requirements 9.2**

### Property 27: Notification preference round-trip

*For any* user and alert type, setting the preference to enabled or disabled and then retrieving preferences shall reflect the configured state.

**Validates: Requirements 9.3**

### Property 28: Undelivered notification retention

*For any* notification that fails delivery, the notification shall remain in the user's history with a `delivered` status of false.

**Validates: Requirements 9.5**

### Property 29: Profile uniqueness

*For any* set of created user profiles, each profile shall have a unique identifier, and the total number of retrievable profiles shall equal the number created.

**Validates: Requirements 10.1, 10.2**

### Property 30: Profile data isolation

*For any* two distinct user profiles, adding a card to one user's collection or wishlist shall not change the other user's collection or wishlist.

**Validates: Requirements 10.3**

### Property 31: Parent read-only access

*For any* parent profile viewing another user's collection or wishlist, the view shall succeed and return the target user's data. Any attempt by the parent to modify the target user's data through this view shall be rejected.

**Validates: Requirements 10.5**

### Property 32: EV trend recording

*For any* EV recalculation for a set, a new EV_Trend data point shall be created with the calculated EV, pack price, and a timestamp at or after the recalculation time.

**Validates: Requirements 11.1**

### Property 33: EV trend data range

*For any* set with more than 30 days of EV_Trend data, the trend endpoint shall return data points spanning at least 30 days.

**Validates: Requirements 11.2**

### Property 34: Trajectory correctness

*For any* set with at least 14 days of EV_Trend data, the trajectory indicator shall be "rising" if the EV trend is monotonically increasing over the 14-day window, "falling" if monotonically decreasing, and "stable" otherwise. For sets with fewer than 7 days of data, the trajectory shall be suppressed.

**Validates: Requirements 11.3, 11.8**

### Property 35: EV positive crossover notification

*For any* set whose EV_Trend crosses from below to above the pack retail price, the system shall generate a notification indicating the set has become a positive-value buy.

**Validates: Requirements 11.6**

### Property 36: Best time to buy signal

*For any* set with sufficient historical EV data (≥7 days), the "best time to buy" signal shall indicate "below average" when the current EV is below the historical mean, "above average" when above, and "near average" when within one standard deviation.

**Validates: Requirements 11.7**

---

## Error Handling

### External API Failures

- **Retry with backoff**: Price feed requests retry up to 3 times with exponential backoff (1s, 2s, 4s) before marking the feed as unavailable (Req 8.5).
- **Graceful degradation**: When the price feed is unavailable, the system serves cached prices with a staleness indicator (Req 5.5). EV calculations use the most recent cached data and adjust the confidence indicator accordingly (Req 3.4).
- **Incomplete data warnings**: If >20% of a set's cards lack price data, the EV response includes a warning (Req 3.5).

### Data Validation

- **Store sync interval**: Reject intervals below 60 minutes with a validation error (Req 2.5).
- **Price feed refresh interval**: Same minimum 60-minute enforcement (Req 8.6).
- **Collection deduplication**: On duplicate card+set+condition, increment quantity instead of erroring (Req 6.5).
- **Wishlist items**: Validate that either card_id or set_id is provided (not both null, not both set).

### Notification Delivery Failures

- **Retention**: Failed notifications are stored with `delivered=false` and remain in history (Req 9.5).
- **Email failures**: Email delivery failures do not block in-app notification storage. Failed emails are logged and the notification is marked as undelivered.

### Database Errors

- **Connection failures**: The API returns 503 with a descriptive message. The scheduler retries jobs on the next cycle.
- **Migration failures**: Docker Compose health checks ensure the database is ready before the API starts. Alembic migrations run on startup.

### Input Validation

- All API endpoints validate input using Pydantic models. Invalid requests return 422 with field-level error details.
- UUIDs are validated for format. Foreign key references are checked before insert.

---

## Testing Strategy

### Unit Tests

Unit tests cover specific examples, edge cases, and error conditions:

- **EV calculation**: Verify EV for a known set with fixed prices and pull rates.
- **Trajectory computation**: Test with known 14-day series (all rising, all falling, mixed).
- **Insufficient data suppression**: Test trajectory and buy signal with <7 days of data.
- **Price feed retry**: Simulate 3 consecutive API failures and verify feed is marked unavailable.
- **Collection deduplication**: Add same card twice, verify quantity increments.
- **CSV export format**: Verify column headers and data format for a known collection.
- **Budget filter edge cases**: Budget of 0, budget exactly equal to pack price.
- **Notification preference toggling**: Enable/disable specific alert types.
- **Parent access control**: Parent can view but not modify child's collection.

### Property-Based Tests

Property-based tests validate universal properties across randomly generated inputs. The project shall use **Hypothesis** (Python) as the property-based testing library.

**Configuration**:
- Each property test runs a minimum of 100 iterations (`@settings(max_examples=100)`)
- Each test is tagged with a comment referencing the design property:
  `# Feature: tcg-stock-tracker, Property {number}: {property_text}`

**Property test implementations** (one test per correctness property):

| Property | Test Description |
|---|---|
| 1 | Generate random sets, verify all required fields present in response |
| 2 | Generate random store data, register and retrieve, verify field equality |
| 3 | Generate random inventory updates, verify timestamp ordering |
| 4 | Generate random store inventories, verify set name and format in response |
| 5 | Generate random intervals including values <60, verify rejection of invalid |
| 6 | Generate random card lists with prices and pull rates, verify EV = Σ(price × rate) |
| 7 | Generate random EV responses, verify all required fields present |
| 8 | Generate random price ages, verify confidence decreases with age |
| 9 | Generate random sets with varying missing price percentages, verify warning threshold |
| 10 | Generate random sets with EV data, verify descending sort and >1.0 flag |
| 11 | Generate random budgets and set lists, verify filter correctness |
| 12 | Generate random cards with price histories, verify latest price returned |
| 13 | Generate random price histories >30 days, verify range coverage |
| 14 | Generate random wishlists and prices, verify notification on price drop |
| 15 | Simulate feed unavailability, verify cached price with age indicator |
| 16 | Generate random collection entries, verify round-trip and dedup behavior |
| 17 | Generate random collections with prices, verify total = Σ(price × qty) |
| 18 | Generate random price changes >20% over 7 days, verify notification |
| 19 | Generate random collections, export CSV, parse back, verify equivalence |
| 20 | Generate random wishlist items, add/retrieve/remove, verify round-trip |
| 21 | Generate random wishlist+store combos, verify stock notification |
| 22 | Generate random raw API responses, verify parsed record has all fields |
| 23 | Generate random price records, serialize then parse, verify equivalence |
| 24 | Generate random prices, cache and retrieve, verify match |
| 25 | Generate random notifications, verify they appear in history |
| 26 | Generate random preference configs, verify email sent/not-sent matches config |
| 27 | Generate random preferences, set and retrieve, verify round-trip |
| 28 | Simulate delivery failures, verify notification retained with delivered=false |
| 29 | Generate random profile batches, verify unique IDs and correct count |
| 30 | Generate random operations on two profiles, verify isolation |
| 31 | Generate random parent/child combos, verify read succeeds and write fails |
| 32 | Generate random EV recalculations, verify trend point created with timestamp |
| 33 | Generate random trend data >30 days, verify endpoint returns ≥30 days |
| 34 | Generate random 14-day EV series, verify trajectory matches direction |
| 35 | Generate random EV series crossing pack price, verify notification |
| 36 | Generate random EV histories, verify buy signal matches mean comparison |

### Test Organization

```
tests/
├── unit/
│   ├── test_ev_calculation.py
│   ├── test_trajectory.py
│   ├── test_price_feed.py
│   ├── test_collection.py
│   ├── test_notifications.py
│   └── test_access_control.py
├── property/
│   ├── test_catalog_properties.py
│   ├── test_store_properties.py
│   ├── test_ev_properties.py
│   ├── test_price_properties.py
│   ├── test_collection_properties.py
│   ├── test_wishlist_properties.py
│   ├── test_notification_properties.py
│   ├── test_profile_properties.py
│   └── test_trend_properties.py
└── conftest.py
```
