"""FastAPI application factory and configuration."""
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings

settings = get_settings()

# Map logging levels
LOGGING_LEVEL_MAP = {
    "FULL": logging.DEBUG,      # All detailed logs
    "PARTIAL": logging.INFO,    # Function starts + Q&A evaluation
    "NONE": logging.WARNING     # Only warnings and errors
}

# Configure logging based on settings
log_level = LOGGING_LEVEL_MAP.get(settings.logging_level.upper(), logging.INFO)
logging.basicConfig(
    level=log_level,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    force=True  # Override any existing configuration
)

# Configure SQLAlchemy loggers based on logging level
if settings.logging_level.upper() in ["PARTIAL", "NONE"]:
    # Suppress database transaction logs in PARTIAL and NONE modes
    logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)
    logging.getLogger('sqlalchemy.pool').setLevel(logging.WARNING)
    logging.getLogger('sqlalchemy.orm').setLevel(logging.WARNING)
else:  # FULL mode
    # In FULL mode, show SQL logs at INFO level
    logging.getLogger('sqlalchemy.engine').setLevel(logging.INFO)
    logging.getLogger('sqlalchemy.pool').setLevel(logging.WARNING)
    logging.getLogger('sqlalchemy.orm').setLevel(logging.WARNING)

# Log the logging level on startup
logger = logging.getLogger(__name__)
logger.warning(f"Server starting with logging level: {settings.logging_level.upper()}")


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
    )

    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000"],  # Next.js frontend
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    from app.routers import cases, documents, qa
    app.include_router(cases.router, prefix="/cases", tags=["cases"])
    app.include_router(documents.router, tags=["documents"])
    app.include_router(qa.router, tags=["qa"])

    @app.get("/")
    async def root():
        """Health check endpoint."""
        return {
            "app": settings.app_name,
            "version": settings.app_version,
            "status": "running"
        }

    return app


app = create_app()
