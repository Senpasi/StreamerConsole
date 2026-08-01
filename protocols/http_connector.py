import httpx
from typing import Dict, Callable, Optional
from fastapi import FastAPI, Request
import uvicorn
from threading import Thread
from .base import BaseSender, BaseReceiver


class HTTPSender(BaseSender):
    def __init__(self, options: Dict, logger=None):
        super().__init__(options, logger)
        self.url = options.get("url")
        if not self.url:
            raise ValueError(_("HTTPSender не указан 'url' в параметрах"))
        self.timeout = options.get("timeout", 5.0)
        self.headers = options.get("headers", {})
        self.client = httpx.Client(timeout=self.timeout, headers=self.headers)

    def send(self, message) -> bool:
        try:
            response = self.client.post(self.url, json=message)
            if response.status_code in (200, 201, 204):
                self.log(_("HTTP отправлен: {}").format(response.status_code))
                return True
            else:
                self.log(_("HTTP ошибка отправки: {} {}").format(response.status_code, response.text))
                return False
        except Exception as e:
            self.log(_("HTTP ошибка отправки: {}").format(e))
            return False

    def close(self):
        self.client.close()


class HTTPReceiver(BaseReceiver):
    """
    Простейший HTTP-приёмщик. Полезен только если вы хотите *принимать* POST-запросы.
    Требует запуска воркера (например, с помощью FastAPI или Flask).
    Но для микросервисов или демонов — лучше использовать отдельный сервер.

    Здесь — пример с встроенным FastAPI (если вы готовы добавить `fastapi` и `uvicorn`).
    Если нет — лучше не использовать HTTPReceiver напрямую.
    """

    def __init__(self, options: Dict, on_message: Callable[[str], None], logger = None):
        super().__init__(options, on_message, logger)
        self.host = options.get("host", "127.0.0.1")
        self.port = options.get("port", 8000)
        self.path = options.get("path", "/webhook")

        self.app = None
        self.server = None
        self.thread = None
        self.running = False

    def start(self):
        if self.running:
            self.log(_("HTTPReceiver уже запущен."))
            return

        try:
            from fastapi import FastAPI
            from uvicorn import Config, Server
        except ImportError:
            self.log("HTTPReceiver requires 'fastapi' and 'uvicorn'. Install with: pip install fastapi uvicorn")
            return

        self.app = FastAPI()

        @self.app.post(self.path)
        async def webhook_handler(request: Request):
            try:
                data = await request.json()
                message = data.get("message", "")
                self.on_message(message)
                self.log(_("HTTP получен: {}").format(message))
                return {"status": "ok"}
            except Exception as e:
                self.log(_("Error handling HTTP message: {}").format(e))
                return {"status": "error", "reason": str(e)}

        config = Config(app=self.app, host=self.host, port=self.port, log_level="warning")
        self.server = Server(config=config)

        self.running = True

        self.thread = Thread(target=self._run_server, daemon=True)
        self.thread.start()

        self.logger.info(_("HTTPReceiver запущен на {}:{}{}").format(self.host, self.port, self.path))

    def _run_server(self):
        try:
            self.server.run()
        except Exception as e:
            if self.running:
                self.log(_("HTTP ошибка сервера: {}").format(e))

    def stop(self):
        if not self.running:
            return

        self.running = False
        # FastAPI + Uvicorn не даёт мягкого способа остановить сервер из другого потока.
        # Но Uvicorn останавливается, когда основной поток завершается (благодаря daemon=True).
        # Для полной остановки — можно использовать `self.server.should_exit = True`
        if self.server:
            self.server.should_exit = True
            self.log(_("HTTPReceiver останавливается..."))

        if self.thread:
            self.thread.join(timeout=2.0)
            if self.thread.is_alive():
                self.log(_("HTTPReceiver Поток сервера не завершился корректно."))

        self.log(_("HTTPReceiver остановлен."))