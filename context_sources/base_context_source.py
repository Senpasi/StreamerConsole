class BaseContextSource:
    def __init__(self, options=None, logger=None):
        if options is None:
            options = {}
        self._id = options.get('id', self.__class__.__name__)
        self._title = options.get('title', self._id)
        self.logger = logger
        self.running = False
        self.callback = None

    def getId(self):
        return self._id

    def getTitle(self):
        return self._title

    def log(self, message, level="info"):
        if self.logger:
            self.logger(f"[{self.getTitle()}] {message}", level)

    def get_required_fields(self):
        return []

    def is_ready(self):
        return True
