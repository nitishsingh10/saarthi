"""
SAARTHI — Main Application Entry Point.

Sovereign Agentic AI Routing & Tool-enabled Hybrid Intelligence.

This module creates the FastAPI application with:
- CORS middleware for LAN access
- Static file serving for the frontend
- Structured logging
- Database initialization
- API router mounting
"""

import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from backend.config import get_settings
from backend.database import init_db
from backend.api.router import api_router


def setup_logging(log_level: str = "INFO", log_format: str = "json"):
    """
    Configure structured logging for the application.

    Uses structlog for structured JSON logs in production
    and colored console output in development.
    """
    level = getattr(logging, log_level.upper(), logging.INFO)

    # Configure standard logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
    )

    # Structlog configuration
    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.TimeStamper(fmt="iso"),
    ]

    if log_format == "console":
        processors.append(structlog.dev.ConsoleRenderer(colors=True))
    else:
        processors.append(structlog.processors.JSONRenderer())

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler.

    Startup:
        - Initialize database tables
        - Log startup information
    Shutdown:
        - Clean up resources
    """
    settings = get_settings()
    logger = structlog.get_logger("saarthi")

    # Initialize database
    init_db()
    await logger.ainfo(
        "Database initialized",
        database_url=settings.database_url,
    )

    # Ensure storage directories exist
    for subdir in ["documents", "outputs", "audit"]:
        (settings.storage_dir / subdir).mkdir(parents=True, exist_ok=True)

    await logger.ainfo(
        "SAARTHI server started",
        version=settings.version,
        environment=settings.environment,
        host=settings.server_host,
        port=settings.server_port,
        external_api_enabled=settings.external_api_enabled,
    )

    yield

    await logger.ainfo("SAARTHI server shutting down")


def create_app() -> FastAPI:
    """
    Application factory.

    Creates and configures the FastAPI application instance.
    """
    settings = get_settings()

    # Setup logging before anything else
    setup_logging(settings.log_level, settings.log_format)

    app = FastAPI(
        title=settings.app_name,
        description=(
            "Sovereign Agentic AI Routing & Tool-enabled Hybrid Intelligence. "
            "A self-hosted, air-gapped, agentic AI workbench for organizations "
            "handling sensitive information."
        ),
        version=settings.version,
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    # CORS middleware — allows LAN clients to access the API
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Mount API routes
    app.include_router(api_router)

    # Serve frontend static files
    frontend_dir = Path(__file__).parent.parent / "frontend"
    static_dir = frontend_dir / "static"
    templates_dir = frontend_dir / "templates"

    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # Frontend page routes
    @app.get("/", response_class=HTMLResponse)
    async def serve_index():
        """Serve the main application page."""
        index_path = templates_dir / "index.html"
        if index_path.exists():
            return FileResponse(str(index_path))
        return HTMLResponse("<h1>SAARTHI</h1><p>Frontend not found.</p>")

    @app.get("/login", response_class=HTMLResponse)
    async def serve_login():
        """Serve the login page."""
        login_path = templates_dir / "login.html"
        if login_path.exists():
            return FileResponse(str(login_path))
        return HTMLResponse("<h1>SAARTHI Login</h1><p>Login page not found.</p>")

    # Request logging middleware
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        logger = structlog.get_logger("saarthi.http")
        await logger.ainfo(
            "Request received",
            method=request.method,
            path=request.url.path,
            client=request.client.host if request.client else "unknown",
        )
        response = await call_next(request)
        await logger.ainfo(
            "Response sent",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
        )
        return response

    return app


# Create the application instance
app = create_app()
