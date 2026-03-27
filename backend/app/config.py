from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql://tcg:tcg@db:5432/tcg_stock_tracker"
    test_database_url: str = "postgresql://tcg:tcg@db:5432/tcg_stock_tracker_test"
    scryfall_api_base: str = "https://api.scryfall.com"
    tcgplayer_api_base: str = "https://api.tcgplayer.com"
    lorcana_api_base: str = "https://api.lorcana-api.com"
    price_refresh_interval_minutes: int = 60
    debug: bool = False

    model_config = {"env_prefix": "TCG_"}


settings = Settings()
