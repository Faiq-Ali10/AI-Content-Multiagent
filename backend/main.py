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
    # --- Skip tracing in production or when running under pytest/DeepEval.
    #     PYTEST_CURRENT_TEST is set automatically by pytest for every test.
    #     TESTING is set explicitly in tests/conftest.py before any imports.
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    _is_test_run = (
        "PYTEST_CURRENT_TEST" in os.environ
        or os.getenv("TESTING", "false").lower() == "true"
    )

    if app_env == "production":
        logger.app_system(
            "Observability disabled — production environment detected (APP_ENV=production). "
            "Phoenix/OpenTelemetry tracing skipped."
        )
    elif _is_test_run:
        logger.app_system(
            "Observability disabled — test environment detected "
            "(PYTEST_CURRENT_TEST or TESTING=true). "
            "Only real API traffic will be traced."
        )
    else:
        # --- Lazy imports: only executed in development mode when the real server boots.
        #     Uses arize-phoenix-otel (lightweight, no pytest plugin conflict).
        #     To view traces locally, run the Phoenix UI separately:
        #       pip install arize-phoenix
        #       python -m phoenix.server.main serve
        try:
            from phoenix.otel import register
            from openinference.instrumentation.langchain import LangChainInstrumentor

            register(
                project_name="multiagent-ai-studio",
                endpoint="http://localhost:6006/v1/traces",
            )
            LangChainInstrumentor().instrument()

            logger.app_system("OpenTelemetry + Phoenix instrumentation initialised")
        except Exception as e:
            logger.errors(
                "Observability init failed — continuing without tracing",
                extra_fields={"error": str(e)},
            )

    janitor_task = asyncio.create_task(cleanup_old_media())
    yield
    janitor_task.cancel()


app = FastAPI(title="AI Creative Studio API", lifespan=lifespan)

os.makedirs(MEDIA_DIR, exist_ok=True)
app.mount("/api/media", StaticFiles(directory=MEDIA_DIR), name="media")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {"status": "healthy"}

app.include_router(generation_router)
#main
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
