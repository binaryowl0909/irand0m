from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    redis_url: str = "redis://localhost:6379"
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5444/transactions"
    currency_api_url: str = "https://api.frankfurter.app/latest"
    stream_name: str = "events"
    consumer_group: str = "event-processors"
    consumer_name: str = "worker-1"


settings = Settings()
