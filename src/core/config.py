from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    LOGFIRE_TOKEN: SecretStr | None = None
    GOOGLE_API_KEY: SecretStr | None = None
    OLLAMA_URL: str | None = "http://localhost:11434/"

    @property
    def ollama_base_url(self) -> str:
        return self.OLLAMA_URL + "v1"


config = Settings()
