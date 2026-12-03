import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.leaderboard import router as leaderboard_router
from backend.app.api.routes.matchmaking import router as matchmaking_router
from backend.app.api.routes.multiplayer import router as multiplayer_router
from backend.app.api.routes.rooms import router as rooms_router
from backend.app.api.routes.texts import router as texts_router
from backend.app.api.routes.users import router as users_router
from backend.app.core.config import get_settings
from backend.app.core.http import close_shared_client
from backend.app.core.logging import configure_logging
from backend.app.websocket.manager import multiplayer_manager

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging(settings.log_level)

    async def cleanup_rooms() -> None:
        while True:
            await asyncio.sleep(60)
            await multiplayer_manager.cleanup_inactive()

    cleanup_task = asyncio.create_task(cleanup_rooms())
    try:
        yield
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        await close_shared_client()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=(
        "TypeRush API for profiles, typing texts, rooms, matchmaking, and real-time typing races."
    ),
    lifespan=lifespan,
)
app.include_router(health_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(texts_router, prefix="/api/v1")
app.include_router(rooms_router, prefix="/api/v1")
app.include_router(matchmaking_router, prefix="/api/v1")
app.include_router(leaderboard_router, prefix="/api/v1")
app.include_router(multiplayer_router)
