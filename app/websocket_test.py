from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
import json
from datetime import datetime
import asyncio

router = APIRouter()

class ConnectionManager:
    def __init__(self):
        self.active_connections = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"✅ WebSocket подключен! Всего: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        print(f"❌ WebSocket отключен. Осталось: {len(self.active_connections)}")
    
    async def broadcast(self, message: str):
        """Отправка сообщения всем подключенным клиентам"""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except:
                disconnected.append(connection)
        
        for connection in disconnected:
            self.disconnect(connection)

manager = ConnectionManager()

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Отправляем приветствие
        await websocket.send_json({
            "type": "welcome",
            "message": "✅ WebSocket подключение установлено!",
            "timestamp": datetime.now().isoformat(),
            "info": "Вы будете получать обновления курсов валют в реальном времени"
        })
        
        while True:
            # Ждем данные от клиента
            data = await websocket.receive_text()
            print(f"📥 Получено от клиента: {data}")
            
            try:
                message = json.loads(data)
                
                if message.get("type") == "ping":
                    response = {
                        "type": "pong",
                        "timestamp": datetime.now().isoformat()
                    }
                    await websocket.send_json(response)
                    print("🏓 Отправлен pong")
                
                elif message.get("type") == "get_rates":
                    await send_demo_rates(websocket)
                    
            except json.JSONDecodeError:
                await websocket.send_json({
                    "error": "Невалидный JSON",
                    "received": data
                })
    
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"❌ Ошибка WebSocket: {e}")
        manager.disconnect(websocket)

async def send_demo_rates(websocket: WebSocket):
    """Отправка демо курсов валют"""
    demo_rates = [
        {"currency": "EUR", "rate": 0.85, "change": "+0.1%"},
        {"currency": "GBP", "rate": 0.78, "change": "-0.2%"},
        {"currency": "JPY", "rate": 148.5, "change": "+0.3%"}
    ]
    
    await websocket.send_json({
        "type": "latest_rates",
        "data": demo_rates,
        "timestamp": datetime.now().isoformat()
    })

# Функция для отправки сообщений из NATS в WebSocket
async def send_currency_update_to_websocket(currency_data: dict):
    """Отправка обновления курса в WebSocket"""
    message = {
        "type": "currency_update",
        "data": currency_data,
        "timestamp": datetime.now().isoformat(),
        "source": "NATS"
    }
    
    await manager.broadcast(json.dumps(message))
    print(f"📤 Отправлено в WebSocket: {currency_data.get('currency_code')} = {currency_data.get('new_rate')}")

