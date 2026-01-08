import httpx


class Upstream:
    def __init__(self, options, logger=None):
        self.logger = logger
        self.url = options.get("url")
        options.setdefault("httpx", {})
        options["httpx"].setdefault("timeout", 5.0)
        self.send_profile = options.get("send_profile", False)
        self.client = httpx.Client(**options["httpx"])

    def send(self, data: dict) -> bool:
        if not self.url:
            return False
        try:
            response = self.client.post(self.url, json=data)
            if response.status_code in (200, 201, 204):
                self.log(f"HTTP upstream sent: {response.status_code}")
                return True
            else:
                self.log(f"HTTP upstream failed: {response.status_code} {response.text}")
                return False
        except Exception as e:
            self.log(f"HTTP upstream send failed: {e}")
            return False

    def close(self):
        self.client.close()

    def log(self, message):
        if self.logger:
            self.logger(f"[{self.__class__.__name__}] {message}")
