# Implementation Plan: TCG Stock Tracker

## Overview

Incremental implementation of the TCG Stock Tracker using Python/FastAPI backend, React/TypeScript frontend, PostgreSQL database, and Docker Compose orchestration. Tasks are ordered so each step builds on the previous, with property-based tests placed close to the code they validate.

## Tasks

- [x] 0. Prerequisites check and installation (cross-platform: macOS and Windows)
  - [x] 0.1 Detect OS and check for package manager
    - Detect operating system (macOS vs Windows)
    - macOS: check for Homebrew (`brew --version`), install if missing via official install script
    - Windows: check for winget (`winget --version`), which ships with Windows 10/11. If unavailable, fall back to providing direct download URLs for each tool
    - Create a `scripts/check-prerequisites.sh` (macOS/Linux) and `scripts/check-prerequisites.ps1` (Windows PowerShell) that automate all checks below

  - [x] 0.2 Check for Docker and Docker Compose
    - Verify Docker is installed and running (`docker --version`, `docker compose version`)
    - macOS: install via `brew install --cask docker`
    - Windows: install via `winget install Docker.DockerDesktop` or direct download from docker.com
    - Verify Docker daemon is running and accessible
    - _Requirements: 12.3, 12.5_

  - [x] 0.3 Check for Node.js and npm
    - Verify Node.js (>=18) and npm are installed (`node --version`, `npm --version`)
    - macOS: install via `brew install node`
    - Windows: install via `winget install OpenJS.NodeJS.LTS` or download from nodejs.org
    - _Requirements: 12.4_

  - [x] 0.4 Check for Python
    - Verify Python (>=3.11) is installed (`python3 --version` on macOS, `python --version` on Windows)
    - macOS: install via `brew install python`
    - Windows: install via `winget install Python.Python.3.12` or download from python.org
    - _Requirements: 12.4_

  - [x] 0.5 Check for Git
    - Verify Git is installed (`git --version`)
    - macOS: install via `brew install git`
    - Windows: install via `winget install Git.Git` or download from git-scm.com
    - Initialize git repo if not already initialized, create .gitignore with common exclusions (node_modules, __pycache__, .env, postgres data, etc.)
    - _Requirements: 12.6_

- [x] 1. Project scaffolding and Docker Compose setup
  - [x] 1.1 Create backend project structure with FastAPI, Pydantic, SQLAlchemy, Alembic, and Hypothesis dependencies
    - Create `backend/` directory with `main.py`, `requirements.txt`, `Dockerfile`
    - Include FastAPI, uvicorn, SQLAlchemy, alembic, psycopg2-binary, pydantic, httpx, apscheduler, hypothesis in requirements
    - Set up `backend/app/` package with `__init__.py`, `config.py`, `database.py`
    - _Requirements: 12.1, 12.2_

  - [x] 1.2 Create frontend project structure with React, TypeScript, and Recharts
    - Initialize React+TypeScript app in `frontend/` using Vite
    - Add axios and recharts dependencies
    - Create `Dockerfile` for frontend
    - _Requirements: 12.1_

  - [x] 1.3 Create Docker Compose configuration
    - Define services: `backend`, `frontend`, `db` (PostgreSQL), `scheduler`
    - Configure volumes for PostgreSQL data persistence on host filesystem
    - Set up health checks so backend waits for db readiness
    - Expose frontend on :3000, backend on :8000, db on :5432
    - _Requirements: 12.3, 12.4, 12.5_

  - [x] 1.4 Set up Alembic migrations and seed data for games
    - Initialize Alembic in `backend/`
    - Create initial migration with all core tables: game, set, card, price_record, ev_trend, store, store_inventory, user, collection_entry, wishlist_item, notification, notification_preference
    - Seed "Magic: The Gathering" (mtg) and "Pokemon" (pokemon) into the game table
    - _Requirements: 1.1, 12.2_

  - [x] 1.5 Create shared test configuration
    - Create `backend/tests/conftest.py` with test database fixtures, Hypothesis profiles
    - Create `backend/tests/unit/` and `backend/tests/property/` directories
    - _Requirements: 12.2_

