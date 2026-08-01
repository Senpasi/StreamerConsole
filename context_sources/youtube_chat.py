import pytchat
import httpx
import threading
from .base_context_source import BaseContextSource
from tkinter import simpledialog, messagebox


class YoutubeChat(BaseContextSource):
    def __init__(self, options=None, logger=None):
        super().__init__(options, logger)
        if options is None:
            options = {}
        self.video_id = options.get('video_id')
        self.httpx_options = options.get('httpx')
        self.logger = logger
        self.chat = None
        self.thread = None

    def init(self):
        self.log(_("Инициализация модуля загрузки чата YouTube"))
        return True

    def get_required_fields(self):
        """Возвращает список полей, которые требуются для запуска"""
        return [
            {
                "id": "video_id",
                "label": _("YouTube Video ID"),
                "placeholder": "",
                "type": "string",
                "help": _("Например: https://www.youtube.com/watch?v=xXxXxXxXxXx → ID: xXxXxXxXxXx")
            }
        ]

    def is_ready(self):
        """Проверяет, готов ли источник к запуску"""
        return bool(self.video_id)

    def set_config(self, config):
        """Устанавливает параметры из GUI/конфига"""
        self.video_id = config.get("video_id", "").strip()

    def _chat_worker(self):
        """Внутренний метод для выполнения в отдельном потоке."""
        try:
            while self.running and self.chat.is_alive():
                for c in self.chat.get().sync_items():
                    if self.callback:
                        msg = f"{c.datetime} [{c.author.name}]- {c.message}"
                        self.callback(self, msg)
        except Exception as e:
            self.log(_("Ошибка в цикле чата: {}").format(e))
        finally:
            self.running = False

    def start(self, callback=None):
        if self.running:
            self.log(_("Уже запущено"))
            return

        if not self.video_id:
            self.log(_("Не указан video_id"))
            return

        self.callback = callback
        self.running = True

        if self.httpx_options:
            if not "http2" in self.httpx_options: self.httpx_options["http2"] = True
            httpx_client = httpx.Client(**self.httpx_options)
            self.chat = pytchat.create(video_id=self.video_id, client=httpx_client)
        else:
            self.chat = pytchat.create(video_id=self.video_id)

        # Запускаем цикл чтения чата в отдельном потоке
        self.thread = threading.Thread(target=self._chat_worker, daemon=True)
        self.thread.start()

    def stop(self):
        if self.running:
            self.running = False
            if self.chat:
                self.chat.terminate()
            if self.thread:
                self.thread.join(timeout=2)  # Даем время на завершение
            self.log(_("Чат остановлен"))