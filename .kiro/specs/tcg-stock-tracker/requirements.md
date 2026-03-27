# Requirements Document

## Introduction

A TCG (Trading Card Game) stock tracker and set value analyzer for Magic: The Gathering (MTG) and Pokemon cards. The application helps collectors — including parents and kids getting into the hobby — track local store inventory, analyze which sets offer the best value when buying packs, and make informed purchasing decisions based on card prices and set composition.

## Glossary

- **TCG**: Trading Card Game; in this context refers to Magic: The Gathering and Pokemon card games
- **Set**: A named collection of cards released together (e.g., "Bloomburrow", "Scarlet & Violet")
- **Pack**: A sealed booster pack containing a random assortment of cards from a Set
- **EV (Expected Value)**: The average monetary value a collector can expect to receive from opening a Pack, calculated from card prices and pull rates
- **Pull Rate**: The statistical probability of obtaining a card of a given rarity from a Pack
- **Store**: A local retail location that sells TCG products
- **Inventory**: The current stock of Sets and Packs available at a Store
- **Tracker**: The TCG Stock Tracker application
- **Price_Feed**: An external data source providing current card market prices (e.g., TCGPlayer, Cardmarket)
- **Set_Analyzer**: The component responsible for calculating EV and value metrics for a Set
- **Stock_Monitor**: The component responsible for tracking and displaying Store inventory
- **User**: A person using the Tracker to monitor stock and analyze set value
- **Wishlist**: A User-defined list of specific cards or Sets the User wants to acquire
- **EV_Trend**: A time-series record of a Set's Expected Value over a defined period, used to visualize how a Set's value has changed historically
- **Trajectory**: A directional indicator (rising, falling, or stable) describing the recent movement of a Set's EV_Trend over a rolling window

---

## Requirements

### Requirement 1: Game and Set Catalog

**User Story:** As a collector, I want to browse available MTG and Pokemon sets, so that I can see what products exist and decide what to look for.

#### Acceptance Criteria

1. THE Tracker SHALL support Magic: The Gathering and Pokemon as distinct game types
2. THE Tracker SHALL display a catalog of Sets for each supported game, including the Set name, release date, and product types available (booster packs, bundles, etc.)
3. WHEN a new Set is officially announced or released, THE Tracker SHALL make it available in the catalog within 24 hours
4. WHEN a User selects a Set, THE Tracker SHALL display the Set's card list, rarity breakdown, and available product formats

---

### Requirement 2: Local Store Inventory Tracking

**User Story:** As a collector, I want to see which local stores have specific sets in stock, so that I can plan shopping trips efficiently.

#### Acceptance Criteria

1. THE Stock_Monitor SHALL allow Users to register local Stores by name and location
2. WHEN a User adds a Store, THE Stock_Monitor SHALL store the Store's name, address, and any associated online inventory URL
3. THE Stock_Monitor SHALL display current Inventory for each registered Store, showing which Sets and Pack types are available
4. WHEN a User manually updates a Store's Inventory, THE Stock_Monitor SHALL record the update with a timestamp
5. WHERE a Store provides a publicly accessible online inventory feed, THE Stock_Monitor SHALL automatically sync Inventory data at a configurable interval of no less than 1 hour
6. WHEN a Set the User has on their Wishlist comes into stock at a registered Store, THE Tracker SHALL notify the User

---

### Requirement 3: Pack Expected Value (EV) Analysis

**User Story:** As a collector, I want to know the expected value of opening packs from a given set, so that I can decide whether buying packs is a good investment.

#### Acceptance Criteria

1. WHEN a User requests EV analysis for a Set, THE Set_Analyzer SHALL calculate the EV by multiplying each card's current market price by its Pull Rate and summing the results across all cards in the Set
2. THE Set_Analyzer SHALL display the EV alongside the current retail Pack price, so the User can compare expected return against cost
3. WHEN card prices in the Price_Feed are updated, THE Set_Analyzer SHALL recalculate EV for affected Sets within 1 hour
4. THE Set_Analyzer SHALL display a confidence indicator based on the age of the price data used in the EV calculation
5. IF price data for more than 20% of cards in a Set is unavailable, THEN THE Set_Analyzer SHALL display a warning that the EV estimate is incomplete

