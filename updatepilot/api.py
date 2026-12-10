"""Local application API for UpdatePilot AI."""

import logging
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from fastapi import (
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Request,
    Response,
)
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import __version__
from .ai_assistant import (
    build_review_queue,
    initialize_assessments,
    review_update,
)
from .database import DB_PATH, initialize
from .execution_health import execution_health
from .inventory_service import collect_inventory
from .model_service import installed_models
from .ollama_client import OllamaError, health
from .sessions import COOKIE_NAME, SessionStore
from .settings import get_settings, save_settings
from .simulation_service import prepare_simulation
from .update_discovery import scan_updates
from .update_execution import (
    execution_history,
    initialize_execution,
)
from .update_preflight import PreflightError
from .update_store import (
    add_exclusion,
    history,
    latest_scan,
    list_exclusions,
    remove_exclusion,
    save_scan,
)

logger = logging.getLogger(__name__)


class PackageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    package_id: str = Field(min_length=1, max_length=256)
    source: str = Field(min_length=1, max_length=64)


class ExclusionRequest(PackageRequest):
    reason: str = Field(min_length=1, max_length=1000)


class SettingsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    model: str = Field(min_length=1, max_length=256)
    ai_enabled: bool


class AssessmentRequest(PackageRequest):
    target_version: str = Field(min_length=1, max_length=128)
    use_ai: bool = True
    refresh: bool = False


class SimulationRequest(PackageRequest):
    target_version: str = Field(min_length=1, max_length=128)
    confirmed: bool


