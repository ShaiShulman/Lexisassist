"""File storage utility for managing uploaded documents."""
import hashlib
import logging
import shutil
from pathlib import Path
from typing import BinaryIO
from uuid import UUID

from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()


class FileStorageError(Exception):
    """Exception raised when file storage operations fail."""
    pass


class FileStorage:
    """Service for storing and managing document files."""

    def __init__(self, base_path: str = None):
        """
        Initialize file storage service.

        Args:
            base_path: Base directory for file storage (uses settings if not provided)
        """
        self.base_path = Path(base_path or settings.storage_path)
        self._ensure_base_directory()

    def _ensure_base_directory(self):
        """Ensure base storage directory exists."""
        try:
            self.base_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"Storage directory initialized at: {self.base_path}")
        except Exception as e:
            raise FileStorageError(f"Failed to create storage directory: {e}")

    def get_case_directory(self, case_id: UUID) -> Path:
        """
        Get the directory path for a case.

        Args:
            case_id: Case UUID

        Returns:
            Path to case directory
        """
        return self.base_path / "cases" / str(case_id) / "documents"

    def _ensure_directory(self, directory: Path):
        """Ensure a directory exists."""
        try:
            directory.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            raise FileStorageError(f"Failed to create directory {directory}: {e}")

    def compute_file_hash(self, file_obj: BinaryIO) -> str:
        """
        Compute SHA-256 hash of a file.

        Args:
            file_obj: File object to hash

        Returns:
            Hexadecimal hash string
        """
        sha256 = hashlib.sha256()
        file_obj.seek(0)  # Reset to beginning

        while chunk := file_obj.read(8192):
            sha256.update(chunk)

        file_obj.seek(0)  # Reset again for subsequent reads
        return sha256.hexdigest()

    def save_uploaded_file(
        self,
        case_id: UUID,
        file_obj: BinaryIO,
        filename: str
    ) -> tuple[str, str]:
        """
        Save an uploaded file to storage.

        Args:
            case_id: Case UUID
            file_obj: File object to save
            filename: Original filename

        Returns:
            Tuple of (storage_path, file_hash)

        Raises:
            FileStorageError: If file save fails
        """
        try:
            # Get case directory
            case_dir = self.get_case_directory(case_id)
            self._ensure_directory(case_dir)

            # Compute file hash for deduplication
            file_hash = self.compute_file_hash(file_obj)

            # Create sanitized filename with hash prefix
            safe_filename = self._sanitize_filename(filename)
            storage_filename = f"{file_hash[:8]}_{safe_filename}"
            storage_path = case_dir / storage_filename

            # Check if file already exists
            if storage_path.exists():
                logger.info(f"File already exists at {storage_path}, skipping save")
                return str(storage_path.relative_to(self.base_path)), file_hash

            # Save file
            with open(storage_path, 'wb') as dest:
                file_obj.seek(0)
                shutil.copyfileobj(file_obj, dest)

            logger.info(f"Saved file: {filename} -> {storage_path}")

            # Return path relative to base storage path
            relative_path = str(storage_path.relative_to(self.base_path))
            return relative_path, file_hash

        except Exception as e:
            logger.error(f"Failed to save file {filename}: {e}")
            raise FileStorageError(f"Failed to save file: {e}")

    def get_absolute_path(self, relative_path: str) -> Path:
        """
        Convert relative storage path to absolute path.

        Args:
            relative_path: Relative path from storage base

        Returns:
            Absolute Path object
        """
        return self.base_path / relative_path

    def file_exists(self, relative_path: str) -> bool:
        """
        Check if a file exists.

        Args:
            relative_path: Relative path from storage base

        Returns:
            True if file exists
        """
        return self.get_absolute_path(relative_path).exists()

    def delete_file(self, relative_path: str):
        """
        Delete a file from storage.

        Args:
            relative_path: Relative path from storage base

        Raises:
            FileStorageError: If delete fails
        """
        try:
            path = self.get_absolute_path(relative_path)
            if path.exists():
                path.unlink()
                logger.info(f"Deleted file: {path}")
            else:
                logger.warning(f"File not found for deletion: {path}")
        except Exception as e:
            raise FileStorageError(f"Failed to delete file: {e}")

    def delete_case_files(self, case_id: UUID):
        """
        Delete all files for a case.

        Args:
            case_id: Case UUID

        Raises:
            FileStorageError: If delete fails
        """
        try:
            case_dir = self.get_case_directory(case_id).parent  # Get parent (includes case dir)
            if case_dir.exists():
                shutil.rmtree(case_dir)
                logger.info(f"Deleted all files for case {case_id}")
            else:
                logger.warning(f"Case directory not found: {case_dir}")
        except Exception as e:
            raise FileStorageError(f"Failed to delete case files: {e}")

    @staticmethod
    def _sanitize_filename(filename: str) -> str:
        """
        Sanitize filename to remove dangerous characters.

        Args:
            filename: Original filename

        Returns:
            Sanitized filename
        """
        # Remove path separators and other dangerous characters
        dangerous_chars = ['/', '\\', '..', '\0', '\n', '\r']
        safe_name = filename

        for char in dangerous_chars:
            safe_name = safe_name.replace(char, '_')

        # Limit length
        if len(safe_name) > 200:
            # Preserve extension
            parts = safe_name.rsplit('.', 1)
            if len(parts) == 2:
                name, ext = parts
                safe_name = name[:190] + '.' + ext
            else:
                safe_name = safe_name[:200]

        return safe_name


# Singleton instance
_file_storage = None


def get_file_storage() -> FileStorage:
    """Get singleton file storage instance."""
    global _file_storage
    if _file_storage is None:
        _file_storage = FileStorage()
    return _file_storage