---

### Requirement 4: Set Value Ranking and Recommendations

**User Story:** As a collector, I want to see which sets are currently the best value to buy, so that I can prioritize my spending.

#### Acceptance Criteria

1. THE Set_Analyzer SHALL rank all Sets within each game by EV-to-Pack-price ratio, from highest to lowest
2. THE Tracker SHALL display a "Best Value" list showing the top-ranked Sets for each game, updated whenever EV data changes
3. WHEN a Set's EV-to-Pack-price ratio exceeds 1.0 (EV greater than Pack cost), THE Tracker SHALL highlight the Set as a positive-value buy
4. THE Set_Analyzer SHALL distinguish between short-term price spikes and sustained value by tracking EV trends over a rolling 30-day window, as defined in Requirement 11
5. WHERE a User specifies a budget, THE Tracker SHALL filter the Best Value list to show only Sets with a Pack price within the User's budget

---

### Requirement 5: Card Price Tracking

**User Story:** As a collector, I want to track the market price of individual cards, so that I know what my collection is worth and when to buy or sell.

#### Acceptance Criteria

1. THE Tracker SHALL display the current market price for individual cards sourced from the Price_Feed
2. THE Tracker SHALL display a 30-day price history chart for each card
3. WHEN a card on the User's Wishlist drops below a User-defined target price, THE Tracker SHALL notify the User
4. THE Tracker SHALL support prices in at least USD and display the currency clearly alongside each price
5. IF the Price_Feed is unavailable, THEN THE Tracker SHALL display the most recently cached price and indicate the age of the cached data

---

### Requirement 6: Personal Collection Management

**User Story:** As a collector, I want to log the cards I own, so that I can track my collection's total value and avoid buying duplicates.

#### Acceptance Criteria

1. THE Tracker SHALL allow a User to add cards to a personal collection, specifying the card name, Set, condition, and quantity
2. THE Tracker SHALL calculate and display the total estimated market value of the User's collection based on current Price_Feed data
3. WHEN a card in the User's collection increases in value by more than 20% within a 7-day period, THE Tracker SHALL notify the User
4. THE Tracker SHALL allow a User to export their collection as a CSV file containing card name, Set, condition, quantity, and current price
5. IF a card is added to the collection that already exists in the collection with the same Set and condition, THEN THE Tracker SHALL increment the quantity rather than creating a duplicate entry

---

### Requirement 7: Wishlist Management

**User Story:** As a collector, I want to maintain a wishlist of cards and sets I'm looking for, so that I can get alerts when they become available or affordable.

#### Acceptance Criteria

1. THE Tracker SHALL allow a User to add individual cards or entire Sets to a Wishlist
2. WHEN a Wishlist item becomes available at a registered Store, THE Tracker SHALL notify the User with the Store name and current Inventory status
3. WHEN a Wishlist card's market price drops to or below a User-defined target price, THE Tracker SHALL notify the User
4. THE Tracker SHALL allow a User to remove items from the Wishlist at any time
5. THE Tracker SHALL display each Wishlist item alongside its current market price and nearest Store availability

---

### Requirement 8: Price Feed Integration

**User Story:** As a developer, I want the system to integrate with external price sources, so that card prices remain accurate and up to date.

#### Acceptance Criteria

1. THE Price_Feed SHALL fetch card price data from at least one external TCG pricing API (e.g., TCGPlayer, Scryfall for MTG; TCGPlayer for Pokemon)
2. THE Price_Feed SHALL cache fetched price data locally to reduce API call frequency and support offline use
3. WHEN the Price_Feed fetches new data, THE Price_Feed SHALL parse the response into a normalized internal price record containing card name, Set, game, price, currency, and timestamp
4. THE Price_Feed SHALL parse then serialize then parse a price record and produce an equivalent record (round-trip property)
5. IF the external pricing API returns an error response, THEN THE Price_Feed SHALL retry the request up to 3 times with exponential backoff before marking the feed as unavailable
6. THE Price_Feed SHALL refresh price data at a configurable interval with a minimum of 1 hour between full refreshes

