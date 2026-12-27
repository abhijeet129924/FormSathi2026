
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "FormSathi"
    APP_ENV: str = "development"
    DEBUG: bool = True

    GROQ_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    GROQ_MODEL: str = "qwen/qwen3.8-27b"
    GEMINI_MODEL: str = "gemini-3.8-flash"

    SERPAPI_API_KEY: str = ""

    DATABASE_URL: str

    CHROMA_PERSIST_DIRECTORY: str = "./storage/chroma"
    UPLOAD_DIRECTORY: str = "./storage/uploads"
    DRAFT_DIRECTORY: str = "./storage/drafts"
    MAX_UPLOAD_SIZE_MB: int = 15

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
