"""Named Entity Recognition service using spaCy."""
import logging
import re
from collections import Counter
from typing import Dict, Tuple, Set

import spacy
from spacy.language import Language

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class NERService:
    """Service for extracting named entities from text using spaCy."""

    # Common words often misidentified as entities
    STOPWORDS = {
        "court", "state", "county", "city", "federal", "district", "plaintiff",
        "defendant", "attorney", "judge", "counsel", "party", "parties",
        "honorable", "esquire", "law", "legal", "case", "matter", "action",
        "complaint", "motion", "order", "ruling", "decision", "opinion",
        "trial", "hearing", "deposition", "discovery", "evidence", "exhibit",
        "document", "file", "record", "transcript", "testimony", "witness",
        "jury", "verdict", "judgment", "settlement", "agreement", "contract",
        "clause", "section", "article", "paragraph", "page", "line",
        "v.", "vs", "versus", "et", "al", "etc", "inc", "llc", "corp",
        "the", "and", "for", "with", "from", "this", "that", "these", "those",
        "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
        "january", "february", "march", "april", "may", "june", "july",
        "august", "september", "october", "november", "december"
    }

    # Legal-specific terms often misidentified as organizations
    LEGAL_TERMS = {
        "supreme court", "circuit court", "district court", "appellate court",
        "bankruptcy court", "tax court", "federal court", "state court",
        "court of appeals", "law firm", "legal services", "public defender",
        "district attorney", "attorney general", "solicitor general",
        "united states", "u.s.", "usa"
    }

    def __init__(self, model_name: str = "en_core_web_sm", min_entity_length: int = 3):
        """
        Initialize NER service with spaCy model.

        Args:
            model_name: spaCy model to use (default: en_core_web_sm)
            min_entity_length: Minimum character length for entities (default: 3)
        """
        try:
            self.nlp: Language = spacy.load(model_name)
            logger.info(f"Loaded spaCy model: {model_name}")
        except OSError:
            logger.error(
                f"spaCy model '{model_name}' not found. "
                f"Install it with: python -m spacy download {model_name}"
            )
            raise

        self.model_name = model_name
        self.min_entity_length = min_entity_length
        # Entity types to extract
        self.target_entity_types = {"PERSON", "ORG"}

    def _is_valid_entity(self, text: str, entity_type: str) -> bool:
        """
        Validate if an entity should be kept based on various filters.

        Args:
            text: Entity text (normalized)
            entity_type: Entity type (PERSON or ORG)

        Returns:
            True if entity is valid, False if it should be filtered out
        """
        # Check minimum length
        if len(text) < self.min_entity_length:
            return False

        # Check if it's a stopword
        if text.lower() in self.STOPWORDS:
            return False

        # Check if it's a legal term
        if text.lower() in self.LEGAL_TERMS:
            return False

        # Filter out single words that are all uppercase (likely acronyms or noise)
        # unless they're at least 4 characters (e.g., "NASA" is ok, "US" is not)
        words = text.split()
        if len(words) == 1 and text.isupper() and len(text) < 4:
            return False

        # Filter out entities that are just numbers or mostly numbers
        if re.match(r'^[\d\s\-.,/]+$', text):
            return False

        # Filter out entities with too many special characters
        special_char_ratio = len(re.findall(r'[^a-zA-Z0-9\s]', text)) / len(text)
        if special_char_ratio > 0.3:
            return False

        # Additional filters for PERSON entities
        if entity_type == "PERSON":
            # Filter out single-word names that are common nouns/adjectives
            # (unless they appear to be surnames like "Smith")
            if len(words) == 1 and text.lower() in {
                "general", "major", "colonel", "captain", "sergeant",
                "doctor", "professor", "president", "senator", "governor",
                "director", "manager", "officer", "chief", "head"
            }:
                return False

            # Filter out titles/honorifics that got misidentified
            if text.lower() in {"mr", "mrs", "ms", "dr", "prof", "hon"}:
                return False

        # Additional filters for ORG entities
        if entity_type == "ORG":
            # Filter out overly generic organization names
            if text.lower() in {
                "company", "corporation", "inc", "llc", "ltd", "co",
                "firm", "office", "department", "division", "bureau",
                "agency", "commission", "board", "committee"
            }:
                return False

        return True

    def extract_entities(
        self,
        text: str,
        min_frequency: int = 1
    ) -> Dict[Tuple[str, str], int]:
        """
        Extract PERSON and ORG entities with their frequencies.

        Args:
            text: Text to extract entities from
            min_frequency: Minimum frequency threshold (default: 1, no filtering)

        Returns:
            Dictionary mapping (entity_text, entity_type) to frequency count
            Example: {("John Smith", "PERSON"): 3, ("ACME Corp", "ORG"): 2}
        """
        if not text or not text.strip():
            logger.warning("Empty text provided for NER extraction")
            return {}

        try:
            # Process text with spaCy
            doc = self.nlp(text)

            # Extract entities and count frequencies
            entities = Counter()
            filtered_count = 0

            for ent in doc.ents:
                # Only extract PERSON and ORG entities
                if ent.label_ in self.target_entity_types:
                    # Normalize entity text: strip whitespace and title case
                    normalized_text = ent.text.strip().title()

                    # Validate entity
                    if not self._is_valid_entity(normalized_text, ent.label_):
                        filtered_count += 1
                        continue

                    # Use tuple of (text, type) as key
                    entity_key = (normalized_text, ent.label_)
                    entities[entity_key] += 1

            # Apply minimum frequency filter
            if min_frequency > 1:
                before_freq_filter = len(entities)
                entities = Counter({k: v for k, v in entities.items() if v >= min_frequency})
                freq_filtered = before_freq_filter - len(entities)
                if freq_filtered > 0:
                    logger.debug(f"Filtered out {freq_filtered} entities below frequency threshold {min_frequency}")

            logger.info(
                f"Extracted {len(entities)} unique entities "
                f"(PERSON: {sum(1 for k in entities if k[1] == 'PERSON')}, "
                f"ORG: {sum(1 for k in entities if k[1] == 'ORG')}) "
                f"[Filtered: {filtered_count}]"
            )

            return dict(entities)

        except Exception as e:
            logger.error(f"NER extraction failed: {e}")
            # Return empty dict on error (entities are optional)
            return {}

    def extract_entities_from_chunks(
        self,
        chunks: list[str],
        max_chunk_size: int = 1000000
    ) -> list[Dict[Tuple[str, str], int]]:
        """
        Extract entities from multiple text chunks.

        Args:
            chunks: List of text chunks to process
            max_chunk_size: Maximum characters per chunk (spaCy has limits)

        Returns:
            List of entity dictionaries, one per chunk
        """
        results = []

        for i, chunk in enumerate(chunks):
            # Truncate if chunk is too large
            if len(chunk) > max_chunk_size:
                logger.warning(
                    f"Chunk {i} is {len(chunk)} chars, "
                    f"truncating to {max_chunk_size}"
                )
                chunk = chunk[:max_chunk_size]

            entities = self.extract_entities(chunk)
            results.append(entities)

        return results


# Singleton instance
_ner_service = None


def get_ner_service() -> NERService:
    """Get singleton NER service instance using configuration settings."""
    global _ner_service
    if _ner_service is None:
        _ner_service = NERService(
            model_name=settings.ner_model,
            min_entity_length=settings.ner_min_entity_length
        )
    return _ner_service


def extract_entities(text: str, min_frequency: int = None) -> Dict[Tuple[str, str], int]:
    """
    Convenience function to extract entities.

    Args:
        text: Text to extract entities from
        min_frequency: Minimum frequency threshold (None = use config default)
    """
    service = get_ner_service()
    if min_frequency is None:
        min_frequency = settings.ner_min_frequency
    return service.extract_entities(text, min_frequency=min_frequency)
