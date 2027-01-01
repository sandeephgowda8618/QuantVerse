"""Settings, read from the environment or .env. No secret has a default value."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://quantverse:quantverse@127.0.0.1:5433/quantverse"
    data_dir: Path = Path("data")
    ollama_url: str = "http://127.0.0.1:11434"
    embed_model: str = "nomic-embed-text"
    # One model per role. Ask uses the lead and the writer; the rest only run when their role is switched on.
    planner_model: str = "qwen3:4b"
    lead_model: str = "llama3.1"
    specialist_model: str = "llama3.1"
    writer_model: str = "llama3.1"
    skeptic_model: str = "qwen2.5:7b"
    sentiment_model: str = "Xenova/finbert"      # small, runs inside the app
    alpaca_api_key: str = ""
    alpaca_secret_key: str = ""
    sec_contact: str = ""
    allow_signup: bool = True                    # off: only existing accounts can sign in
    cookie_secure: bool = False                  # on when served over https behind a proxy
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @property
    def options_dir(self) -> Path:
        return self.data_dir / "raw" / "options"


settings = Settings()
