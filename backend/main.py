import os
import time
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from logger.custom_logger import get_logger
from exception.custom_exception import BackendException
from routers.generation import router as generation_router
from routers.generation import MEDIA_DIR

logger = get_logger(__name__)

MAX_FILE_AGE_SECONDS = 180

async def cleanup_old_media():
    """Runs continuously in the background to delete old files."""
    while True:
        try:
            now = time.time()
            if os.path.exists(MEDIA_DIR):
                for filename in os.listdir(MEDIA_DIR):
                    filepath = os.path.join(MEDIA_DIR, filename)
                    if os.path.isfile(filepath):
                        file_age = now - os.path.getmtime(filepath)
                        if file_age > MAX_FILE_AGE_SECONDS:
                            os.remove(filepath)
                            logger.app_system(
                                "Janitor deleted old file",
                                extra_fields={"filename": filename},
                            )
        except Exception as e:
            error = BackendException.wrap(
                e,
                "Janitor cleanup failed",
                context={"media_dir": MEDIA_DIR, "phase": "cleanup_old_media"},
            )
            logger.errors(error.message, extra_fields=error.to_dict())

        await asyncio.sleep(120)

@asynccontextmanager
async def lifespan(app: FastAPI):
    janitor_task = asyncio.create_task(cleanup_old_media())
    yield
    janitor_task.cancel()

app = FastAPI(title="AI Creative Studio API", lifespan=lifespan)

os.makedirs(MEDIA_DIR, exist_ok=True)
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(generation_router)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
