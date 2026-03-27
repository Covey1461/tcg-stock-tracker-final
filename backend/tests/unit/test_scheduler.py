"""Unit tests for the scheduler module."""

from unittest.mock import MagicMock, patch

from app.scheduler import (
    job_check_notifications,
    job_refresh_prices_and_ev,
    job_sync_store_inventories,
    main,
)


class TestJobRefreshPricesAndEv:
    """Tests for the price refresh + EV recalculation job."""

    @patch("app.scheduler.recalculate_ev")
    @patch("app.scheduler.refresh_prices")
    @patch("app.scheduler.SessionLocal")
    def test_refreshes_prices_for_each_game(self, mock_session_cls, mock_refresh, mock_ev):
        db = MagicMock()
        mock_session_cls.return_value = db

        game1 = MagicMock(name="mtg", code="mtg")
        game1.name = "Magic: The Gathering"
        game1.code = "mtg"
        game2 = MagicMock(name="pokemon", code="pokemon")
        game2.name = "Pokemon"
        game2.code = "pokemon"
        db.query.return_value.all.side_effect = [[game1, game2], []]

        mock_refresh.return_value = {"prices_updated": 5}

        job_refresh_prices_and_ev()

        assert mock_refresh.call_count == 2
        mock_refresh.assert_any_call("mtg", db)
        mock_refresh.assert_any_call("pokemon", db)
        db.close.assert_called_once()

    @patch("app.scheduler.recalculate_ev")
    @patch("app.scheduler.refresh_prices")
    @patch("app.scheduler.SessionLocal")
    def test_recalculates_ev_for_each_set(self, mock_session_cls, mock_refresh, mock_ev):
        db = MagicMock()
        mock_session_cls.return_value = db

        import uuid

        set1 = MagicMock()
        set1.id = uuid.uuid4()
        set1.name = "Test Set 1"
        set2 = MagicMock()
        set2.id = uuid.uuid4()
        set2.name = "Test Set 2"

        # First .all() returns games (empty), second returns sets
        db.query.return_value.all.side_effect = [[], [set1, set2]]

        mock_ev.return_value = {"ev_cents": 100}

        job_refresh_prices_and_ev()

        assert mock_ev.call_count == 2
        mock_ev.assert_any_call(set1.id, db)
        mock_ev.assert_any_call(set2.id, db)

    @patch("app.scheduler.recalculate_ev")
    @patch("app.scheduler.refresh_prices")
    @patch("app.scheduler.SessionLocal")
    def test_handles_price_refresh_error_gracefully(self, mock_session_cls, mock_refresh, mock_ev):
        db = MagicMock()
        mock_session_cls.return_value = db

        game = MagicMock()
        game.name = "MTG"
        game.code = "mtg"
        db.query.return_value.all.side_effect = [[game], []]

        mock_refresh.side_effect = Exception("API down")

        # Should not raise
        job_refresh_prices_and_ev()
        db.close.assert_called_once()

    @patch("app.scheduler.recalculate_ev")
    @patch("app.scheduler.refresh_prices")
    @patch("app.scheduler.SessionLocal")
    def test_handles_ev_error_gracefully(self, mock_session_cls, mock_refresh, mock_ev):
        db = MagicMock()
        mock_session_cls.return_value = db

        import uuid

        card_set = MagicMock()
        card_set.id = uuid.uuid4()
        card_set.name = "Broken Set"
        db.query.return_value.all.side_effect = [[], [card_set]]

        mock_ev.side_effect = Exception("DB error")

        # Should not raise
        job_refresh_prices_and_ev()
        db.close.assert_called_once()