- [x] 2. Checkpoint - Verify project scaffolding
  - Ensure Docker Compose starts all services, migrations run, and seed data is present. Ask the user if questions arise.

- [x] 3. User Profile Service and multi-user support
  - [x] 3.1 Implement User model and profile CRUD endpoints
    - Create `backend/app/models/user.py` with SQLAlchemy User model (id, display_name, role, created_at)
    - Create `backend/app/schemas/user.py` with Pydantic schemas
    - Create `backend/app/routers/users.py` with POST /api/users, GET /api/users, GET /api/users/{user_id}
    - _Requirements: 10.1, 10.2_

  - [x] 3.2 Implement parent read-only view endpoint
    - Add GET /api/users/{user_id}/view/{target_user_id} that returns target user's collection and wishlist
    - Reject requests where the requesting user is not a parent
    - _Requirements: 10.5_

  - [ ]* 3.3 Write property test for profile uniqueness (Property 29)
    - **Property 29: Profile uniqueness**
    - Generate random batches of profiles, verify unique IDs and correct count
    - **Validates: Requirements 10.1, 10.2**

  - [ ]* 3.4 Write property test for profile data isolation (Property 30)
    - **Property 30: Profile data isolation**
    - Generate random operations on two profiles, verify isolation
    - **Validates: Requirements 10.3**

  - [ ]* 3.5 Write property test for parent read-only access (Property 31)
    - **Property 31: Parent read-only access**
    - Generate random parent/child combos, verify read succeeds and write fails
    - **Validates: Requirements 10.5**

- [x] 4. Set Catalog Service
  - [x] 4.1 Implement Set and Card models and catalog endpoints
    - Create `backend/app/models/set.py` with Set model (id, game_id, name, code, release_date, pack_price_cents, last_synced_at)
    - Create `backend/app/models/card.py` with Card model (id, set_id, name, rarity, pull_rate, external_id)
    - Create `backend/app/models/product_format.py` with ProductFormat model
    - Create `backend/app/schemas/catalog.py` with Pydantic schemas
    - Create `backend/app/routers/catalog.py` with GET /api/games, GET /api/games/{game_id}/sets, GET /api/sets/{set_id}
    - _Requirements: 1.1, 1.2, 1.4_

  - [x] 4.2 Implement catalog sync from external APIs
    - Create `backend/app/services/catalog_sync.py` with Scryfall set/card sync for MTG
    - Add POST /api/sets/sync endpoint to trigger sync
    - _Requirements: 1.3_

  - [ ]* 4.3 Write property test for set data completeness (Property 1)
    - **Property 1: Set data completeness**
    - Generate random sets, verify all required fields present in response
    - **Validates: Requirements 1.2, 1.4**

- [x] 5. Store Inventory Service
  - [x] 5.1 Implement Store and StoreInventory models and CRUD endpoints
    - Create `backend/app/models/store.py` with Store model (id, name, address, inventory_url, sync_interval_minutes)
    - Create `backend/app/models/store_inventory.py` with StoreInventory model
    - Create `backend/app/schemas/store.py` with Pydantic schemas including sync_interval_minutes validation (min 60)
    - Create `backend/app/routers/stores.py` with POST /api/stores, GET /api/stores, PUT /api/stores/{store_id}/inventory, GET /api/stores/{store_id}/inventory
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

  - [x] 5.2 Implement store inventory auto-sync scheduler hook
    - Create `backend/app/services/inventory_sync.py` with `sync_store_inventory(store_id)` function
    - Parse publicly accessible inventory feed URL if provided
    - _Requirements: 2.5_

  - [ ]* 5.3 Write property test for store registration round-trip (Property 2)
    - **Property 2: Store registration round-trip**
    - Generate random store data, register and retrieve, verify field equality
    - **Validates: Requirements 2.1, 2.2**

  - [ ]* 5.4 Write property test for inventory update timestamp (Property 3)
    - **Property 3: Inventory update records timestamp**
    - Generate random inventory updates, verify timestamp ordering
    - **Validates: Requirements 2.4**

  - [ ]* 5.5 Write property test for inventory display completeness (Property 4)
    - **Property 4: Inventory display completeness**
    - Generate random store inventories, verify set name and format in response
    - **Validates: Requirements 2.3**

  - [ ]* 5.6 Write property test for minimum sync interval enforcement (Property 5)
    - **Property 5: Minimum sync interval enforcement**
    - Generate random intervals including values <60, verify rejection of invalid
    - **Validates: Requirements 2.5, 8.6**

