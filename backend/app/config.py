"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database Configuration
    database_url: str

    # OpenAI Configuration
    openai_api_key: str

    # Storage Configuration
    storage_path: str = "../storage"

    # Embedding Configuration
    embedding_model: str = "text-embedding-3-large"
    embedding_dimension: int = 1536

    # LLM Configuration
    llm_model: str = "gpt-4o"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 2048

    # Application Configuration
    app_name: str = "LexisAssist2"
    app_version: str = "1.0.0"
    debug: bool = False

    # Logging Configuration
    # FULL: All detailed logs including function starts, OCR pages, embeddings, etc.
    # PARTIAL: Function starts + detailed Q&A evaluation (document scores, chunk ratings, selections)
    # NONE: Only server initialization and errors
    logging_level: str = "PARTIAL"  # Options: FULL, PARTIAL, NONE

    # OCR Configuration
    ocr_enabled: bool = True
    tesseract_path: str = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    ocr_languages: str = "eng+heb"  # English and Hebrew
    ocr_dpi: int = 300
    ocr_confidence_threshold: int = 60
    ocr_text_density_threshold: int = 100  # Chars per page to consider scanned
    ocr_use_image_detection: bool = True  # Check for images in pages
    ocr_min_image_area_ratio: float = 0.3  # Min image area ratio for scanned detection

    # Search Configuration
    use_enhanced_document_search: bool = True
    document_relevance_threshold: float = 0.35  # Include documents with score >= 0.35
    paragraphs_per_relevant_doc: int = 5  # Get 5 paragraphs from each relevant document
    max_paragraphs_total: int = 100  # Maximum total paragraphs to send to LLM
    max_documents_for_qa: int = 100  # Maximum documents to consider in Q&A search (user-configurable via UI)
    prompts_directory: str = "app/prompts"

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
