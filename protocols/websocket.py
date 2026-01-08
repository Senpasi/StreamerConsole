import asyncio
import json
import threading
import time
from typing import Dict, Callable, Optional
from .base import BaseSender, BaseReceiver

try:
    import websockets
except ImportError:
    websockets = None


class WebSocketSender(BaseSender):
    def __init__(self, options: Dict, logger=None):
        super().__init__(options, logger)
        self.url = options.get("ws_server_url")
        if not self.url:
            raise ValueError("WebSocketSender requires 'ws_server_url' in options")
        self.reconnect_interval = options.get("reconnect_interval", 5)
        self.timeout = options.get("timeout", 10)
        self.connected = False
        self._shutdown = False
        self._sender_thread = None
        self._websocket = None

    def _run_sender(self):
        """Фоновый поток для поддержания соединения и отправки."""
        while not self._shutdown:
            try:
                self.log(f"Connecting to WebSocket server: {self.url}")
                asyncio.run(self._connect_and_send())
            except Exception as e:
                self.log(f"WebSocket connection failed: {e}")
            if self._shutdown:
                break
            time.sleep(self.reconnect_interval)

    async def _connect_and_send(self):
        """Подключается и слушает очередь сообщений для отправки."""
        try:
            async with websockets.connect(self.url, timeout=self.timeout) as ws:
                self._websocket = ws
                self.connected = True
                self.log("WebSocket connected.")
                # Ждём сообщения из очереди
                while not self._shutdown:
                    try:
                        message = self._get_message(timeout=1.0)
                        if message is not None:
                            await ws.send(json.dumps({"message": message}))
                            self.log(f"WebSocket sent: {message[:100]}...")
                    except asyncio.TimeoutError:
                        continue
                    except websockets.ConnectionClosed as e:
                        self.log(f"WebSocket closed: {e}")
                        break
        finally:
            self.connected = False
            self._websocket = None

    def send(self, message: str) -> bool:
        if not self._sender_thread:
            self._sender_thread = threading.Thread(target=self._run_sender, daemon=True)
            self._sender_thread.start()
        # Базовый класс сам добавляет в очередь
        return super().send(message)

    def close(self):
        self._shutdown = True
        if self._sender_thread:
            self._sender_thread.join(timeout=3.0)
        self.log("WebSocket sender stopped.")


class WebSocketReceiver(BaseReceiver):
    def __init__(self, options: Dict, on_message: Callable[[str], None], logger=None):
        super().__init__(options, on_message, logger)
        self.url = options.get("ws_client_url", "ws://127.0.0.1:8080/incoming")
        self.reconnect_interval = options.get("reconnect_interval", 5)
        self.running = False
        self._receiver_thread = None

    def _run_receiver(self):
        asyncio.run(self._listen())

    async def _listen(self):
        self.running = True
        while self.running:
            try:
                async with websockets.connect(self.url) as ws:
                    self.log(f"WebSocket receiver connected to {self.url}")
                    while self.running:
                        try:
                            ws.timeout = 1
                            message = await ws.recv()
                            data = json.loads(message)
                            msg = data.get("message", "")
                            self.on_message(msg)
                            self.log(f"WebSocket received: {msg[:100]}...")
                        except asyncio.TimeoutError:
                            continue
                        except websockets.ConnectionClosed:
                            break
            except Exception as e:
                self.log(f"WebSocket receive error: {e}")
                if self.running:
                    time.sleep(self.reconnect_interval)

    def start(self):
        if not websockets:
            self.log("WebSocketReceiver requires 'websockets' library. Install with: pip install websockets")
            return
        if self.running:
            return
        self.running = True
        self._receiver_thread = threading.Thread(target=self._run_receiver, daemon=True)
        self._receiver_thread.start()
        self.log("WebSocket receiver started.")

    def stop(self):
        self.running = False
        if self._receiver_thread:
            self._receiver_thread.join(timeout=3.0)
        self.log("WebSocket receiver stopped.")