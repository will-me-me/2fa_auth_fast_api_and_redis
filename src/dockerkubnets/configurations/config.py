from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    REDIS_URL: str = "redis://localhost:6379/0"

    SECRET_KEY: str
    OTP_SECRET: str
    jwt_secret: str = "0a0013ee036f8cc488f42c8ca0aa29ad4f2b94e560be4316a4f0cf1c10fa7305"
    jwt_alg: str = "HS256"
    jwt_expire_minutes: int = 1440

    mongo_url: str = "mongodb://localhost:27017"
    mongo_root_username: str | None = None
    mongo_root_password: str | None = None

    model_config = SettingsConfigDict(
        env_file = ".env",
        extra = "ignore"
        )


settings = Settings()