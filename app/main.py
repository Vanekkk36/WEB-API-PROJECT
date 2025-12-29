from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.database import init_db
from app.api.endpoints import router as api_router
from app.websocket_test import router as ws_router  
from app.services.nats_client import nats_manager
from app.services.background_task import background_worker, run_scheduled_task
import asyncio

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    print("🚀 Инициализация приложения...")
    await init_db()
    
    # Подключение к NATS
    await nats_manager.connect()
    print("✅ Подключено к NATS серверу")
    
    # Запуск фоновой задачи
    task = asyncio.create_task(run_scheduled_task())
    print("✅ Фоновая задача запущена")
    
    yield
    
    # Очистка при завершении
    print("🛑 Завершение приложения...")
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    await nats_manager.disconnect()

app = FastAPI(
    title="Currency Tracker API",
    description="Асинхронный бэкенд для отслеживания курсов валют с WebSocket и NATS",
    version="1.0.0",
    lifespan=lifespan
)

# Включаем роутеры
app.include_router(api_router, prefix="/api")
app.include_router(ws_router)  # WebSocket роутер

@app.get("/")
async def root():
    return {
        "message": "Currency Tracker API",
        "docs": "/docs",
        "websocket_test": "/test-ws",
        "websocket": "/ws",
        "health": "/health"
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy", 
        "nats_connected": nats_manager.is_connected,
        "services": ["REST API", "WebSocket", "NATS", "Background Task", "Database"]
    }