- [x] 6. Price Feed Service
  - [x] 6.1 Implement PriceRecord model and price feed integration
    - Create `backend/app/models/price_record.py` with PriceRecord model
    - Create `backend/app/schemas/price.py` with Pydantic schemas including PriceRecord normalization
    - Create `backend/app/services/price_feed.py` with `refresh_prices(game)`, `fetch_card_price(card_id)`, `parse_price_record(raw)`, `serialize_price_record(record)`
    - Implement retry with exponential backoff (1s, 2s, 4s) up to 3 retries
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6_

  - [x] 6.2 Implement card price endpoints
    - Create `backend/app/routers/prices.py` with GET /api/cards/{card_id}/price, GET /api/cards/{card_id}/price/history
    - Return cached price with staleness indicator when feed is unavailable
    - Return 30-day price history
    - _Requirements: 5.1, 5.2, 5.4, 5.5_

  - [ ]* 6.3 Write property test for price record normalization (Property 22)
    - **Property 22: Price record normalization**
    - Generate random raw API responses, verify parsed record has all fields
    - **Validates: Requirements 8.3**

  - [ ]* 6.4 Write property test for price record serialization round-trip (Property 23)
    - **Property 23: Price record serialization round-trip**
    - Generate random price records, serialize then parse, verify equivalence
    - **Validates: Requirements 8.4**

  - [ ]* 6.5 Write property test for price feed cache round-trip (Property 24)
    - **Property 24: Price feed cache round-trip**
    - Generate random prices, cache and retrieve, verify match
    - **Validates: Requirements 8.2**

  - [ ]* 6.6 Write property test for card price matches latest record (Property 12)
    - **Property 12: Card price matches latest record**
    - Generate random cards with price histories, verify latest price returned
    - **Validates: Requirements 5.1**

  - [ ]* 6.7 Write property test for price history spans 30 days (Property 13)
    - **Property 13: Price history spans up to 30 days**
    - Generate random price histories >30 days, verify range coverage
    - **Validates: Requirements 5.2**

  - [ ]* 6.8 Write property test for price feed unavailability fallback (Property 15)
    - **Property 15: Price feed unavailability fallback**
    - Simulate feed unavailability, verify cached price with age indicator
    - **Validates: Requirements 5.5**

- [x] 7. Checkpoint - Verify core data layer and price feed
  - Ensure all tests pass, migrations are clean, price feed integration works with mocked external APIs. Ask the user if questions arise.

