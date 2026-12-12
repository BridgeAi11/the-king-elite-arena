from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings


def _validate_production_security() -> None:
    if settings.APP_ENV.lower() != "production":
        return
    if (
        len(settings.SECRET_KEY) < 32
        or "dev-only" in settings.SECRET_KEY
        or "change-this" in settings.SECRET_KEY
    ):
        raise RuntimeError(
            "Production startup blocked: configure a strong SECRET_KEY (>=32 random chars)."
        )
    if (
        not settings.BIOMETRIC_BRIDGE_API_KEY
        or "dev-bridge" in settings.BIOMETRIC_BRIDGE_API_KEY
    ):
        raise RuntimeError(
            "Production startup blocked: configure a non-default BIOMETRIC_BRIDGE_API_KEY."
        )


def create_app() -> FastAPI:
    _validate_production_security()
    is_prod = settings.APP_ENV.lower() == "production" and not settings.DEBUG

    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    return app


app = create_app()
