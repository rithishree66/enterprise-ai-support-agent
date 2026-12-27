import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select

from backend.api.routes import router
from backend.automation import jobs
from backend.config import get_settings
from backend.database.db import SessionLocal
from backend.models.tables import Document
from backend.rag import pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("easoa")


def rebuild_index():
    """Free hosts wipe the disk on restart, so re-create vectors from the database if they are gone."""
    try:
        with SessionLocal() as db:
            docs = db.scalars(select(Document)).all()
            if docs and pipeline.collection().count() == 0:
                for doc in docs:
                    pipeline.index_document(doc.id, doc.filename, doc.content)
    except Exception:
        log.exception("could not rebuild the search index")


def scheduled_check():
    with SessionLocal() as db:
        jobs.run_job(db, "health_check")


async def scheduler(seconds: int):
    while True:
        await asyncio.sleep(seconds)
        try:
            await asyncio.to_thread(scheduled_check)
        except Exception:
            log.exception("scheduled health check failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await asyncio.to_thread(rebuild_index)
    task = asyncio.create_task(scheduler(get_settings().health_check_seconds))
    yield
    task.cancel()


app = FastAPI(title="Enterprise AI Support & Operations Agent", version="1.0.0", lifespan=lifespan)
app.include_router(router)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    log.info("%s %s %s %.0fms", request.method, request.url.path, response.status_code,
             (time.perf_counter() - start) * 1000)
    return response


@app.exception_handler(Exception)
async def unexpected(_: Request, exc: Exception):
    log.error("unhandled error", exc_info=exc)
    return JSONResponse({"detail": "Something went wrong on the server"}, status_code=500)


@app.get("/health")
def health():
    with SessionLocal() as db:
        checks = jobs.health_check(db)
    healthy = all(v == "up" for v in checks.values())
    return JSONResponse({"status": "ok" if healthy else "degraded", **checks}, status_code=200 if healthy else 503)
