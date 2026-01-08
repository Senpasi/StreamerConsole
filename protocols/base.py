from abc import ABC, abstractmethod


class BaseSender(ABC):
    def __init__(self, options=None, logger=None):
        self.logger = logger

    @abstractmethod
    def send(self, message: str) -> bool:
        pass

    def log(self, message, level="info"):
        if self.logger:
            self.logger(f"[{self.__class__.__name__}] {message}", level)


class BaseReceiver:
    def __init__(self, options=None, on_message=None, logger=None):
        self.logger = logger
        self.on_message = on_message or (lambda msg: None)

    def log(self, message, level="info"):
        if self.logger:
            self.logger(f"[{self.__class__.__name__}] {message}", level)

    def start(self):
        pass

    def stop(self):
        pass
