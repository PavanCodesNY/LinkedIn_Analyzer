"""
LinkedIn Hook Analysis Pipeline - Configuration Management
Centralized configuration using Pydantic for type safety and validation.
"""

from typing import Optional, List, Dict
import os
from pathlib import Path
from pydantic import BaseSettings, Field, validator


class GoogleSheetsConfig(BaseSettings):
    """Google Sheets API configuration."""

    service_account_file: str = Field(..., env="GOOGLE_SERVICE_ACCOUNT_FILE")
    sheets_id: str = Field(..., env="GOOGLE_SHEETS_ID")
    sheet_name: str = Field(default="Sheet1", env="GOOGLE_SHEET_NAME")

    @validator("service_account_file")
    def validate_service_account_file(cls, v):
        """Validate that the service account file exists."""
        if not Path(v).exists():
            raise ValueError(f"Service account file not found: {v}")
        return v

    class Config:
        env_prefix = "GOOGLE_"


class PineconeConfig(BaseSettings):
    """Pinecone vector database configuration."""

    api_key: str = Field(..., env="PINECONE_API_KEY")
    environment: str = Field(..., env="PINECONE_ENVIRONMENT")
    index_name: str = Field(default="linkedin-hooks", env="PINECONE_INDEX_NAME")
    dimension: int = Field(default=300, env="VECTOR_DIMENSION")
    metric: str = Field(default="cosine", env="SIMILARITY_METRIC")

    class Config:
        env_prefix = "PINECONE_"


class EmbeddingConfig(BaseSettings):
    """Embedding model configuration."""

    model_name: str = Field(default="google/embeddinggemma-300m", env="EMBEDDING_MODEL_NAME")
    max_length: int = Field(default=512, env="EMBEDDING_MAX_LENGTH")
    batch_size: int = Field(default=32, env="EMBEDDING_BATCH_SIZE")
    huggingface_token: Optional[str] = Field(default=None, env="HUGGINGFACE_TOKEN")
    device: str = Field(default="auto", env="EMBEDDING_DEVICE")

    class Config:
        env_prefix = "EMBEDDING_"


class ProcessingConfig(BaseSettings):
    """Data processing configuration."""

    batch_size: int = Field(default=100, env="BATCH_SIZE")
    max_retries: int = Field(default=3, env="MAX_RETRIES")
    rate_limit_delay: float = Field(default=1.0, env="RATE_LIMIT_DELAY")
    follower_count: int = Field(default=3200, env="FOLLOWER_COUNT")

    class Config:
        env_prefix = "PROCESSING_"


class MongoDBConfig(BaseSettings):
    """MongoDB configuration."""

    uri: str = Field(default="mongodb://localhost:27017", env="MONGODB_URI")
    database: str = Field(default="linkedin_hooks", env="MONGODB_DATABASE")
    connection_timeout: int = Field(default=5000, env="MONGODB_CONNECTION_TIMEOUT")
    server_selection_timeout: int = Field(default=5000, env="MONGODB_SERVER_SELECTION_TIMEOUT")
    max_pool_size: int = Field(default=50, env="MONGODB_MAX_POOL_SIZE")

    class Config:
        env_prefix = "MONGODB_"


class LoggingConfig(BaseSettings):
    """Logging configuration."""

    level: str = Field(default="INFO", env="LOG_LEVEL")
    file: Optional[str] = Field(default="logs/pipeline.log", env="LOG_FILE")
    format: str = Field(
        default="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}",
        env="LOG_FORMAT"
    )
    rotation: str = Field(default="10 MB", env="LOG_ROTATION")
    retention: str = Field(default="30 days", env="LOG_RETENTION")

    class Config:
        env_prefix = "LOG_"


class AppConfig(BaseSettings):
    """Main application configuration."""

    # Sub-configurations
    google_sheets: GoogleSheetsConfig = GoogleSheetsConfig()
    mongodb: MongoDBConfig = MongoDBConfig()
    pinecone: PineconeConfig = PineconeConfig()
    embedding: EmbeddingConfig = EmbeddingConfig()
    processing: ProcessingConfig = ProcessingConfig()
    logging: LoggingConfig = LoggingConfig()

    # Application settings
    app_name: str = Field(default="LinkedIn Hook Analyzer", env="APP_NAME")
    version: str = Field(default="1.0.0", env="APP_VERSION")
    debug: bool = Field(default=False, env="DEBUG")

    # Pipeline operation settings
    operation_mode: str = Field(default="incremental", env="OPERATION_MODE")
    legacy_mode: bool = Field(default=False, env="LEGACY_MODE")

    # Data schema - column mapping from Google Sheets to internal format
    column_mapping: Dict[str, str] = Field(
        default={
            "Date": "Date",
            "Hook_Text (First 2 lines)": "Hook_Text",
            "Impressions": "Impressions",
            "Reactions": "Reactions",
            "Comments": "Comments",
            "Post_URL": "Post_URL"
        }
    )
    required_columns: List[str] = Field(
        default=["Hook_Text", "Impressions", "Reactions", "Comments", "Date", "Post_URL"]
    )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


def get_config() -> AppConfig:
    """Get application configuration instance."""
    return AppConfig()


def validate_config(config: AppConfig) -> bool:
    """
    Validate the configuration settings.

    Args:
        config: Application configuration instance

    Returns:
        True if configuration is valid

    Raises:
        ValueError: If configuration is invalid
    """
    try:
        # Validate Google Sheets configuration
        if not config.google_sheets.service_account_file:
            raise ValueError("Google service account file is required")

        if not config.google_sheets.sheets_id:
            raise ValueError("Google Sheets ID is required")

        # Validate MongoDB configuration (unless in legacy mode)
        if not config.legacy_mode:
            if not config.mongodb.uri:
                raise ValueError("MongoDB URI is required when not in legacy mode")

            if not config.mongodb.database:
                raise ValueError("MongoDB database name is required when not in legacy mode")

        # Validate Pinecone configuration
        if not config.pinecone.api_key:
            raise ValueError("Pinecone API key is required")

        if not config.pinecone.environment:
            raise ValueError("Pinecone environment is required")

        # Validate processing configuration
        if config.processing.batch_size <= 0:
            raise ValueError("Batch size must be positive")

        if config.processing.max_retries < 0:
            raise ValueError("Max retries cannot be negative")

        # Validate embedding configuration
        if config.embedding.max_length <= 0:
            raise ValueError("Embedding max length must be positive")

        if config.embedding.batch_size <= 0:
            raise ValueError("Embedding batch size must be positive")

        # Validate operation mode
        valid_modes = ["full", "incremental", "resync"]
        if config.operation_mode not in valid_modes:
            raise ValueError(f"Operation mode must be one of: {valid_modes}")

        return True

    except Exception as e:
        raise ValueError(f"Configuration validation failed: {str(e)}")


# Create global configuration instance
try:
    CONFIG = get_config()
    validate_config(CONFIG)
except Exception as e:
    print(f"Configuration error: {e}")
    print("Please check your .env file and ensure all required variables are set.")
    raise