- [x] 8. EV Analysis Service
  - [x] 8.1 Implement EV calculation and trend recording
    - Create `backend/app/services/ev_service.py` with `recalculate_ev(set_id)` that computes EV = Σ(price × pull_rate)
    - Record EV_Trend data point on each recalculation
    - Compute confidence indicator based on price data age
    - Add incomplete data warning when >20% of cards lack prices
    - _Requirements: 3.1, 3.4, 3.5, 11.1_

  - [x] 8.2 Implement trajectory and best-time-to-buy signals
    - Add trajectory computation (rising/falling/stable) over 14-day rolling window
    - Suppress trajectory and buy signal when <7 days of data
    - Compute "best time to buy" signal comparing current EV to historical mean ± 1 std dev
    - _Requirements: 11.3, 11.7, 11.8_

  - [x] 8.3 Implement EV endpoints
    - Create `backend/app/routers/ev.py` with GET /api/sets/{set_id}/ev, GET /api/sets/{set_id}/ev/trend, GET /api/games/{game_id}/sets/ranking
    - Ranking endpoint returns sets sorted by EV-to-pack-price ratio descending
    - Support budget filter query parameter
    - _Requirements: 3.2, 4.1, 4.3, 4.5, 11.2, 11.4, 11.5_

  - [ ]* 8.4 Write property test for EV calculation correctness (Property 6)
    - **Property 6: EV calculation correctness**
    - Generate random card lists with prices and pull rates, verify EV = Σ(price × rate)
    - **Validates: Requirements 3.1**

  - [ ]* 8.5 Write property test for EV response completeness (Property 7)
    - **Property 7: EV response completeness**
    - Generate random EV responses, verify all required fields present
    - **Validates: Requirements 3.2, 11.4, 11.5**

  - [ ]* 8.6 Write property test for EV confidence reflects data staleness (Property 8)
    - **Property 8: EV confidence reflects data staleness**
    - Generate random price ages, verify confidence decreases with age
    - **Validates: Requirements 3.4**

  - [ ]* 8.7 Write property test for incomplete price data warning (Property 9)
    - **Property 9: Incomplete price data warning**
    - Generate random sets with varying missing price percentages, verify warning threshold
    - **Validates: Requirements 3.5**

  - [ ]* 8.8 Write property test for set ranking sort order (Property 10)
    - **Property 10: Set ranking is sorted by EV ratio**
    - Generate random sets with EV data, verify descending sort and >1.0 flag
    - **Validates: Requirements 4.1, 4.3**

  - [ ]* 8.9 Write property test for budget filter correctness (Property 11)
    - **Property 11: Budget filter correctness**
    - Generate random budgets and set lists, verify filter correctness
    - **Validates: Requirements 4.5**

  - [ ]* 8.10 Write property test for EV trend recording (Property 32)
    - **Property 32: EV trend recording**
    - Generate random EV recalculations, verify trend point created with timestamp
    - **Validates: Requirements 11.1**

  - [ ]* 8.11 Write property test for EV trend data range (Property 33)
    - **Property 33: EV trend data range**
    - Generate random trend data >30 days, verify endpoint returns ≥30 days
    - **Validates: Requirements 11.2**

  - [ ]* 8.12 Write property test for trajectory correctness (Property 34)
    - **Property 34: Trajectory correctness**
    - Generate random 14-day EV series, verify trajectory matches direction
    - **Validates: Requirements 11.3, 11.8**

  - [ ]* 8.13 Write property test for best time to buy signal (Property 36)
    - **Property 36: Best time to buy signal**
    - Generate random EV histories, verify buy signal matches mean comparison
    - **Validates: Requirements 11.7**

- [x] 9. Collection Service
  - [x] 9.1 Implement CollectionEntry model and collection endpoints
    - Create `backend/app/models/collection_entry.py` with CollectionEntry model and unique constraint on (user_id, card_id, condition)
    - Create `backend/app/schemas/collection.py` with Pydantic schemas
    - Create `backend/app/routers/collection.py` with POST /api/users/{user_id}/collection, GET /api/users/{user_id}/collection, GET /api/users/{user_id}/collection/value, GET /api/users/{user_id}/collection/export, DELETE /api/users/{user_id}/collection/{entry_id}
    - Implement deduplication: increment quantity on duplicate card+set+condition
    - Implement CSV export with card name, set, condition, quantity, current price columns
    - _Requirements: 6.1, 6.2, 6.4, 6.5_

  - [ ]* 9.2 Write property test for collection add round-trip with deduplication (Property 16)
    - **Property 16: Collection add round-trip with deduplication**
    - Generate random collection entries, verify round-trip and dedup behavior
    - **Validates: Requirements 6.1, 6.5**

  - [ ]* 9.3 Write property test for collection total value correctness (Property 17)
    - **Property 17: Collection total value correctness**
    - Generate random collections with prices, verify total = Σ(price × qty)
    - **Validates: Requirements 6.2**

  - [ ]* 9.4 Write property test for collection CSV export round-trip (Property 19)
    - **Property 19: Collection CSV export round-trip**
    - Generate random collections, export CSV, parse back, verify equivalence
    - **Validates: Requirements 6.4**