@router.get("/test-ws")
async def test_websocket_page():
    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Currency Tracker - WebSocket Demo</title>
        <meta charset="utf-8">
        <style>
            body { font-family: Arial, sans-serif; padding: 20px; background: #f5f5f5; }
            .container { max-width: 1000px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
            h1 { color: #2c3e50; border-bottom: 3px solid #3498db; padding-bottom: 10px; }
            h2 { color: #34495e; margin-top: 30px; }
            
            .status-box { 
                padding: 15px; 
                margin: 20px 0; 
                border-radius: 5px; 
                font-weight: bold;
                text-align: center;
            }
            .disconnected { background: #ffeaa7; color: #d63031; }
            .connected { background: #55efc4; color: #00b894; }
            
            .controls { 
                margin: 20px 0; 
                padding: 20px; 
                background: #dfe6e9; 
                border-radius: 5px;
                display: flex;
                flex-wrap: wrap;
                gap: 10px;
            }
            button { 
                padding: 12px 24px; 
                border: none; 
                border-radius: 5px; 
                cursor: pointer; 
                font-size: 16px;
                transition: all 0.3s;
            }
            button:hover { opacity: 0.9; transform: translateY(-2px); }
            .btn-connect { background: #3498db; color: white; }
            .btn-disconnect { background: #e74c3c; color: white; }
            .btn-test { background: #2ecc71; color: white; }
            .btn-get-rates { background: #1abc9c; color: white; }
            
            #rates-table {
                width: 100%;
                border-collapse: collapse;
                margin: 20px 0;
            }
            #rates-table th, #rates-table td {
                border: 1px solid #ddd;
                padding: 12px;
                text-align: left;
            }
            #rates-table th {
                background: #3498db;
                color: white;
            }
            #rates-table tr:nth-child(even) {
                background: #f2f2f2;
            }
            
            .rate-up { color: #27ae60; }
            .rate-down { color: #c0392b; }
            .rate-neutral { color: #7f8c8d; }
            
            #messages { 
                border: 2px solid #bdc3c7; 
                padding: 15px; 
                height: 400px; 
                overflow-y: auto; 
                background: #ecf0f1;
                border-radius: 5px;
                font-family: 'Courier New', monospace;
            }
            
            .message { 
                margin: 10px 0; 
                padding: 10px; 
                border-left: 4px solid; 
                background: white;
                border-radius: 3px;
            }
            .message-welcome { border-color: #3498db; }
            .message-rate { border-color: #2ecc71; background: #d5f4e6; }
            .message-system { border-color: #f39c12; }
            .message-error { border-color: #e74c3c; background: #ffebee; }
            .message-ping { border-color: #9b59b6; }
            
            .timestamp { 
                color: #7f8c8d; 
                font-size: 12px;
                margin-right: 10px;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>💰 Currency Tracker - WebSocket Demo</h1>
            <p>Демонстрация real-time обновлений курсов валют через WebSocket + NATS</p>
            
            <div class="status-box disconnected" id="statusBox">
                ⚪ Статус: НЕ ПОДКЛЮЧЕНО
            </div>
            
            <div class="controls">
                <button class="btn-connect" onclick="connectWebSocket()">📡 Подключиться к WebSocket</button>
                <button class="btn-disconnect" onclick="disconnectWebSocket()" disabled id="disconnectBtn">🔴 Отключиться</button>
                <button class="btn-test" onclick="sendPing()" disabled id="pingBtn">🏓 Отправить Ping</button>
                <button class="btn-get-rates" onclick="getRates()" disabled id="ratesBtn">📊 Получить курсы</button>
            </div>
            
            <h2>📈 Текущие курсы валют</h2>
            <table id="rates-table">
                <thead>
                    <tr>
                        <th>Валюта</th>
                        <th>Курс</th>
                        <th>Изменение</th>
                        <th>Время обновления</th>
                    </tr>
                </thead>
                <tbody id="rates-body">
                    <tr><td colspan="4" style="text-align: center;">Нет данных. Подключитесь к WebSocket.</td></tr>
                </tbody>
            </table>
            
            <h2>📨 Сообщения WebSocket</h2>
            <button onclick="clearMessages()" style="background: #95a5a6; color: white; margin-bottom: 10px;">🗑️ Очистить сообщения</button>
            <div id="messages"></div>
            
            <div style="margin-top: 30px; padding: 15px; background: #fff8e1; border-radius: 5px;">
                <h3>💡 Как протестировать:</h3>
                <ol>
                    <li>Нажмите "Подключиться к WebSocket"</li>
                    <li>Статус должен стать "ПОДКЛЮЧЕНО" (зеленый)</li>
                    <li>Откройте Swagger (<a href="/docs" target="_blank">/docs</a>)</li>
                    <li>Найдите POST /api/tasks/run и запустите фоновую задачу</li>
                    <li>В этой вкладке должны прийти обновления курсов валют</li>
                </ol>
                <p><strong>Автоматический режим:</strong> Фоновая задача также запускается автоматически каждые 60 секунд.</p>
            </div>
        </div>
        
        <script>
            let socket = null;
            const ratesData = {};
            
            function connectWebSocket() {
                // Используем текущий хост браузера
                const host = window.location.host; // localhost:8000
                const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
                const wsUrl = protocol + '//' + host + '/ws';
                
                log('Попытка подключения к: ' + wsUrl, 'system');
                
                try {
                    socket = new WebSocket(wsUrl);
                    
                    socket.onopen = function() {
                        updateStatus('connected');
                        log('✅ WebSocket подключение успешно установлено!', 'welcome');
                        enableButtons(true);
                    };
                    
                    socket.onclose = function(event) {
                        updateStatus('disconnected');
                        log('❌ WebSocket соединение закрыто. Код: ' + event.code, 'error');
                        enableButtons(false);
                    };
                    
                    socket.onerror = function(error) {
                        log('❌ Ошибка WebSocket: ' + error, 'error');
                    };
                    
                    socket.onmessage = function(event) {
                        try {
                            const data = JSON.parse(event.data);
                            handleMessage(data);
                        } catch (e) {
                            log('📥 Получен текст: ' + event.data, 'system');
                        }
                    };
                    
                } catch (error) {
                    log('❌ Ошибка при создании WebSocket: ' + error.message, 'error');
                }
            }
            
            function disconnectWebSocket() {
                if (socket) {
                    socket.close();
                    socket = null;
                }
            }
            
            function sendPing() {
                if (socket && socket.readyState === WebSocket.OPEN) {
                    socket.send(JSON.stringify({ type: 'ping' }));
                    log('🏓 Отправлен Ping запрос', 'system');
                }
            }
            
            function getRates() {
                if (socket && socket.readyState === WebSocket.OPEN) {
                    socket.send(JSON.stringify({ type: 'get_rates' }));
                    log('📊 Запрошены актуальные курсы', 'system');
                }
            }
            
            function handleMessage(data) {
                const type = data.type || 'unknown';
                const timestamp = new Date().toLocaleTimeString();
                
                switch(type) {
                    case 'welcome':
                        log('✅ ' + data.message, 'welcome');
                        break;
                        
                    case 'currency_update':
                        const rateData = data.data;
                        updateRateTable(rateData);
                        log(`📈 Обновление: ${rateData.currency_code} = ${rateData.new_rate} (${rateData.change_percent || 0}%)`, 'rate');
                        break;
                        
                    case 'latest_rates':
                        if (data.data && Array.isArray(data.data)) {
                            data.data.forEach(rate => {
                                updateRateTable({
                                    currency_code: rate.currency,
                                    new_rate: rate.rate,
                                    change_percent: rate.change ? parseFloat(rate.change) : 0
                                });
                            });
                        }
                        log('📊 Получены курсы валют', 'system');
                        break;
                        
                    case 'pong':
                        log('🏓 Получен Pong ответ', 'ping');
                        break;
                        
                    default:
                        log('📥 ' + JSON.stringify(data, null, 2), 'system');
                }
            }
            
            function updateRateTable(rateData) {
                const currency = rateData.currency_code;
                const rate = rateData.new_rate;
                const change = rateData.change_percent || 0;
                const time = new Date().toLocaleTimeString();
                
                // Сохраняем данные
                ratesData[currency] = {
                    rate: rate,
                    change: change,
                    time: time
                };
                
                // Обновляем таблицу
                updateRatesTableUI();
            }
            
            function updateRatesTableUI() {
                const tbody = document.getElementById('rates-body');
                tbody.innerHTML = '';
                
                const currencies = Object.keys(ratesData).sort();
                
                if (currencies.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="4" style="text-align: center;">Нет данных</td></tr>';
                    return;
                }
                
                currencies.forEach(currency => {
                    const data = ratesData[currency];
                    const changeClass = data.change > 0 ? 'rate-up' : (data.change < 0 ? 'rate-down' : 'rate-neutral');
                    const changeSign = data.change > 0 ? '+' : '';
                    
                    const row = document.createElement('tr');
                    row.innerHTML = `
                        <td><strong>${currency}</strong></td>
                        <td><strong>${data.rate.toFixed(4)}</strong></td>
                        <td class="${changeClass}"><strong>${changeSign}${data.change.toFixed(2)}%</strong></td>
                        <td>${data.time}</td>
                    `;
                    tbody.appendChild(row);
                });
            }
            
            function updateStatus(status) {
                const statusBox = document.getElementById('statusBox');
                if (status === 'connected') {
                    statusBox.innerHTML = '🟢 Статус: ПОДКЛЮЧЕНО';
                    statusBox.className = 'status-box connected';
                } else {
                    statusBox.innerHTML = '🔴 Статус: НЕ ПОДКЛЮЧЕНО';
                    statusBox.className = 'status-box disconnected';
                }
            }
            
            function enableButtons(enabled) {
                document.getElementById('disconnectBtn').disabled = !enabled;
                document.getElementById('pingBtn').disabled = !enabled;
                document.getElementById('ratesBtn').disabled = !enabled;
            }
            
            function log(message, type = 'system') {
                const messagesDiv = document.getElementById('messages');
                const messageDiv = document.createElement('div');
                messageDiv.className = 'message message-' + type;
                
                const timestamp = new Date().toLocaleTimeString();
                messageDiv.innerHTML = `<span class="timestamp">${timestamp}</span> ${message}`;
                
                messagesDiv.appendChild(messageDiv);
                messagesDiv.scrollTop = messagesDiv.scrollHeight;
            }
            
            function clearMessages() {
                document.getElementById('messages').innerHTML = '';
                log('Сообщения очищены', 'system');
            }
            
            // Автоподключение при загрузке страницы
            window.addEventListener('load', function() {
                log('Страница загружена. Нажмите "Подключиться к WebSocket" для начала.', 'system');
            });
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html)