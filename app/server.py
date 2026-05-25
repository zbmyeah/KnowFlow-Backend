from fastapi import FastAPI

from app.api.routes_parse import router as parse_router
from app.api.routes_user import router as user_router
from app.config import settings



def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name)
    app.include_router(parse_router, prefix=settings.api_prefix, tags=["parse"])
    app.include_router(user_router, prefix=settings.api_prefix, tags=["user"])

   


    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
