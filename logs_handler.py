import logging


class QueueHandler(logging.Handler):
    """Обработчик, который перенаправляет записи лога в очередь."""
    def __init__(self, log_queue):
        super().__init__()
        self.log_queue = log_queue

    def emit(self, record):
        try:
            self.log_queue.put(self.format(record))
        except Exception:
            self.handleError(record)