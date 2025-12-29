import httpx
import asyncio
from typing import Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, update
from datetime import datetime, timedelta
from app.models import CurrencyRate, TaskLog
from app.schemas import CurrencyRateCreate
from app.config import settings
import json

class CurrencyFetcher:
    """Класс для получения и обработки курсов валют"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def fetch_latest_rates(self) -> Dict[str, float]:
        """Получение актуальных курсов валют с внешнего API"""
        try:
            print("Запрос актуальных курсов валют...")
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(settings.CURRENCY_API_URL)
                response.raise_for_status()
                data = response.json()
                
                rates = data.get("rates", {})
                print(f"Получены курсы для {len(rates)} валют")
                
                # Фильтруем только нужные валюты
                filtered_rates = {
                    currency: rates[currency]
                    for currency in settings.TRACKED_CURRENCIES
                    if currency in rates
                }
                
                return filtered_rates
                
        except httpx.RequestError as e:
            print(f"Ошибка запроса к API: {e}")
            # Возвращаем демонстрационные данные для тестирования
            return await self._get_demo_rates()
        except Exception as e:
            print(f"Неожиданная ошибка: {e}")
            return await self._get_demo_rates()
    
    async def _get_demo_rates(self) -> Dict[str, float]:
        """Демонстрационные данные для тестирования"""
        print("Используем демонстрационные данные")
        return {
            "EUR": 0.92 + (datetime.now().minute % 10) * 0.01,
            "GBP": 0.78 + (datetime.now().minute % 10) * 0.005,
            "JPY": 148.0 + (datetime.now().minute % 10) * 0.5,
            "CAD": 1.35 + (datetime.now().minute % 10) * 0.01,
            "AUD": 1.52 + (datetime.now().minute % 10) * 0.01,
            "CHF": 0.88 + (datetime.now().minute % 10) * 0.005,
            "CNY": 7.25 + (datetime.now().minute % 10) * 0.05,
            "RUB": 90.0 + (datetime.now().minute % 10) * 0.5,
        }
    
    async def save_rates_to_db(self, rates: Dict[str, float]) -> int:
        """Сохранение или обновление курсов в базе данных"""
        updated_count = 0
        current_time = datetime.now()
        
        for currency_code, rate in rates.items():
            # Проверяем, есть ли запись за последний час
            time_threshold = current_time - timedelta(hours=1)
            
            stmt = (
                select(CurrencyRate)
                .where(
                    (CurrencyRate.currency_code == currency_code) &
                    (CurrencyRate.fetched_at >= time_threshold)
                )
                .order_by(desc(CurrencyRate.fetched_at))
                .limit(1)
            )
            result = await self.db.execute(stmt)
            existing_rate = result.scalar_one_or_none()
            
            if existing_rate:
                # Обновляем существующую запись
                existing_rate.rate = rate
                existing_rate.fetched_at = current_time
                existing_rate.source = "exchangerate-api"
                updated_count += 1
                print(f"Обновлен курс для {currency_code}: {rate}")
                
                # Рассчитываем изменение в процентах
                change_percent = None
                old_rate = existing_rate.rate
                if old_rate:
                    change_percent = ((rate - old_rate) / old_rate) * 100
            else:
                # Создаем новую запись (если нет записи за последний час)
                currency_rate = CurrencyRate(
                    currency_code=currency_code,
                    rate=rate,
                    source="exchangerate-api"
                )
                self.db.add(currency_rate)
                updated_count += 1
                print(f"Создан новый курс для {currency_code}: {rate}")
                change_percent = None
            
            # Готовим данные для публикации в NATS и WebSocket
            update_data = {
                "currency_code": currency_code,
                "old_rate": existing_rate.rate if existing_rate else None,
                "new_rate": rate,
                "change_percent": change_percent,
                "fetched_at": current_time.isoformat(),
                "action": "updated" if existing_rate else "created"
            }
            
            # Публикуем в NATS
            from app.services.nats_client import nats_manager
            await nats_manager.publish("currency.updates", {
                "type": "rate_update",
                "data": update_data,
                "timestamp": current_time.isoformat()
            })
        
        await self.db.commit()
        print(f"Обработано {updated_count} курсов валют")
        return updated_count
    
    async def log_task_execution(self, task_name: str, status: str, message: str = ""):
        """Логирование выполнения задачи"""
        task_log = TaskLog(
            task_name=task_name,
            status=status,
            message=message
        )
        self.db.add(task_log)
        await self.db.commit()