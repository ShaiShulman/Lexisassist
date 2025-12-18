"""OpenAI embeddings service for text vectorization."""
import logging
import time
from typing import List

from openai import OpenAI, RateLimitError, APIError

from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()


class EmbeddingGenerationError(Exception):
    """Exception raised when embedding generation fails."""
    pass


class EmbeddingsService:
    """Service for generating text embeddings using OpenAI."""

    def __init__(
        self,
        api_key: str = None,
        model: str = None,
        max_retries: int = 3,
        retry_delay: float = 1.0
    ):
        """
        Initialize embeddings service.

        Args:
            api_key: OpenAI API key (uses settings if not provided)
            model: Model name (uses settings if not provided)
            max_retries: Maximum number of retries on rate limit
            retry_delay: Initial delay between retries in seconds
        """
        self.client = OpenAI(api_key=api_key or settings.openai_api_key)
        self.model = model or settings.embedding_model
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.dimension = settings.embedding_dimension

    def _validate_embedding(self, embedding: List[float], context: str = "") -> bool:
        """
        Validate that an embedding is not a zero-vector.

        Args:
            embedding: The embedding vector to validate
            context: Description of what's being embedded (for error messages)

        Returns:
            True if valid

        Raises:
            EmbeddingGenerationError: If embedding is invalid
        """
        if not embedding:
            raise EmbeddingGenerationError(f"Empty embedding generated{' for ' + context if context else ''}")

        # Check if it's a zero-vector
        if all(v == 0.0 for v in embedding):
            raise EmbeddingGenerationError(
                f"Zero-vector embedding generated{' for ' + context if context else ''}. "
                "This indicates an API failure that was masked by fallback logic."
            )

        # Check for NaN or Inf values
        if any(not isinstance(v, (int, float)) or v != v or abs(v) == float('inf') for v in embedding):
            raise EmbeddingGenerationError(
                f"Invalid embedding with NaN/Inf values{' for ' + context if context else ''}"
            )

        return True

    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding for a single text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector as list of floats

        Raises:
            Exception: If embedding generation fails after retries
        """
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")

        for attempt in range(self.max_retries):
            try:
                response = self.client.embeddings.create(
                    input=[text],
                    model=self.model,
                    dimensions=self.dimension
                )
                embedding = response.data[0].embedding

                # Verify dimension
                if len(embedding) != self.dimension:
                    logger.warning(
                        f"Embedding dimension mismatch: got {len(embedding)}, expected {self.dimension}"
                    )

                logger.debug(f"Generated embedding for text of length {len(text)}")

                # Validate embedding before returning
                self._validate_embedding(embedding, f"text of length {len(text)}")

                return embedding

            except RateLimitError as e:
                if attempt < self.max_retries - 1:
                    delay = self.retry_delay * (2 ** attempt)  # Exponential backoff
                    logger.warning(f"Rate limit hit, retrying in {delay}s (attempt {attempt + 1}/{self.max_retries})")
                    time.sleep(delay)
                else:
                    logger.error(f"Rate limit exceeded after {self.max_retries} attempts")
                    raise

            except APIError as e:
                logger.error(f"OpenAI API error: {e}")
                raise

            except Exception as e:
                logger.error(f"Unexpected error generating embedding: {e}")
                raise

    def embed_batch(self, texts: List[str], batch_size: int = 100) -> List[List[float]]:
        """
        Generate embeddings for multiple texts in batches.

        Args:
            texts: List of texts to embed
            batch_size: Number of texts to process per API call

        Returns:
            List of embedding vectors

        Raises:
            Exception: If embedding generation fails
        """
        if not texts:
            return []

        # Filter out empty texts but maintain indices
        text_indices = [(i, text) for i, text in enumerate(texts) if text and text.strip()]
        if not text_indices:
            raise ValueError("All texts are empty")

        embeddings = [None] * len(texts)
        total_batches = (len(text_indices) + batch_size - 1) // batch_size

        for batch_num in range(total_batches):
            start_idx = batch_num * batch_size
            end_idx = min(start_idx + batch_size, len(text_indices))
            batch = text_indices[start_idx:end_idx]

            batch_texts = [text for _, text in batch]
            batch_original_indices = [i for i, _ in batch]

            logger.info(f"Processing embedding batch {batch_num + 1}/{total_batches} ({len(batch_texts)} texts)")

            for attempt in range(self.max_retries):
                try:
                    response = self.client.embeddings.create(
                        input=batch_texts,
                        model=self.model,
                        dimensions=self.dimension
                    )

                    # Map embeddings back to original indices
                    for j, embedding_obj in enumerate(response.data):
                        original_idx = batch_original_indices[j]
                        embeddings[original_idx] = embedding_obj.embedding

                    break  # Success, move to next batch

                except RateLimitError as e:
                    if attempt < self.max_retries - 1:
                        delay = self.retry_delay * (2 ** attempt)
                        logger.warning(
                            f"Rate limit hit on batch {batch_num + 1}, "
                            f"retrying in {delay}s (attempt {attempt + 1}/{self.max_retries})"
                        )
                        time.sleep(delay)
                    else:
                        logger.error(f"Rate limit exceeded for batch {batch_num + 1} after {self.max_retries} attempts")
                        raise

                except APIError as e:
                    logger.error(f"OpenAI API error on batch {batch_num + 1}: {e}")
                    raise

                except Exception as e:
                    logger.error(
                        f"OpenAI API error on batch {batch_num + 1}/{total_batches}: {e}\n"
                        f"Batch size: {len(batch_texts)} texts\n"
                        f"First text preview: {batch_texts[0][:100] if batch_texts else 'N/A'}...",
                        exc_info=True
                    )
                    raise EmbeddingGenerationError(f"Failed to embed batch {batch_num + 1}: {e}") from e

            # Small delay between batches to avoid rate limits
            if batch_num < total_batches - 1:
                time.sleep(0.1)

        # Validate all embeddings before returning
        for i, emb in enumerate(embeddings):
            if emb is None:
                error_msg = f"Failed to generate embedding for text at index {i}"
                logger.error(error_msg)
                raise EmbeddingGenerationError(error_msg)

            try:
                self._validate_embedding(emb, f"batch index {i}")
            except EmbeddingGenerationError as e:
                logger.error(f"Invalid embedding at batch index {i}: {e}")
                raise

        logger.info(f"Generated {len(embeddings)} embeddings")
        return embeddings


# Singleton instance
_embeddings_service = None


def get_embeddings_service() -> EmbeddingsService:
    """Get singleton embeddings service instance."""
    global _embeddings_service
    if _embeddings_service is None:
        _embeddings_service = EmbeddingsService()
    return _embeddings_service


def embed_text(text: str) -> List[float]:
    """Convenience function to embed a single text."""
    service = get_embeddings_service()
    return service.embed_text(text)


def embed_batch(texts: List[str], batch_size: int = 100) -> List[List[float]]:
    """Convenience function to embed multiple texts."""
    service = get_embeddings_service()
    return service.embed_batch(texts, batch_size)
