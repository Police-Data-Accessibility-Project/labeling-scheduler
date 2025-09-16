from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    max_booking_days_ahead: int = 10
    session_duration_hours: int = 1
    max_session_duration_hours: int = 2
    min_participants_for_confirmation: int = 1
    weekly_digest_day: int = 0  # Monday
    
    database_url: str = "sqlite:///./sessions.db"
    discord_token: str
    discord_guild_id: int
    notification_role_name: str = "notify"
    
    class Config:
        env_file = ".env"

settings = Settings()