---

### Requirement 9: Notifications

**User Story:** As a collector, I want to receive timely alerts about stock and price changes, so that I don't miss buying opportunities.

#### Acceptance Criteria

1. THE Tracker SHALL support in-app notifications for all alert types defined in these requirements
2. WHERE a User has configured email notifications, THE Tracker SHALL deliver alerts via email in addition to in-app notifications
3. THE Tracker SHALL allow a User to configure notification preferences, including enabling or disabling each alert type individually
4. WHEN a notification is generated, THE Tracker SHALL record it in a notification history accessible to the User
5. IF a notification cannot be delivered, THEN THE Tracker SHALL retain the notification in the history and mark it as undelivered

---

### Requirement 10: Multi-User Support (Parent and Child Profiles)

**User Story:** As a parent, I want separate profiles for myself and my son, so that we can each track our own collections and wishlists independently.

#### Acceptance Criteria

1. THE Tracker SHALL support multiple User profiles within a single installation
2. WHEN a new profile is created, THE Tracker SHALL assign it a unique identifier and allow the User to set a display name
3. THE Tracker SHALL keep each profile's collection, Wishlist, and notification preferences isolated from other profiles
4. WHEN switching between profiles, THE Tracker SHALL load the selected profile's data without requiring a full application restart
5. THE Tracker SHALL allow a User to designate a profile as a "parent" profile with the ability to view (but not modify) other profiles' collections and wishlists


---

### Requirement 11: EV Trend Analysis

**User Story:** As a collector, I want to see how a set's expected value has changed over time, so that I can identify the best time to buy packs and avoid purchasing during price spikes.

#### Acceptance Criteria

1. THE Set_Analyzer SHALL record each Set's calculated EV as a timestamped EV_Trend data point whenever EV is recalculated
2. THE Tracker SHALL display an EV_Trend chart for each Set showing EV over time, with a minimum of 30 days of historical data when available
3. THE Set_Analyzer SHALL compute a Trajectory indicator (rising, falling, or stable) for each Set based on the EV_Trend over a rolling 14-day window
4. THE Tracker SHALL display the Trajectory indicator alongside each Set's current EV on the Set detail page and the Best Value list
5. THE Tracker SHALL display an EV-versus-Pack-price comparison chart for each Set, plotting both the EV_Trend and the Pack retail price over time so the User can identify when a Set crosses from negative to positive EV
6. WHEN a Set's EV_Trend crosses above the Pack retail price (transitioning from negative to positive EV), THE Tracker SHALL notify the User that the Set has become a positive-value buy
7. THE Set_Analyzer SHALL generate a "best time to buy" signal for each Set by comparing the current EV_Trend position against historical EV patterns for that Set, indicating whether the current price is above, below, or near the historical average
8. IF fewer than 7 days of EV_Trend data are available for a Set, THEN THE Set_Analyzer SHALL suppress the Trajectory indicator and "best time to buy" signal and display a message that insufficient data is available

---

### Requirement 12: Local Deployment and Source Control

**User Story:** As a developer, I want the application to run locally on my home machine and be version-controlled in GitHub, so that I can develop, deploy, and maintain it without cloud hosting costs.

#### Acceptance Criteria

1. THE Tracker SHALL run entirely on a single local machine without requiring external cloud hosting or remote server infrastructure
2. THE Tracker SHALL store all persistent data (collections, inventory, price cache, EV_Trend history) locally on the host machine's filesystem or a local database
3. THE Tracker SHALL provide a documented setup process that allows a User to install and run the application using either Docker or a scripted local install (e.g., a single setup command)
4. WHEN a User clones the Tracker's GitHub repository and follows the documented setup process, THE Tracker SHALL be fully operational within 10 minutes on a standard development machine
5. THE Tracker SHALL include a Docker Compose configuration or equivalent that starts all required services (application, database, scheduled jobs) with a single command
6. THE Tracker SHALL be stored in a GitHub repository with version-controlled source code, configuration, and documentation
