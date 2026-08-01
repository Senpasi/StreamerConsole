import asyncio
import httpx
import websockets
import json
import time
from .base import DonationSource
import threading


class DonatePayCentrifuge(DonationSource):
    def __init__(self, config, logger=None):
        super().__init__(config, logger)
        self.access_token = self.config.get('access_token')
        self.ws_url = self.config.get('ws_url', 'wss://centrifugo.donatepay.ru/connection/websocket')
        self.token_url = self.config.get('token_url', 'https://donatepay.ru/api/v2/socket/token')
        self.user_id_url = self.config.get('user_id_url','https://donatepay.ru/api/v1/user')
        self.user_id = self.config.get('user_id')
        self.channel = f"$public:{self.user_id}" if self.user_id else None
        self.running = False
        self.token = None
        self.client_name = "UniversalStreamConsole"
        self.client_version = "1.0"
        self.client_id = None
        self.token_expire = 0
        self.message_id = 0
        self.websocket = None
        self.donations_buffer = []
        self.buffer_lock = threading.Lock()
        self.thread = None
        self.processed_donation_ids = set()

    async def get_token(self) -> str:
        """Получение токена подключения к Centrifugo через HTTP"""
        async with httpx.AsyncClient() as http_client:
            response = await http_client.post(
                self.token_url,
                json={'access_token': self.access_token},
                headers={"Content-Type": "application/json"}
            )
            response.raise_for_status()
            data = response.json()
            return data['token']

    async def get_channel_token(self) -> str:
        """Получение токена подключения к Centrifuge через HTTP"""
        async with httpx.AsyncClient() as http_client:
            response = await http_client.post(
                self.token_url+'?access_token='+self.access_token,
                json={'channels': [self.channel], 'client': self.client_id},
                headers={"Content-Type": "application/json"}
            )
            response.raise_for_status()
            data = response.json()
            for row in data['channels']:
                if row.get('channel') == self.channel:
                    return row.get('token')

    async def get_user_id(self):
        """Получение токена подключения к Centrifuge через HTTP"""
        async with httpx.AsyncClient() as http_client:
            response = await http_client.get(
                self.user_id_url,
                params={'access_token': self.access_token},
                headers={"Content-Type": "application/json"}
            )
            response.raise_for_status()
            data = response.json()
            return data['data']['id']

    async def _buffer_donation(self, donation):
        """Потокобезопасное добавление доната в буфер"""
        donation_id = str(donation.get('id', ''))

        if donation_id in self.processed_donation_ids:
            self.log(_("Пропущен повторный донат ID: {}").format(donation_id), "debug")
            return

        data = self.format_donation(donation)
        with self.buffer_lock:
            self.donations_buffer.append(data)
            self.processed_donation_ids.add(donation_id)

        self.log(_("Донат добавлен в буфер: ID={}, сумма={}").format(donation_id, data['sum']), "debug")

    async def connect(self):
        """Запуск асинхронного WebSocket-соединения"""
        self.processed_donation_ids.clear()

        if not self.user_id:
            self.user_id = await self.get_user_id()
            self.channel = f"$public:{self.user_id}" if self.user_id else None
            # self.log(f"Получен идентификатор канала {self.channel}", "debug")

        self.token = await self.get_token()
        self.log(_("Токен Centrifugo получен, подключаемся к {}...").format(self.ws_url))

        self.running = True
        try:
            async with websockets.connect(self.ws_url) as ws:
                self.websocket = ws
                # Отправляем CONNECT
                await self._send({
                    "method": 0,
                    "params": {
                        "name": self.client_name,
                        "version": self.client_version,
                        "token": self.token
                    }
                })

                # Основной цикл чтения сообщений
                async for message in ws:
                    if not self.running:
                        break
                    await self._on_message(message)
        except Exception as e:
            self.log(_("Ошибка при подключении: {}").format(self.clean_log(e)))
        finally:
            self.websocket = None
            self.running = False

    def _next_id(self):
        self.message_id += 1
        return self.message_id

    async def _send(self, command):
        """Отправка команды"""
        if not self.websocket:
            return
        data = {
            "id": self._next_id(),
            "method": command["method"],
            "params": command.get("params", {})
        }
        await self.websocket.send(json.dumps(data))
        # self.log(f"Отправлено: {data}", "debug")

    async def _on_message(self, message):
        try:
            reply = json.loads(message)
        except json.JSONDecodeError:
            self.log(_("Ошибка парсинга JSON: {}").format(message))
            return

        if "id" in reply:
            await self._handle_reply(reply)
        else:
            await self._handle_push(reply)

    async def _handle_reply(self, reply):
        """Обработка ответа на команду"""
        if "error" in reply:
            self.log(_("Ошибка: {}").format(reply['error']))
            return

        result = reply["result"]
        method = reply.get("id")

        # Мы ожидаем, что id=1 — это ответ на CONNECT
        if reply["id"] == 1:
            self.client_id = result.get("client")
            self.token_expire = time.time() + result.get("ttl", 21600)
            await self._subscribe()
        elif reply["id"] == 2:
            pass
        else:
            self.log(_("Получен ответ на команду {}: {}").format(method, result))

    async def _subscribe(self):
        """Подписка на канал"""
        self.log(_("Подписка на канал: {}").format(self.channel))
        self.token = await self.get_channel_token()
        await self._send({
            "method": 1,  # SUBSCRIBE
            "params": {
                "channel": self.channel,
                "token": self.token
            }
        })

    async def _handle_push(self, reply):
        """Обработка входящего push-уведомления"""
        data = reply.get("result", {})
        push_type = data.get("type", 0)
        if push_type == 0:  # PUBLICATION
            channel = data.get("channel")
            payload = data.get("data", {}).get("data", {}).get("notification", {})
            self.log(_("[PUBLICATION] Канал: {} | Данные: {}").format(channel, payload))
            await self._buffer_donation(payload)
        elif push_type == 4:  # MESSAGE (для personal messages)
            payload = data.get("data", {})
            self.log(_("[MESSAGE] Личное сообщение: {}").format(payload))
        else:
            self.log(_("Неизвестный push: {}").format(reply))

    def start(self):
        """Запуск фонового соединения"""
        if self.running:
            return

        def run():
            asyncio.run(self.connect())

        self.running = True
        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    async def stop_async(self):
        """Асинхронная остановка клиента"""
        self.running = False
        if self.websocket:
            await self.websocket.close()

    def stop(self):
        """Остановка соединения"""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # Если event loop работает — создаем задачу
                asyncio.create_task(self.stop_async())
            else:
                # Иначе запускаем
                asyncio.run(self.stop_async())
        except Exception as e:
            self.log(_("Ошибка при остановке: {}").format(self.clean_log(e)))
        self.running = False

    def format_donation(self, data):
        """Преобразуем данные доната"""
        return {
            'id': str(data.get('id', '')),
            'sum': float(data.get('vars',{}).get('sum')),
            'message': data.get('vars',{}).get('comment', ''),
            'username': data.get('vars',{}).get('name', _('Аноним')),
        }

    def get_new_donations(self):
        """
        Возвращает новые донаты и очищает буфер.
        Вызывается синхронно внешней системой.
        """
        with self.buffer_lock:
            donations = self.donations_buffer[:]
            self.donations_buffer.clear()
        return donations

    def clean_log(self, error_msg):
        """Маскировка токена в логах"""
        error_msg = str(error_msg)
        if self.access_token and self.access_token in error_msg:
            error_msg = error_msg.replace(self.access_token, '*' * len(self.access_token))
        return error_msg
