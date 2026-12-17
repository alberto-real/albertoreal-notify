from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db import init_db
from app.routes import router


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.database_url:
        init_db(settings.database_url)
    yield


app = FastAPI(title="Notify", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
