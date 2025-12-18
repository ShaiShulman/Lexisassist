"""Document summarization service using OpenAI."""
import logging
from typing import Optional

from openai import OpenAI

from app.config import get_settings
from app.utils.prompts import get_summarization_prompt

logger = logging.getLogger(__name__)

settings = get_settings()


class SummarizationService:
    """Service for generating document summaries using OpenAI."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = None,
        max_tokens: int = None
    ):
        """
        Initialize summarization service.

        Args:
            api_key: OpenAI API key (uses settings if not provided)
            model: Model name (uses settings if not provided)
            temperature: Sampling temperature (uses settings if not provided)
            max_tokens: Maximum tokens in response (uses settings if not provided)
        """
        self.client = OpenAI(api_key=api_key or settings.openai_api_key)
        self.model = model or settings.llm_model
        self.temperature = temperature if temperature is not None else settings.llm_temperature
        self.max_tokens = max_tokens or settings.llm_max_tokens
        self.summarization_prompt_template = get_summarization_prompt()

    def generate_summary(
        self,
        text: str,
        filename: str = "Untitled Document",
        max_input_length: int = 100000
    ) -> str:
        """
        Generate a summary for a litigation document.

        Args:
            text: Full document text
            filename: Original filename for context
            max_input_length: Maximum characters to include (truncate if longer)

        Returns:
            Summary text

        Raises:
            Exception: If summary generation fails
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
        prompt = self.summarization_prompt_template.format(
            filename=filename,
            text=text
        )

        try:
            logger.info(f"Generating summary for document: {filename}")

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert legal analyst who creates concise, "
                                   "accurate summaries of litigation documents."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )

            summary = response.choices[0].message.content.strip()

            if not summary:
                raise ValueError("Generated summary is empty")

            logger.info(
                f"Generated summary for {filename}: {len(summary)} chars, "
                f"{response.usage.total_tokens} tokens used"
            )

            return summary

        except Exception as e:
            logger.error(f"Failed to generate summary for {filename}: {e}")
            raise


# Singleton instance
_summarization_service = None


def get_summarization_service() -> SummarizationService:
    """Get singleton summarization service instance."""
    global _summarization_service
    if _summarization_service is None:
        _summarization_service = SummarizationService()
    return _summarization_service


def generate_summary(text: str, filename: str = "Untitled Document") -> str:
    """Convenience function to generate a summary."""
    service = get_summarization_service()
    return service.generate_summary(text, filename)
