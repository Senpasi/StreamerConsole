import uuid

from .base import BaseSender, BaseReceiver
from dataclasses import dataclass
from typing import Dict, Callable, Set, List, Optional
import json
import asyncio
import threading
import websockets
from datetime import datetime

global_receiver_instance: Optional['MindOverMagicReceiver'] = None

@dataclass
class QueuedChatter:
    user_name: str
    display_name: str
    chatter_type: str
    has_been_used: bool = False
    queue_time: int = None

    def __post_init__(self):
        if self.queue_time is None:
            self.queue_time = round(datetime.now().timestamp())

global_names: List[QueuedChatter] = []


@dataclass
class Choice:
    id: str
    title: str
    votes: int
    channel_points_votes: int
    bits_votes: int

    def __init__(self, id: str, title: str, votes: int, channel_points_votes: int, bits_votes: int):
        self.id = id
        self.title = title
        self.votes = votes
        self.channel_points_votes = channel_points_votes
        self.bits_votes = bits_votes

global_poll = {
    "id": "1",
    "broadcaster_id": "streamer",
    "broadcaster_name": "streamer",
    "broadcaster_login": "streamer",
    "title": "Global poll",
    "choices": [],
    "bits_voting_enabled": True,
    "bits_per_vote": 1,
    "channel_points_voting_enabled": False,
    "channel_points_per_vote": 1,
    "status": "COMPLETED",
    "duration_seconds": 300,
    "started_at": round(datetime.now().timestamp())
}


class MindOverMagicReceiver(BaseReceiver):
    def __init__(self, options: Dict, on_message: Callable[[str], None], logger=None):
        global global_receiver_instance, global_poll
        if global_receiver_instance:
            raise ValueError(_("MindOverMagicReceiver уже инициализирован"))
        global_receiver_instance = self
        super().__init__(options, on_message, logger)
        self.host = options.get("host", "127.0.0.1")
        self.port = options.get("port", 23456)
        self.server = None
        self.loop = None
        self.thread = None
        self.running = False
        self.clients: Dict[str, Set] = {
            "/Name": set(),
            "/Poll/Create": set(),
            "/Poll/Status": set(),
        }

    async def _handler(self, websocket: websockets.ServerConnection):
        path = websocket.request.path
        if path not in self.clients:
            self.log(_("Клиент отклонён: неизвестный путь {}").format(path))
            await websocket.close(reason="Invalid path")
            return

        self.clients[path].add(websocket)
        self.log(_("Клиент подключён к {}. Всего: {}").format(path, len(self.clients[path])))
        if path == "/Poll/Status":
            self.log(_("Включение поддержки опросов"))
            self.send_to("/Poll/Status", '{"poll_status": "polling enabled"}')

        try:
            async for message in websocket:
                self.log(_("Получено: {}").format(message[:200]))
                if path == "/Name":
                    try:
                        data = json.loads(message)
                        self._handle_name(data)
                    except Exception as e:
                        self.log(_("Ошибка в /Name: {}").format(e))
                if path == "/Poll/Create":
                    try:
                        data = json.loads(message)
                        self._handle_new_poll(data)
                    except Exception as e:
                        self.log(_("Ошибка в /Poll/Create: {}").format(e))
                if path == "/Poll/Status":
                    try:
                        data = json.loads(message)
                        self._handle_poll_status(data)
                    except Exception as e:
                        self.log(_("Ошибка в /Poll/Status: {}").format(e))
                else:
                    self.on_message(message)
        except websockets.ConnectionClosed:
            pass
        except Exception as e:
            self.log(_("Ошибка обработки сообщения: {}").format(e), level="error")
        finally:
            self.clients[path].discard(websocket)
            self.log(_("Клиент отключён от {}").format(path))

    def _handle_name(self, data: Dict):
        global global_names
        for name in data.get("names_used", []):
            for chatter in global_names:
                if chatter.user_name == name:
                    chatter.has_been_used = True
                    break

    def _handle_new_poll(self, data: Dict):
        global global_poll
        global_poll['id'] = data.get('id', str(uuid.uuid4()))
        global_poll["choices"] = data.get("choices", [])
        global_poll["title"] = data.get("title", "New poll")
        global_poll['started_at'] = data.get('started_at', round(datetime.now().timestamp()))
        self.on_message(json.dumps({
            'action': 'new_poll',
            'type': 'SimpleChosePool',
            'title': global_poll["title"],
            'choices': global_poll["choices"]
        }))
        self.send_to("/Poll/Create", '{"poll_guid": "'+global_poll['id']+'", "response_message": "Опрос создан"}')

    def _handle_poll_status(self, data: Dict):
        self.send_to("/Poll/Status", '{"poll_status": "polling enabled"}')

    def _run_server(self):
        async def start():
            self.server = await websockets.serve(
                self._handler,
                self.host,
                self.port,
                ping_interval=20,
                ping_timeout=20
            )
            self.log(_("Сервер запущен на ws://{}:{}").format(self.host, self.port))
            await self.server.wait_closed()

        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(start())
        except Exception as e:
            if self.running:
                self.log(_("Ошибка сервера: {}").format(e), level="error")
        finally:
            self.loop.close()

    def start(self):
        """Запускает сервер в фоновом потоке."""
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._run_server, daemon=True)
        self.thread.start()

    def stop(self):
        """Останавливает сервер."""
        global global_receiver_instance
        if not self.running:
            return
        self.log(_("Остановка приёмника..."))
        self.running = False

        if self.server and self.loop and self.loop.is_running():
            async def shutdown():
                self.server.close()
                await self.server.wait_closed()
                self.log(_("Сокет освобожден."))

            try:
                future = asyncio.run_coroutine_threadsafe(shutdown(), self.loop)
                future.result(timeout=5)
            except Exception as e:
                self.log(_("Ошибка при остановке: {}").format(e))

        if self.thread:
            self.thread.join(timeout=2)

        self.server = None
        self.loop = None
        self.thread = None
        self.log(_("Приёмник остановлен."))
        global_receiver_instance = None

    def _send_to_path(self, path: str, message: str) -> bool:
        if path not in self.clients:
            self.log(_("Неверный путь: {}").format(path), level="error")
            return False

        disconnected = set()
        count = 0
        for ws in list(self.clients[path]):
            try:
                # Отправляем через асинхронный цикл
                asyncio.run_coroutine_threadsafe(ws.send(message), self.loop)
                count += 1
            except Exception as e:
                self.log(_("Ошибка отправки: {}").format(e))
                disconnected.add(ws)

        # Удаляем недоступных клиентов
        for ws in disconnected:
            self.clients[path].discard(ws)

        self.log(_("Отправлено {} клиентам на {}").format(count, path))
        return count > 0

    def send_to(self, path: str, message: str) -> bool:
        """Публичный метод отправки"""
        if not self.running:
            self.log(_("Сервер не запущен"))
            return False
        return self._send_to_path(path, message)


