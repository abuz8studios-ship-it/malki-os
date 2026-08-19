"""
Malki OS — Backend entry point.
FastAPI on port 8900.
"""
from __future__ import annotations
import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import CONFIG
from .memory.db import init_all
from .constitution.conscience import CONSCIENCE
from .integrations.key_autodetect import write_into_config as _autodetect_keys
from .api.routes import router
from .integrations.oauth import router as oauth_router
from .integrations.shell import router as shell_router

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("malki.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Bismillah. Booting Malki OS backend on port %s",
             CONFIG["backend_port"])
    await init_all()
    detected = _autodetect_keys()
    log.info(f"Auto-detected providers: {detected['providers_detected']}")
    log.info(f"Auto-detected OAuth: {detected['oauth_services']}")
    CONSCIENCE.start()
    log.info("Constitution active. Ready.")
    yield
    log.info("Shutting down. Flushing memory.")
    CONSCIENCE.stop()


app = FastAPI(
    title="Malki OS",
    version=CONFIG["version"],
    description="Your sovereign mind. Your empire builder.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(oauth_router)
app.include_router(shell_router)


@app.get("/")
async def root():
    return {
        "product": "Malki OS",
        "tagline": "Your sovereign mind. Your empire builder.",
        "version": CONFIG["version"],
        "port": CONFIG["backend_port"],
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1",
                port=CONFIG["backend_port"], reload=False)
