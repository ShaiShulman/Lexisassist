"""Utility for loading prompts from external files."""
import logging
from pathlib import Path
from functools import lru_cache

from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()


@lru_cache(maxsize=32)
def load_prompt(prompt_name: str) -> str:
    """
    Load a prompt from the prompts directory.

    Args:
        prompt_name: Name of the prompt file (without .txt extension)

    Returns:
        Prompt content as string

    Raises:
        FileNotFoundError: If prompt file doesn't exist
        IOError: If prompt file can't be read
    """
    prompts_dir = Path(settings.prompts_directory)

    if not prompts_dir.is_absolute():
        # Make relative to backend directory
        backend_dir = Path(__file__).parent.parent.parent
        prompts_dir = backend_dir / prompts_dir

    prompt_file = prompts_dir / f"{prompt_name}.txt"

    if not prompt_file.exists():
        raise FileNotFoundError(
            f"Prompt file not found: {prompt_file}. "
            f"Expected location: {prompts_dir}"
        )

    try:
        with open(prompt_file, 'r', encoding='utf-8') as f:
            content = f.read()

        if not content.strip():
            raise ValueError(f"Prompt file is empty: {prompt_file}")

        logger.debug(f"Loaded prompt from {prompt_file}")
        return content

    except Exception as e:
        logger.error(f"Failed to load prompt from {prompt_file}: {e}")
        raise


def get_qa_system_prompt() -> str:
    """Get the Q&A system prompt."""
    return load_prompt("qa_system")


def get_metadata_extraction_prompt() -> str:
    """Get the metadata extraction prompt."""
    return load_prompt("metadata_extraction")
