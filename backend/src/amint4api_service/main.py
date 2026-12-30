"""The HTTP API. Its contract is specs/002-extraction-service/contracts/openapi.yaml."""

from fastapi import FastAPI

from . import __version__, errors, security, service
from .accounts import access_keys, provider_keys
from .accounts import routes as accounts
from .admin import moderation
from .admin import routes as admin
from .body_limit import BodyLimit
from .catalogue import collections, datasheets, profiles
from .extractions import routes as extractions
from .settings import get_settings

API = "/api/v1"
CATALOGUE = (datasheets.router, collections.router, profiles.router)


def create_app() -> FastAPI:
    get_settings()  # a wrong configuration must fail here, and not in a request
    app = FastAPI(
        title="A-MINT4API Service",
        version=__version__,
        docs_url="/docs",
        redoc_url=None,
        openapi_url=f"{API}/openapi.json",
        description="Catalogue of API Datasheets (ACM2YAML), generated from public documentation or uploaded.",
    )
    errors.install(app)
    app.add_middleware(BodyLimit)
    app.middleware("http")(security.same_origin)
    for router in (
        service.router,
        accounts.auth,
        accounts.me,
        provider_keys.router,
        access_keys.router,
        extractions.router,
        *CATALOGUE,
        admin.router,
        moderation.router,
    ):
        app.include_router(router, prefix=API)
    return app
