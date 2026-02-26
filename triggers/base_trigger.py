class BaseTrigger:
    def __init__(self, app, config, logger):
        self.config = config
        self.logger = logger
        self.app = app

    def log(self, message, level="info"):
        if self.logger:
            self.logger(f"[{self.__class__.__name__}] {message}", level)

    def check_condition(self, args):
        return True

    def execute_action(self, action, args):
        pass