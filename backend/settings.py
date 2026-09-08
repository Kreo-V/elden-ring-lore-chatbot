from __future__ import annotations

from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    groq_api_key: str | None = Field(default=None, alias="GROQ_API_KEY")
    pdf_data_dir: Path = Field(default=PROJECT_ROOT / "data" / "pdfs", alias="PDF_DATA_DIR")
    allowed_origins: Annotated[tuple[str, ...], NoDecode] = Field(
        default=("http://localhost:8000", "http://127.0.0.1:8000"),
        alias="ALLOWED_ORIGINS",
    )
    request_timeout_seconds: float = Field(default=90.0, alias="REQUEST_TIMEOUT_SECONDS", gt=0)
    requests_per_minute: int = Field(default=12, alias="REQUESTS_PER_MINUTE", ge=1, le=120)
    max_request_bytes: int = Field(default=8_192, alias="MAX_REQUEST_BYTES", ge=2_048)

    expected_pdf_names: tuple[str, str] = (
        "elden_ring_lore_main.pdf",
        "elden_ring_lore_timeline.pdf",
    )

    @field_validator("pdf_data_dir", mode="before")
    @classmethod
    def resolve_pdf_data_dir(cls, value: str | Path) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path.resolve()

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return tuple(origin.strip() for origin in value.split(",") if origin.strip())
        return value


settings = Settings()
