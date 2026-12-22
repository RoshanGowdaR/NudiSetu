"""Centralized configuration for NudiSetu."""

from functools import lru_cache
from typing import Optional
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server Configuration
    host: str = Field(default="127.0.0.1", description="Server host interface")
    port: int = Field(default=8000, description="Server port")
    environment: str = Field(default="development", description="Runtime environment")
    log_level: str = Field(default="INFO", description="Log level")

    # PostgreSQL Configuration
    postgres_host: str = Field(default="127.0.0.1", description="PostgreSQL host")
    postgres_port: int = Field(default=5432, ge=1, le=65535, description="PostgreSQL port")
    postgres_db: str = Field(default="nudisetu_db", description="PostgreSQL database name")
    postgres_user: str = Field(default="nudisetu_user", description="PostgreSQL username")
    postgres_password: Optional[SecretStr] = Field(
        default=None, description="PostgreSQL password stored as SecretStr"
    )

    # Connection Pool Settings
    db_pool_size: int = Field(default=5, ge=1, le=50, description="Connection pool size")
    db_max_overflow: int = Field(default=10, ge=0, le=50, description="Max pool overflow")
    db_pool_timeout: int = Field(default=30, ge=1, description="Connection pool timeout in seconds")

    # Audio & WebSocket Gateway Configuration
    audio_sample_rate: int = Field(default=16000, description="Canonical audio sample rate in Hz")
    audio_channels: int = Field(default=1, description="Canonical audio channel count (mono)")
    audio_frame_duration_ms: int = Field(default=20, description="Audio frame duration in ms")
    audio_samples_per_frame: int = Field(default=320, description="Samples per audio frame")
    audio_payload_bytes: int = Field(default=640, description="Bytes of PCM audio per frame")
    audio_header_bytes: int = Field(default=8, description="Header bytes per frame")
    max_audio_frame_size_bytes: int = Field(default=1024, description="Max allowed binary frame size in bytes")
    max_audio_control_message_bytes: int = Field(
        default=4096, ge=256, le=65536, description="Max allowed JSON control message size in bytes"
    )
    max_audio_session_duration_seconds: int = Field(
        default=1800, ge=1, le=86400, description="Max session duration in seconds"
    )
    audio_frame_buffer_capacity: int = Field(
        default=100, ge=1, le=1000, description="Bounded in-memory audio frame buffer capacity"
    )
    audio_ack_interval_frames: int = Field(default=25, description="Acknowledge client every N frames (500ms)")

    # Voice Activity Detection (WebRTC VAD) Configuration
    vad_enabled: bool = Field(default=True, description="Enable real-time WebRTC VAD processing")
    vad_aggressiveness: int = Field(default=1, ge=0, le=3, description="WebRTC VAD aggressiveness mode (0-3)")
    vad_start_window_frames: int = Field(
        default=5, ge=1, le=50, description="Rolling window size in frames for speech onset detection"
    )
    vad_start_threshold: int = Field(
        default=3, ge=1, le=50, description="Positive speech frames required in start window"
    )
    vad_end_silence_frames: int = Field(
        default=15, ge=1, le=150, description="Consecutive silence frames before speech_ended (15 = 300ms)"
    )
    vad_pre_roll_frames: int = Field(
        default=5, ge=0, le=25, description="Bounded pre-roll frame buffer size (5 = 100ms)"
    )

    # Experimental Local STT Configuration (Disabled by default in Day 7)
    stt_enabled: bool = Field(
        default=False, description="Enable experimental local STT inference (disabled by default)"
    )
    stt_provider: str = Field(
        default="disabled", description="Selected local STT backend identifier ('disabled' by default)"
    )
    stt_timeout_seconds: float = Field(
        default=15.0, ge=0.5, le=120.0, description="Max seconds allowed per STT utterance inference"
    )
    stt_max_utterance_seconds: float = Field(
        default=30.0, ge=1.0, le=60.0, description="Max audio duration accepted per STT utterance"
    )

    cors_allowed_origins: list[str] = Field(
        default=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        description="Allowed CORS and WebSocket client origins",
    )

    @field_validator("host")
    @classmethod
    def validate_local_host_only(cls, v: str) -> str:
        """Enforce localhost binding for local development."""
        if v not in ("127.0.0.1", "localhost"):
            raise ValueError("In local development mode, server must bind strictly to 127.0.0.1 or localhost")
        return v

    @model_validator(mode="after")
    def validate_vad_thresholds(self) -> "Settings":
        """Ensure VAD start threshold cannot exceed the rolling start window size."""
        if self.vad_start_threshold > self.vad_start_window_frames:
            raise ValueError(
                f"vad_start_threshold ({self.vad_start_threshold}) cannot exceed "
                f"vad_start_window_frames ({self.vad_start_window_frames})"
            )
        return self

    def get_database_url(self, async_driver: bool = True) -> URL:
        """Safely construct a SQLAlchemy URL without string concatenation.
        
        Uses URL.create to safely escape credentials.
        """
        driver = "postgresql+asyncpg" if async_driver else "postgresql"
        raw_password = (
            self.postgres_password.get_secret_value()
            if self.postgres_password
            else ""
        )
        return URL.create(
            drivername=driver,
            username=self.postgres_user,
            password=raw_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retrieve cached application settings."""
    return Settings()
