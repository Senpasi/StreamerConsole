from abc import ABC, abstractmethod


class DonationSource(ABC):
    def __init__(self, config, logger=None):
        self.config = config
        self.logger = logger

    @abstractmethod
    def get_new_donations(self):
        """
        Должен вернуть список донатов вида:
        [
            {"id": "123", "sum": 100.0, "message": "Спасибо!"},
            ...
        ]
        """
        pass

    def start(self):
        pass

    def stop(self):
        pass

    def log(self, message, level="info"):
        if self.logger:
            self.logger(f"[{self.__class__.__name__}] {message}", level)