class MindOverMagicSender(BaseSender):
    def __init__(self, options: Dict, logger=None):
        super().__init__(options, logger)

    def _send_to(self, path: str, message: str) -> bool:
        if global_receiver_instance is None:
            self.log(_("MindOverMagicReceiver не инициализирован"))
            return False
        return global_receiver_instance.send_to(path, message)

    def send_add_name(self, data: Dict) -> bool:
        global global_names
        global_names.append(QueuedChatter(
            user_name=data["user_name"],
            display_name=data["user_name"],
            chatter_type=data.get("chatter_type", "VIP")
        ))
        return self._send_to("/Name", json.dumps(global_names, default=lambda dc: dc.__dict__))

    def send(self, message: str) -> bool:
        global global_poll

        try:
            data = json.loads(message)
        except json.JSONDecodeError:
            self.log(_("Некорректный JSON"), level="error")
            return False

        action = data.get("event_id")
        if action == "AddName":
            return self.send_add_name(data)
        elif action == "CompletePoll":
            return self._send_to("/Poll/Status", message)
        elif action == "PollStatus":
            return self._send_to("/Poll/Status", '{"poll_status": "polling enabled"}')
        elif action == "poll_finish":
            global_poll["choices"] = []
            votes = data.get("votes", {})
            for i, choice in enumerate(data["choices"]):
                global_poll["choices"].append(Choice(
                    id=str(i),
                    title=choice,
                    votes=votes.get(i, 0),
                    channel_points_votes=0,
                    bits_votes=votes.get(choice, 0),
                ).__dict__)

            return self._send_to("/Poll/Status", json.dumps({"twitch_poll": global_poll}))
        else:
            self.log(_("Неизвестное действие: {}").format(action), level="error")
            return False