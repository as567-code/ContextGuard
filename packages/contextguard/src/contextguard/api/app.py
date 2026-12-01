"""FastAPI application factory.

Kept deliberately thin: the HTTP layer is an adapter (ADR-004). Business logic
belongs in `contextguard.core`, not here.
"""

from __future__ import annotations

from fastapi import FastAPI, Response

from contextguard import __version__


def create_app() -> FastAPI:
    """Build and return the ContextGuard FastAPI app."""
    app = FastAPI(
        title="ContextGuard",
        version=__version__,
        summary="Policy-aware context firewall for production RAG.",
    )

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/metrics", tags=["meta"])
    def metrics() -> Response:
        from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    from contextguard.api.routers.guard import router as guard_router
    from contextguard.api.routers.query import router as query_router

    app.include_router(query_router)
    app.include_router(guard_router)

    # Dev-only identity minting for the dashboard. The router self-disables (403)
    # whenever a real JWT_SECRET is configured, so it is inert in production.
    from contextguard.api.routers.dev import router as dev_router

    app.include_router(dev_router)

    # Policy tooling (active policy + draft preview); dev-gated like the minter.
    from contextguard.api.routers.policy import router as policy_router

    app.include_router(policy_router)

    return app
