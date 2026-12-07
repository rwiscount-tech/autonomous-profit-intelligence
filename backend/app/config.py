from typing import Literal
from decimal import Decimal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    app_environment: Literal["development", "test", "production"] = "development"
    execution_mode: Literal["demonstration"] = "demonstration"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    postgres_host: str = Field(default="db", min_length=1)
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = Field(default="profit_intelligence", min_length=1)
    postgres_user: str = Field(default="profit_demo", min_length=1)
    postgres_password: SecretStr = Field(
        default=SecretStr("local-demo-password"), min_length=1
    )

    openai_api_key: SecretStr | None = None
    investigation_model: str = Field(default="gpt-5-mini", min_length=1, max_length=120)
    investigation_provider_timeout: float = Field(default=25, ge=2, le=40)
    investigation_input_per_million: Decimal | None = Field(default=None, ge=0)
    investigation_output_per_million: Decimal | None = Field(default=None, ge=0)
    enterprise_reader_password: SecretStr = SecretStr("local-reader-password")

    @field_validator("investigation_input_per_million", "investigation_output_per_million", mode="before")
    @classmethod
    def empty_price(cls, value):
        return None if value == "" else value

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )
