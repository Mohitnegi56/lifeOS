
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.config import settings
from app.api.v1.auth import router as auth_router
from app.api.v1.tasks import router as tasks_router
from app.api.v1.learning import router as learning_router
from app.api.v1.finance import router as finance_router
from app.api.v1.knowledge import router as knowledge_router
from app.api.v1.assistant import router as assistant_router
from app.api.v1.analytics import router as analytics_router


api_router = APIRouter()


@api_router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "LifeOS AI API",
        "version": "v1"
    }


@api_router.get("/health/live")
def liveness_check():
    return {"status": "alive"}


@api_router.get("/health/ready")
def readiness_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ready", "service": "LifeOS AI API"}


@api_router.get("/health/database")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))

    return {
        "status": "connected",
        "database": settings.DB_NAME
    }

api_router.include_router(auth_router)

api_router.include_router(tasks_router)
api_router.include_router(learning_router)
api_router.include_router(finance_router)
api_router.include_router(knowledge_router)
api_router.include_router(assistant_router)
api_router.include_router(analytics_router)