from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    cors_allowed_origins: list[str] = [
        "https://albertoreal.com",
        "https://www.albertoreal.com",
        "http://localhost:4200",
    ]
    database_url: str = ""
    vapid_private_key: str = ""
    vapid_public_key: str = ""
    vapid_subject: str = "mailto:admin@albertoreal.com"
    allowed_user_azp: list[str] = ["portfolio-spa-local", "portfolio-spa-prod"]
    sender_azp: str = "notify-sender"
    sender_role: str = "notify:send"
    auth_disabled: bool = False


settings = Settings()
