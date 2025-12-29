import os
from typing import Optional

class Settings:
    """Настройки приложения"""
    # NATS
    NATS_URL: str = os.getenv("NATS_URL", "nats://localhost:4222")
    
    # API ключ для внешнего API 
    API_KEY: str = os.getenv("API_KEY", "demo_api_key_12345")
    
    # База данных
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./currency.db")
    
    # Настройки фоновой задачи
    BACKGROUND_TASK_INTERVAL: int = 60  # секунды
    
    # Внешний API для курсов валют
    CURRENCY_API_URL: str = "https://api.exchangerate-api.com/v4/latest/USD"
    
    # Список отслеживаемых валют
    TRACKED_CURRENCIES: list = ["EUR", "GBP", "JPY", "CAD", "AUD", "CHF", "CNY", "RUB"]

settings = Settings()