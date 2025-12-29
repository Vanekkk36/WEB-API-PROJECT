import json
import asyncio
from typing import Optional, Dict, Any
from nats.aio.client import Client as NATS
from nats.aio.errors import ErrConnectionClosed, ErrTimeout
from app.config import settings
from app.websocket_test import send_currency_update_to_websocket

class NatsManager:
    """Менеджер для работы с NATS"""
    
    def __init__(self):
        self.nc: Optional[NATS] = None
        self.connected = False
        self.subscriptions = {}
    
    async def connect(self):
        """Подключение к NATS серверу"""
        try:
            self.nc = NATS()
            await self.nc.connect(servers=[settings.NATS_URL])
            self.connected = True
            print(f"✅ Успешно подключено к NATS: {settings.NATS_URL}")
            
            # Подписка на канал для обновлений курсов
            await self.subscribe("currency.updates", self._handle_currency_update)
            print("✅ Подписка на канал 'currency.updates' создана")
            
        except Exception as e:
            print(f"❌ Ошибка подключения к NATS: {e}")
            self.connected = False
    
    async def disconnect(self):
        """Отключение от NATS"""
        if self.nc and self.connected:
            await self.nc.close()
            self.connected = False
            print("❌ Отключено от NATS сервера")
    
    async def subscribe(self, subject: str, callback):
        """Подписка на канал"""
        if not self.connected:
            raise ConnectionError("Не подключено к NATS")
        
        sid = await self.nc.subscribe(subject, cb=callback)
        self.subscriptions[subject] = sid
        return sid
    
    async def unsubscribe(self, subject: str):
        """Отписка от канала"""
        if subject in self.subscriptions:
            await self.nc.unsubscribe(self.subscriptions[subject])
            del self.subscriptions[subject]
    
    async def publish(self, subject: str, message: Dict[str, Any]):
        """Публикация сообщения в канал"""
        if not self.connected:
            print(f"❌ Не подключено к NATS, пропускаем публикацию: {subject}")
            return
        
        try:
            message_json = json.dumps(message, ensure_ascii=False)
            await self.nc.publish(subject, message_json.encode())
            print(f"📤 Сообщение опубликовано в {subject}: {message.get('type', 'unknown')}")
        except ErrConnectionClosed:
            print("❌ Соединение с NATS закрыто")
        except Exception as e:
            print(f"❌ Ошибка публикации в NATS: {e}")
    
    async def _handle_currency_update(self, msg):
        """Обработчик сообщений из канала currency.updates"""
        try:
            data = json.loads(msg.data.decode())
            print(f"📥 Получено сообщение из NATS [{msg.subject}]: {data}")
            
            if data.get('type') == 'rate_update' and data.get('data'):
                # Формируем данные для WebSocket
                currency_data = data['data']
                
                # Отправляем в WebSocket
                await send_currency_update_to_websocket(currency_data)
                
                print(f"📤 Переслано в WebSocket: {currency_data.get('currency_code')}")
            
        except json.JSONDecodeError as e:
            print(f"❌ Ошибка декодирования сообщения NATS: {e}")
        except Exception as e:
            print(f"❌ Ошибка обработки сообщения NATS: {e}")
    
    @property
    def is_connected(self) -> bool:
        return self.connected

# Глобальный экземпляр менеджера NATS
nats_manager = NatsManager()