- [x] 10. Wishlist Service
  - [x] 10.1 Implement WishlistItem model and wishlist endpoints
    - Create `backend/app/models/wishlist_item.py` with WishlistItem model (card_id nullable, set_id nullable, target_price_cents)
    - Create `backend/app/schemas/wishlist.py` with Pydantic schemas with validation (either card_id or set_id, not both null)
    - Create `backend/app/routers/wishlist.py` with POST /api/users/{user_id}/wishlist, GET /api/users/{user_id}/wishlist, DELETE /api/users/{user_id}/wishlist/{item_id}
    - Include current market price and nearest store availability in GET response
    - _Requirements: 7.1, 7.4, 7.5_

  - [ ]* 10.2 Write property test for wishlist add and remove round-trip (Property 20)
    - **Property 20: Wishlist add and remove round-trip**
    - Generate random wishlist items, add/retrieve/remove, verify round-trip
    - **Validates: Requirements 7.1, 7.4, 7.5**

- [x] 11. Checkpoint - Verify all CRUD services
  - Ensure all tests pass for user profiles, catalog, stores, prices, EV, collection, and wishlist. Ask the user if questions arise.

- [x] 12. Notification Service
  - [x] 12.1 Implement Notification and NotificationPreference models and endpoints
    - Create `backend/app/models/notification.py` with Notification model (id, user_id, type, payload JSONB, delivered, created_at)
    - Create `backend/app/models/notification_preference.py` with NotificationPreference model
    - Create `backend/app/schemas/notification.py` with Pydantic schemas
    - Create `backend/app/routers/notifications.py` with GET /api/users/{user_id}/notifications, PUT /api/users/{user_id}/notifications/preferences
    - _Requirements: 9.1, 9.3, 9.4_

  - [x] 12.2 Implement notification generation logic
    - Create `backend/app/services/notification_service.py` with `create_notification(user_id, type, payload)`
    - Implement email delivery attempt when user has email enabled for alert type
    - Mark notification as undelivered on delivery failure
    - _Requirements: 9.2, 9.5_

  - [x] 12.3 Implement notification triggers across services
    - Wishlist stock alert: trigger when store inventory update matches a user's wishlist item (Req 2.6, 7.2)
    - Wishlist price drop: trigger when card price drops to/below target price (Req 5.3, 7.3)
    - Collection value spike: trigger when card price increases >20% in 7 days (Req 6.3)
    - EV positive crossover: trigger when set EV crosses above pack price (Req 11.6)
    - _Requirements: 2.6, 5.3, 6.3, 7.2, 7.3, 11.6_

  - [ ]* 12.4 Write property test for notification creation and history (Property 25)
    - **Property 25: Notification creation and history**
    - Generate random notifications, verify they appear in history
    - **Validates: Requirements 9.1, 9.4**

  - [ ]* 12.5 Write property test for email notification respects preferences (Property 26)
    - **Property 26: Email notification respects preferences**
    - Generate random preference configs, verify email sent/not-sent matches config
    - **Validates: Requirements 9.2**

  - [ ]* 12.6 Write property test for notification preference round-trip (Property 27)
    - **Property 27: Notification preference round-trip**
    - Generate random preferences, set and retrieve, verify round-trip
    - **Validates: Requirements 9.3**

  - [ ]* 12.7 Write property test for undelivered notification retention (Property 28)
    - **Property 28: Undelivered notification retention**
    - Simulate delivery failures, verify notification retained with delivered=false
    - **Validates: Requirements 9.5**

  - [ ]* 12.8 Write property test for wishlist price drop notification (Property 14)
    - **Property 14: Wishlist price drop notification**
    - Generate random wishlists and prices, verify notification on price drop
    - **Validates: Requirements 5.3, 7.3**

  - [ ]* 12.9 Write property test for collection value spike notification (Property 18)
    - **Property 18: Collection value spike notification**
    - Generate random price changes >20% over 7 days, verify notification
    - **Validates: Requirements 6.3**

  - [ ]* 12.10 Write property test for wishlist stock notification (Property 21)
    - **Property 21: Wishlist stock notification**
    - Generate random wishlist+store combos, verify stock notification
    - **Validates: Requirements 2.6, 7.2**

  - [ ]* 12.11 Write property test for EV positive crossover notification (Property 35)
    - **Property 35: EV positive crossover notification**
    - Generate random EV series crossing pack price, verify notification
    - **Validates: Requirements 11.6**

