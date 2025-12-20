"""Document metadata extraction service using OpenAI JSON mode."""
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any

from openai import OpenAI

from app.config import get_settings
from app.utils.prompts import get_metadata_extraction_prompt

logger = logging.getLogger(__name__)

settings = get_settings()


class MetadataExtractionError(Exception):
    """Exception raised when metadata extraction fails."""
    pass


class MetadataExtractionService:
    """Service for extracting structured metadata from documents using OpenAI."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = None,
        max_tokens: int = None
    ):
        """
        Initialize metadata extraction service.

        Args:
            api_key: OpenAI API key (uses settings if not provided)
            model: Model name (uses settings.ingestion_model if not provided)
            temperature: Sampling temperature (uses settings if not provided)
            max_tokens: Maximum tokens in response (uses settings if not provided)
        """
        self.client = OpenAI(api_key=api_key or settings.openai_api_key)
        self.model = model or settings.ingestion_model
        self.temperature = temperature if temperature is not None else settings.llm_temperature
        self.max_tokens = max_tokens or settings.llm_max_tokens
        self.metadata_prompt_template = get_metadata_extraction_prompt()

    def extract_metadata(
        self,
        text: str,
        filename: str = "Untitled Document",
        max_input_length: int = 100000
    ) -> Dict[str, Any]:
        """
        Extract structured metadata from a litigation document.

        Args:
            text: Full document text
            filename: Original filename for context
            max_input_length: Maximum characters to include (truncate if longer)

        Returns:
            Dictionary with keys: date, title, description, summary

        Raises:
            MetadataExtractionError: If extraction fails or JSON is invalid
        """
        if not text or not text.strip():
            raise ValueError("Document text cannot be empty")

        # Truncate if too long (to avoid token limits)
        if len(text) > max_input_length:
            logger.warning(
                f"Document text is {len(text)} chars, truncating to {max_input_length}"
            )
            text = text[:max_input_length] + "\n\n[... document truncated ...]"

        # Build prompt
        prompt = self.metadata_prompt_template.format(
            filename=filename,
            text=text
        )

        try:
            logger.info(f"Extracting metadata for document: {filename}")

            # Build request parameters
            request_params = {
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are an expert legal document analyzer. "
                                   "Extract structured metadata from litigation documents "
                                   "and return it as valid JSON."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "response_format": {"type": "json_object"}  # Enable JSON mode
            }

            # Only add temperature/max_tokens for non-GPT-5 models
            # GPT-5 models don't support these parameters
            if not self.model.startswith("gpt-5"):
                request_params["temperature"] = self.temperature
                request_params["max_tokens"] = self.max_tokens

            response = self.client.chat.completions.create(**request_params)

            raw_content = response.choices[0].message.content.strip()

            if not raw_content:
                raise MetadataExtractionError("Generated metadata is empty")

            # Parse JSON response
            try:
                metadata = json.loads(raw_content)
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON from LLM for {filename}: {raw_content}")
                raise MetadataExtractionError(f"Invalid JSON response: {str(e)}")

            # Validate required fields
            required_fields = ["date", "title", "description", "summary"]
            missing_fields = [field for field in required_fields if field not in metadata]

            if missing_fields:
                logger.error(f"Missing fields in metadata for {filename}: {missing_fields}")
                logger.error(f"Raw response: {raw_content}")
                raise MetadataExtractionError(
                    f"Missing required fields in JSON response: {', '.join(missing_fields)}"
                )

            # Validate and clean metadata
            metadata = self._validate_and_clean_metadata(metadata, filename)

            logger.info(
                f"Extracted metadata for {filename}: "
                f"title='{metadata['title']}', "
                f"date={metadata['date']}, "
                f"{response.usage.total_tokens} tokens used"
            )

            return metadata

        except MetadataExtractionError:
            # Re-raise metadata extraction errors
            raise
        except Exception as e:
            logger.error(f"Failed to extract metadata for {filename}: {e}")
            raise MetadataExtractionError(f"Metadata extraction failed: {str(e)}")

    def _validate_and_clean_metadata(
        self,
        metadata: Dict[str, Any],
        filename: str
    ) -> Dict[str, Any]:
        """
        Validate and clean extracted metadata.

        Args:
            metadata: Raw metadata dictionary
            filename: Document filename for fallback values

        Returns:
            Cleaned metadata dictionary
        """
        cleaned = {}

        # Parse date field (can be string or None)
        date_value = metadata.get("date")
        if date_value and date_value != "null" and date_value.lower() != "null":
            # Try to parse the date
            try:
                # Handle common date formats
                for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y"]:
                    try:
                        parsed_date = datetime.strptime(str(date_value), fmt)
                        cleaned["date"] = parsed_date.date()
                        break
                    except ValueError:
                        continue
                else:
                    # If no format worked, set to None
                    logger.warning(f"Could not parse date '{date_value}' for {filename}")
                    cleaned["date"] = None
            except Exception as e:
                logger.warning(f"Error parsing date for {filename}: {e}")
                cleaned["date"] = None
        else:
            cleaned["date"] = None

        # Clean title - ensure it's not empty
        title = str(metadata.get("title", "")).strip()
        cleaned["title"] = title if title else f"Document: {filename}"

        # Clean description - ensure single line and max 500 chars
        description = str(metadata.get("description", "")).strip()
        description = description.replace("\n", " ").replace("\r", " ")
        cleaned["description"] = description[:500] if description else "No description available"

        # Clean summary - ensure max 100 words
        summary = str(metadata.get("summary", "")).strip()
        if summary:
            words = summary.split()
            if len(words) > 100:
                summary = " ".join(words[:100]) + "..."
                logger.info(f"Truncated summary to 100 words for {filename}")
            cleaned["summary"] = summary
        else:
            cleaned["summary"] = "No summary available"

        return cleaned


# Singleton instance
_metadata_extraction_service = None


def get_metadata_extraction_service() -> MetadataExtractionService:
    """Get singleton metadata extraction service instance."""
    global _metadata_extraction_service
    if _metadata_extraction_service is None:
        _metadata_extraction_service = MetadataExtractionService()
    return _metadata_extraction_service


def extract_metadata(text: str, filename: str = "Untitled Document") -> Dict[str, Any]:
    """Convenience function to extract metadata."""
    service = get_metadata_extraction_service()
    return service.extract_metadata(text, filename)
