from abc import ABC, abstractmethod


class BasePreprocessor(ABC):
    def __init__(self, config, logger=None):
        self.config = config
        self.logger = logger

    @abstractmethod
    def process(self, event_data, event_id, context):
        """Process the event data."""
        pass

    def log(self, message, level="info"):
        if self.logger:
            self.logger(f"[{self.__class__.__name__}] {message}", level)