"""Initial schema with all core tables and seed data

Revision ID: 0001
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Seed data UUIDs (deterministic for reproducibility)
MTG_GAME_ID = "a0000000-0000-0000-0000-000000000001"
POKEMON_GAME_ID = "a0000000-0000-0000-0000-000000000002"
LORCANA_GAME_ID = "a0000000-0000-0000-0000-000000000003"


def upgrade() -> None:
    # --- game ---
    op.create_table(
        "game",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("code", sa.String, nullable=False, unique=True),
    )

    # --- set ---
    op.create_table(
        "set",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("game_id", UUID(as_uuid=True), sa.ForeignKey("game.id"), nullable=False),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("code", sa.String, nullable=False),
        sa.Column("release_date", sa.Date, nullable=True),
        sa.Column("pack_price_cents", sa.Integer, nullable=True),
        sa.Column("last_synced_at", sa.DateTime, nullable=True),
    )

    # --- card ---
    op.create_table(
        "card",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("set_id", UUID(as_uuid=True), sa.ForeignKey("set.id"), nullable=False),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("rarity", sa.String, nullable=True),
        sa.Column("pull_rate", sa.Numeric, nullable=True),
        sa.Column("external_id", sa.String, nullable=True),
    )

    # --- price_record ---
    op.create_table(
        "price_record",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("card_id", UUID(as_uuid=True), sa.ForeignKey("card.id"), nullable=False),
        sa.Column("price_cents", sa.Integer, nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("source", sa.String, nullable=False),
        sa.Column("fetched_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    # --- ev_trend ---
    op.create_table(
        "ev_trend",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("set_id", UUID(as_uuid=True), sa.ForeignKey("set.id"), nullable=False),
        sa.Column("ev_cents", sa.Integer, nullable=False),
        sa.Column("pack_price_cents", sa.Integer, nullable=False),
        sa.Column("calculated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    # --- store ---
    op.create_table(
        "store",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("address", sa.Text, nullable=True),
        sa.Column("inventory_url", sa.String, nullable=True),
        sa.Column("sync_interval_minutes", sa.Integer, nullable=True, server_default="60"),
    )

    # --- store_inventory ---
    op.create_table(
        "store_inventory",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("store_id", UUID(as_uuid=True), sa.ForeignKey("store.id"), nullable=False),
        sa.Column("set_id", UUID(as_uuid=True), sa.ForeignKey("set.id"), nullable=False),
        sa.Column("product_format", sa.String, nullable=True),
        sa.Column("in_stock", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    # --- user ---
    op.create_table(
        "user",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("display_name", sa.String, nullable=False),
        sa.Column("role", sa.String, nullable=False, server_default="parent"),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    # --- collection_entry ---
    op.create_table(
        "collection_entry",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("card_id", UUID(as_uuid=True), sa.ForeignKey("card.id"), nullable=False),
        sa.Column("condition", sa.String, nullable=False),
        sa.Column("quantity", sa.Integer, nullable=False, server_default="1"),
        sa.Column("added_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "card_id", "condition", name="uq_collection_user_card_condition"),
    )

    # --- wishlist_item ---
    op.create_table(
        "wishlist_item",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("card_id", UUID(as_uuid=True), sa.ForeignKey("card.id"), nullable=True),
        sa.Column("set_id", UUID(as_uuid=True), sa.ForeignKey("set.id"), nullable=True),
        sa.Column("target_price_cents", sa.Integer, nullable=True),
    )

    # --- notification ---
    op.create_table(
        "notification",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("type", sa.String, nullable=False),
        sa.Column("payload", JSONB, nullable=True),
        sa.Column("delivered", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    # --- notification_preference ---
    op.create_table(
        "notification_preference",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("alert_type", sa.String, nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("email_enabled", sa.Boolean, nullable=False, server_default="false"),
    )

    # --- product_format ---
    op.create_table(
        "product_format",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("set_id", UUID(as_uuid=True), sa.ForeignKey("set.id"), nullable=False),
        sa.Column("format_name", sa.String, nullable=False),
    )

    # --- Seed data: games ---
    op.execute(
        f"INSERT INTO game (id, name, code) VALUES "
        f"('{MTG_GAME_ID}', 'Magic: The Gathering', 'mtg'), "
        f"('{POKEMON_GAME_ID}', 'Pokemon', 'pokemon'), "
        f"('{LORCANA_GAME_ID}', 'Disney Lorcana', 'lorcana')"
    )


def downgrade() -> None:
    op.drop_table("product_format")
    op.drop_table("notification_preference")
    op.drop_table("notification")
    op.drop_table("wishlist_item")
    op.drop_table("collection_entry")
    op.drop_table("user")
    op.drop_table("store_inventory")
    op.drop_table("store")
    op.drop_table("ev_trend")
    op.drop_table("price_record")
    op.drop_table("card")
    op.drop_table("set")
    op.drop_table("game")
