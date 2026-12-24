
from fastapi import FastAPI

from app.config import settings
from app.api.v1.router import api_router


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-powered Personal Operating System",
    debug=settings.DEBUG
)


app.include_router(
    api_router,
    prefix="/api/v1"
)


@app.get("/")
def root():
    return {
        "message": "Welcome to LifeOS AI",
        "status": "running",
        "version": settings.APP_VERSION
    }
