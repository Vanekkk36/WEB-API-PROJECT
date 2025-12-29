import asyncio
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import AsyncSessionLocal
from app.services.currency_fetcher import CurrencyFetcher
from app.services.nats_client import nats_manager
from app.config import settings
import random

# Глобальная переменная для хранения активной задачи
_active_task = None

async def background_worker():
    """Основная фоновая задача"""
    print(f"Запуск фоновой задачи в {datetime.now()}")
    
    async with AsyncSessionLocal() as db:
        try:
            # Создаем экземпляр fetcher
            fetcher = CurrencyFetcher(db)
            
            # Получаем актуальные курсы
            rates = await fetcher.fetch_latest_rates()
            
            # Сохраняем в базу данных
            saved_count = await fetcher.save_rates_to_db(rates)
            
            # Логируем успешное выполнение
            await fetcher.log_task_execution(
                task_name="background_currency_fetch",
                status="success",
                message=f"Обновлено {saved_count} курсов валют"
            )
            
            print(f"Фоновая задача успешно выполнена, обновлено: {saved_count} курсов")
            
        except Exception as e:
            print(f"Ошибка в фоновой задаче: {e}")
            try:
                await fetcher.log_task_execution(
                    task_name="background_currency_fetch",
                    status="error",
                    message=str(e)
                )
            except:
                pass
    
    # Публикуем событие завершения задачи
    await nats_manager.publish("system.tasks", {
        "type": "background_task_completed",
        "data": {"timestamp": datetime.now().isoformat()},
        "message": "Фоновая задача обновления курсов завершена"
    })

async def run_scheduled_task():
    """Запуск периодической задачи"""
    global _active_task
    
    while True:
        try:
            # Запускаем задачу
            _active_task = asyncio.create_task(background_worker())
            await _active_task
            
            # Ждем указанный интервал
            await asyncio.sleep(settings.BACKGROUND_TASK_INTERVAL)
            
        except asyncio.CancelledError:
            print("Периодическая задача отменена")
            break
        except Exception as e:
            print(f"Ошибка в периодической задаче: {e}")
            # Ждем перед повторной попыткой
            await asyncio.sleep(30)

async def run_task_manually() -> dict:
    """Ручной запуск фоновой задачи"""
    try:
        # Создаем новую задачу
        task = asyncio.create_task(background_worker())
        
        # Публикуем событие о ручном запуске
        await nats_manager.publish("system.tasks", {
            "type": "manual_task_started",
            "data": {"timestamp": datetime.now().isoformat()},
            "message": "Ручной запуск задачи обновления курсов"
        })
        
        return {
            "status": "started",
            "task_id": str(id(task)),
            "message": "Фоновая задача запущена вручную"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Ошибка запуска задачи: {e}"
        }