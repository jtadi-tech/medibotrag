from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.logging import configure_logging
from app.presentation.routes.htmx_chat import router as htmx_chat_router
from app.presentation.routes.pages import router as pages_router
from app.presentation.templating import STATIC_DIR


def create_app() -> FastAPI:
    configure_logging()
    application = FastAPI(
        title=settings.app_name,
        docs_url=None,
        redoc_url=None,
    )
    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    application.include_router(pages_router)
    application.include_router(htmx_chat_router)

    @application.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()
