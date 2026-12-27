
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.api.routes.search import router as search_router
from app.core.config import settings
from app.db.database import engine
from app.api.routes.chat import router as chat_router
from app.api.routes.documents import router as documents_router
from app.api.routes.research import router as research_router
from app.api.routes.agents import router as agents_router
from app.api.routes.eligibility import router as eligibility_router
from app.api.routes.applications import router as applications_router
from app.api.routes.checklists import router as checklists_router
from app.api.routes.forms import router as forms_router
from app.api.routes.drafts import router as drafts_router



app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
)

app.include_router(documents_router)
app.include_router(search_router)
app.include_router(chat_router)
app.include_router(research_router)
app.include_router(agents_router)
app.include_router(eligibility_router)
app.include_router(applications_router)
app.include_router(checklists_router)
app.include_router(forms_router)
app.include_router(drafts_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to FormSathi API",
        "status": "running",
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/health/db")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "database": "connected",
            "status": "healthy",
        }

    except SQLAlchemyError:
        return {
            "database": "unavailable",
            "status": "error",
        }