- [x] 13. Scheduler setup
  - [x] 13.1 Implement APScheduler background jobs
    - Create `backend/app/scheduler.py` with scheduled jobs:
      - Price feed refresh (configurable interval, min 1 hour)
      - EV recalculation for all sets after price refresh
      - Store inventory auto-sync for stores with inventory URLs
      - Notification trigger checks (price drops, value spikes, stock alerts)
    - Wire scheduler into Docker Compose as a separate service or embedded in backend
    - _Requirements: 2.5, 3.3, 8.6, 12.5_

- [x] 14. Checkpoint - Verify backend is complete
  - Ensure all backend endpoints work, scheduler runs jobs, notifications fire correctly. Ask the user if questions arise.

- [x] 15. React frontend - Core layout and routing
  - [x] 15.1 Set up app shell with routing and profile switching
    - Create app layout with navigation sidebar
    - Implement `ProfileSwitcher` component for switching between user profiles
    - Set up React Router with routes for all major views
    - _Requirements: 10.4_

  - [x] 15.2 Implement GameSelector component
    - Toggle between MTG and Pokemon, store selection in app state
    - _Requirements: 1.1_

- [x] 16. React frontend - Catalog and store views
  - [x] 16.1 Implement SetCatalog and SetDetail components
    - `SetCatalog`: browse sets for selected game, show name, release date, product types
    - `SetDetail`: card list, rarity breakdown, EV, trajectory indicator, EV trend chart (Recharts), EV-vs-pack-price chart
    - _Requirements: 1.2, 1.4, 3.2, 11.2, 11.4, 11.5_

  - [x] 16.2 Implement BestValueList component
    - Ranked sets by EV ratio, highlight positive-value sets (ratio >1.0)
    - Budget filter input
    - Show trajectory indicator alongside each set
    - _Requirements: 4.1, 4.2, 4.3, 4.5, 11.4_

  - [x] 16.3 Implement StoreManager component
    - Register/edit stores with name, address, inventory URL
    - View and manually update store inventory
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

- [x] 17. React frontend - Price, collection, wishlist, and notifications
  - [x] 17.1 Implement CardPriceView component
    - Display current price with currency, 30-day price history chart (Recharts)
    - Show staleness indicator when using cached data
    - _Requirements: 5.1, 5.2, 5.4, 5.5_

  - [x] 17.2 Implement CollectionManager component
    - Add cards to collection (card name, set, condition, quantity)
    - Display collection with current values, total estimated value
    - CSV export button
    - _Requirements: 6.1, 6.2, 6.4_

  - [x] 17.3 Implement WishlistManager component
    - Add/remove cards and sets, set target prices
    - Display current market price and nearest store availability per item
    - _Requirements: 7.1, 7.4, 7.5_

  - [x] 17.4 Implement NotificationCenter component
    - View notification history with type, timestamp, delivery status
    - Configure notification preferences (enable/disable per alert type, email toggle)
    - _Requirements: 9.1, 9.3, 9.4_

- [x] 18. Final checkpoint - Full integration verification
  - Ensure all tests pass, Docker Compose starts cleanly, frontend connects to backend, all features are wired end-to-end. Ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties from the design document (36 total)
- Unit tests validate specific examples and edge cases
- The backend uses Python (FastAPI, SQLAlchemy, Hypothesis) and the frontend uses React + TypeScript
