import socket
import threading
from typing import Callable, Optional, Dict
from .base import BaseSender, BaseReceiver

class TCPSender(BaseSender):
    def __init__(self, options: Dict, logger = None):
        super().__init__(options, logger)
        self.host = options.get("host", "127.0.0.1")
        self.port = options.get("port", 8080)
        self.timeout = options.get("timeout", 5.0)

    def send(self, message: str) -> bool:
        try:
            with socket.create_connection((self.host, self.port), timeout=self.timeout) as sock:
                data = message.encode("utf-8")
                sock.sendall(len(data).to_bytes(4, "big") + data)
                self.log(f"TCP sent: {len(data)} bytes")
                return True
        except Exception as e:
            self.log(f"TCP send failed: {e}")
            return False


class TCPReceiver(BaseReceiver):
    def __init__(self, options: Dict, on_message: Callable[[str], None], logger = None):
        super().__init__(options, on_message, logger)
        self.host = options.get("host", "127.0.0.1")
        self.port = options.get("port", 8080)
        self.timeout = options.get("timeout", None)
        self.running = False
        self.server_thread: Optional[threading.Thread] = None

    def _handle_client(self, conn: socket.socket):
        try:
            while self.running:
                conn.settimeout(1.0)  # Для проверки running
                header = conn.recv(4)
                if not header:
                    break
                length = int.from_bytes(header, "big")
                data = b""
                while len(data) < length:
                    chunk = conn.recv(length - len(data))
                    if not chunk:
                        break
                    data += chunk
                try:
                    msg = data.decode("utf-8")
                    self.on_message(msg)
                    self.log(f"TCP received: {len(data)} bytes")
                except UnicodeDecodeError as e:
                    self.log(f"Invalid UTF-8: {data!r}")
        except Exception as e:
            if self.running:
                self.log(f"TCP client error: {e}")
        finally:
            conn.close()

    def start(self):
        self.running = True
        self.server_thread = threading.Thread(target=self._server_loop, daemon=True)
        self.server_thread.start()

    def _server_loop(self):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind((self.host, self.port))
                sock.listen(5)
                self.log(f"TCP receiver listening on {self.host}:{self.port}")
                while self.running:
                    sock.settimeout(1.0)
                    try:
                        conn, addr = sock.accept()
                        self.log(f"TCP client connected: {addr}")
                        client_thread = threading.Thread(target=self._handle_client, args=(conn,), daemon=True)
                        client_thread.start()
                    except socket.timeout:
                        continue
        except Exception as e:
            if self.running:
                self.log(f"TCP server error: {e}")

    def stop(self):
        self.running = False
        if self.server_thread:
            self.server_thread.join(timeout=2.0)