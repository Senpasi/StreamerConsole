import os
import json
from config import CONFIG_DIR

CONTEXT_DIR = os.path.join(CONFIG_DIR, "contexts")
os.makedirs(CONTEXT_DIR, exist_ok=True)


class Context:
    def __init__(self, logger=None):
        self._data = {}
        self.logger = logger

    def log(self, message, level="info"):
        if self.logger:
            self.logger(f"[{self.__class__.__name__}] {message}", level)

    def add(self, key, value):
        if key not in self._data:
            self._data[key] = []
        if not isinstance(self._data[key], list):
            self._data[key] = []
        self._data[key].append(value)

    def set(self, key, value):
        self._data[key] = value

    def get(self, key):
        if key in self._data:
            return self._data[key]
        else:
            return []

    def get_all(self):
        return self._data.copy()

    def clear(self):
        self._data.clear()

    def set_nested(self, key: str, value):
        """
        Устанавливает значение по вложенному ключу, например:
        ctx.set_nested("profiles.soldiers.John.bio", "Brave fighter...")
        """
        keys = key.split(".")
        d = self._data
        for k in keys[:-1]:
            if k not in d or not isinstance(d[k], dict):
                d[k] = {}
            d = d[k]
        d[keys[-1]] = value
        self.log(f"Set nested key: {key}", "debug")

    def get_nested(self, key: str, default=None):
        """
        Получает значение по вложенному ключу.
        """
        try:
            d = self._data
            for k in key.split("."):
                d = d[k]
            return d
        except (KeyError, TypeError):
            return default

    def has_nested(self, key: str) -> bool:
        try:
            d = self._data
            for k in key.split("."):
                d = d[k]
            return True
        except:
            return False

    def load(self, profile_key):
        """Загружает контекст из файла по ключу профиля"""
        path = os.path.join(CONTEXT_DIR, f"{profile_key}.json")
        try:
            if os.path.exists(path):
                with open(path, 'r', encoding='utf-8') as f:
                    self._data = json.load(f)
            else:
                self._data.clear()
        except Exception as e:
            self.log(_("[Context] Ошибка загрузки контекста: {}").format(e), "error")
            self._data.clear()

    def save(self, profile_key):
        """Сохраняет контекст в файл по ключу профиля"""
        path = os.path.join(CONTEXT_DIR, f"{profile_key}.json")
        try:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(self._data, f, ensure_ascii=False, indent=4)
        except Exception as e:
            self.log(_("[Context] Ошибка сохранения контекста: {}").format(e), "error")

    def __iter__(self):
        return iter(self._data)