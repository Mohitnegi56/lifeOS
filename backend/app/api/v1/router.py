
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.config import settings
from app.api.v1.auth import router as auth_router
from app.api.v1.tasks import router as tasks_router


api_router = APIRouter()


@api_router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "LifeOS AI API",
        "version": "v1"
    }


@api_router.get("/health/database")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))

    return {
        "status": "connected",
        "database": settings.DB_NAME
    }

api_router.include_router(auth_router)

api_router.include_router(tasks_router)