def create_app(
    db: Path = DB_PATH,
    token: str | None = None,
    *,
    adaptive: bool = False,
    startup_model: str | None = None,
):
    def current_settings():
        return get_settings(db, adaptive=adaptive, startup_model=startup_model)

    db = Path(db)
    session_token = token or secrets.token_urlsafe(32)
    operation_lock = Lock()
    sessions = SessionStore()

    @asynccontextmanager
    async def lifespan(app):
        initialize(db)
        initialize_execution(db)
        initialize_assessments(db)
        yield

    app = FastAPI(
        title="UpdatePilot AI",
        version=__version__,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["127.0.0.1", "localhost"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)

        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "connect-src 'self'; "
            "img-src 'self'; "
            "form-action 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'none'"
        )

        return response

    def browser_request(request: Request):
        origin = request.headers.get("origin")

        expected = f"http://{request.headers.get('host', '')}"

        if origin != expected or request.headers.get("x-updatepilot-request") != "1":
            raise HTTPException(
                status_code=403,
                detail="Browser request rejected.",
            )

    def authorize(
        request: Request,
        authorization: str = Header(default=""),
    ):
        expected = "Bearer " + session_token

        # Preserve compatibility for local API clients.
        if authorization and secrets.compare_digest(
            authorization.encode("utf-8"),
            expected.encode("utf-8"),
        ):
            return

        cookie = request.cookies.get(COOKIE_NAME)

        if request.method not in {"GET", "HEAD"}:
            browser_request(request)

        if not sessions.valid(cookie):
            raise HTTPException(
                status_code=401,
                detail="Authentication required.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    class LoginRequest(BaseModel):
        model_config = ConfigDict(extra="forbid", strict=True)
        token: str = Field(min_length=1, max_length=256)

    @app.post("/api/session/login")
    def session_login(
        body: LoginRequest,
        request: Request,
        response: Response,
    ):
        browser_request(request)

        if not secrets.compare_digest(
            body.token.encode("utf-8"),
            session_token.encode("utf-8"),
        ):
            raise HTTPException(
                status_code=401,
                detail="Authentication failed.",
            )

        sessions.revoke(request.cookies.get(COOKIE_NAME))
        cookie = sessions.create()

        response.set_cookie(
            key=COOKIE_NAME,
            value=cookie,
            httponly=True,
            samesite="strict",
            secure=False,
            path="/",
        )

        return {"authenticated": True}

    @app.get("/api/session")
    def session_status(request: Request):
        return {
            "authenticated": sessions.valid(
                request.cookies.get(COOKIE_NAME),
                touch=False,
            )
        }

    @app.post("/api/session/logout")
    def session_logout(
        request: Request,
        response: Response,
    ):
        browser_request(request)
        sessions.revoke(request.cookies.get(COOKIE_NAME))
        response.delete_cookie(
            COOKIE_NAME,
            path="/",
            httponly=True,
            samesite="strict",
        )
        return {"authenticated": False}

    auth = [Depends(authorize)]

    def exclusive(operation):
        if not operation_lock.acquire(blocking=False):
            raise HTTPException(
                status_code=409,
                detail="Another operation is active.",
            )

        try:
            return operation()
        finally:
            operation_lock.release()

    def find_package(package_id, source):
        scan = latest_scan(db)

        if scan is None:
            raise HTTPException(
                status_code=409,
                detail="Update scan required.",
            )

        matches = [
            item
            for item in scan["updates"]
            if item["package_id"] == package_id and item["source"] == source
        ]

        if len(matches) != 1:
            raise HTTPException(
                status_code=404,
                detail="Package not found.",
            )

        return matches[0]

    @app.exception_handler(Exception)
    async def unexpected_error(request, error):
        logger.error(
            "API operation failed: %s",
            type(error).__name__,
        )

        return JSONResponse(
            status_code=500,
            content={"detail": "Internal operation failed."},
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/health")
    def public_health():
        return {"status": "ok"}

    @app.get("/api/system", dependencies=auth)
    def system_status():
        settings = current_settings()
        return {
            "application": "UpdatePilot AI",
            "version": __version__,
            "local_only": True,
            "installation_enabled": False,
            "ollama": health(settings["model"]),
            "settings": settings,
            "execution": execution_health(db),
        }

    @app.post("/api/inventory", dependencies=auth)
    def inventory():
        return exclusive(collect_inventory)

    @app.get("/api/updates", dependencies=auth)
    def updates():
        return build_review_queue(db)

    @app.post("/api/updates/scan", dependencies=auth)
    def update_scan():
        def operation():
            result = scan_updates()
            save_scan(db, result)
            return build_review_queue(db)

        return exclusive(operation)

    @app.post("/api/ai/assessment", dependencies=auth)
    def assessment(body: AssessmentRequest):
        def operation():
            package = find_package(
                body.package_id,
                body.source,
            )

            if body.target_version not in package["available_versions"]:
                raise HTTPException(
                    status_code=422,
                    detail="Unknown target version.",
                )

            settings = current_settings()

            return review_update(
                db,
                package,
                body.target_version,
                use_ai=body.use_ai and settings["ai_enabled"],
                model=settings["model"],
                refresh=body.refresh,
            )

        return exclusive(operation)

    @app.get("/api/settings", dependencies=auth)
    def preferences():
        return current_settings()

    @app.get("/api/models", dependencies=auth)
    def models():
        try:
            return {
                "available": True,
                "models": installed_models(),
            }
        except OllamaError:
            return {
                "available": False,
                "models": [],
            }

    @app.post("/api/settings", dependencies=auth)
    def update_preferences(body: SettingsRequest):
        def operation():
            try:
                available = installed_models()

                return save_settings(
                    db,
                    body.model,
                    body.ai_enabled,
                    available,
                )
            except OllamaError as error:
                raise HTTPException(
                    status_code=503,
                    detail="Ollama unavailable.",
                ) from error
            except ValueError as error:
                raise HTTPException(
                    status_code=422,
                    detail=str(error),
                ) from error

        return exclusive(operation)

    @app.post("/api/updates/simulate", dependencies=auth)
    def simulate(body: SimulationRequest):
        def operation():
            try:
                return prepare_simulation(
                    db,
                    body.package_id,
                    body.source,
                    body.target_version,
                    body.confirmed,
                )
            except (ValueError, PreflightError) as error:
                raise HTTPException(
                    status_code=409,
                    detail="Update preparation rejected.",
                ) from error

        return exclusive(operation)

    @app.get("/api/exclusions", dependencies=auth)
    def exclusions():
        return list_exclusions(db)

    @app.post("/api/exclusions", dependencies=auth)
    def exclude(body: ExclusionRequest):
        def operation():
            find_package(body.package_id, body.source)

            if not body.reason.strip():
                raise HTTPException(
                    status_code=422,
                    detail="Reason required.",
                )

            add_exclusion(
                db,
                body.package_id,
                body.source,
                body.reason,
            )

            return {"status": "excluded"}

        return exclusive(operation)

    @app.post("/api/exclusions/remove", dependencies=auth)
    def restore(body: PackageRequest):
        def operation():
            remove_exclusion(
                db,
                body.package_id,
                body.source,
            )

            return {"status": "removed"}

        return exclusive(operation)

    @app.get("/api/history", dependencies=auth)
    def audit_history():
        return history(db)

    @app.get("/api/executions", dependencies=auth)
    def executions():
        return execution_history(db)

    frontend = Path(__file__).resolve().parent / "frontend"

    @app.get("/", include_in_schema=False)
    def dashboard():
        return FileResponse(frontend / "index.html")

    @app.get("/ui/{asset_name}", include_in_schema=False)
    def frontend_asset(asset_name: str):
        allowed = {
            "styles.css",
            "app.js",
            "api.js",
            "settings_view.js",
        }

        if asset_name not in allowed:
            raise HTTPException(
                status_code=404,
                detail="Resource not found.",
            )

        return FileResponse(frontend / asset_name)

    return app