class TestJobSyncStoreInventories:
    """Tests for the store inventory sync job."""

    @patch("app.scheduler.sync_store_inventory")
    @patch("app.scheduler.SessionLocal")
    def test_syncs_stores_with_inventory_url(self, mock_session_cls, mock_sync):
        db = MagicMock()
        mock_session_cls.return_value = db

        store = MagicMock()
        store.id = "abc-123"
        store.name = "Card Shop"
        store.inventory_url = "https://example.com/feed"
        db.query.return_value.filter.return_value.all.return_value = [store]

        mock_sync.return_value = {"status": "ok"}

        job_sync_store_inventories()

        mock_sync.assert_called_once_with("abc-123", db)
        db.close.assert_called_once()

    @patch("app.scheduler.sync_store_inventory")
    @patch("app.scheduler.SessionLocal")
    def test_handles_sync_error_gracefully(self, mock_session_cls, mock_sync):
        db = MagicMock()
        mock_session_cls.return_value = db

        store = MagicMock()
        store.id = "abc-123"
        store.name = "Broken Store"
        store.inventory_url = "https://example.com/feed"
        db.query.return_value.filter.return_value.all.return_value = [store]

        mock_sync.side_effect = Exception("Network error")

        # Should not raise
        job_sync_store_inventories()
        db.close.assert_called_once()


class TestJobCheckNotifications:
    """Tests for the notification trigger checks job."""

    @patch("app.scheduler.check_ev_positive_crossover")
    @patch("app.scheduler.check_wishlist_stock_alerts")
    @patch("app.scheduler.check_collection_value_spikes")
    @patch("app.scheduler.check_wishlist_price_drops")
    @patch("app.scheduler.SessionLocal")
    def test_runs_all_trigger_checks(
        self, mock_session_cls, mock_drops, mock_spikes, mock_stock, mock_crossover
    ):
        db = MagicMock()
        mock_session_cls.return_value = db

        mock_drops.return_value = []
        mock_spikes.return_value = []
        mock_stock.return_value = []
        mock_crossover.return_value = []

        job_check_notifications()

        mock_drops.assert_called_once_with(db)
        mock_spikes.assert_called_once_with(db)
        mock_stock.assert_called_once_with(db)
        mock_crossover.assert_called_once_with(db)
        db.close.assert_called_once()

    @patch("app.scheduler.check_ev_positive_crossover")
    @patch("app.scheduler.check_wishlist_stock_alerts")
    @patch("app.scheduler.check_collection_value_spikes")
    @patch("app.scheduler.check_wishlist_price_drops")
    @patch("app.scheduler.SessionLocal")
    def test_continues_on_individual_trigger_error(
        self, mock_session_cls, mock_drops, mock_spikes, mock_stock, mock_crossover
    ):
        db = MagicMock()
        mock_session_cls.return_value = db

        mock_drops.side_effect = Exception("DB error")
        mock_spikes.return_value = []
        mock_stock.return_value = []
        mock_crossover.return_value = []

        # Should not raise; remaining triggers still run
        job_check_notifications()

        mock_spikes.assert_called_once_with(db)
        mock_stock.assert_called_once_with(db)
        mock_crossover.assert_called_once_with(db)
        db.close.assert_called_once()


class TestMain:
    """Tests for the scheduler main entry point."""

    @patch("app.scheduler.BlockingScheduler")
    def test_adds_three_jobs_and_starts(self, mock_scheduler_cls):
        scheduler = MagicMock()
        mock_scheduler_cls.return_value = scheduler

        main()

        assert scheduler.add_job.call_count == 3
        job_ids = [call.kwargs["id"] for call in scheduler.add_job.call_args_list]
        assert "price_refresh_and_ev" in job_ids
        assert "store_inventory_sync" in job_ids
        assert "notification_triggers" in job_ids
        scheduler.start.assert_called_once()

    @patch("app.scheduler.BlockingScheduler")
    @patch("app.scheduler.settings")
    def test_enforces_minimum_interval(self, mock_settings, mock_scheduler_cls):
        mock_settings.price_refresh_interval_minutes = 30  # below minimum
        scheduler = MagicMock()
        mock_scheduler_cls.return_value = scheduler

        main()

        # All jobs should use 60 (the enforced minimum), not 30
        for call in scheduler.add_job.call_args_list:
            assert call.kwargs["minutes"] == 60
