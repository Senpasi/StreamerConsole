import os
import time
import csv
import threading
from .base import BaseSender, BaseReceiver


class CSVFileSender(BaseSender):
    def __init__(self, options=None, logger=None):
        super().__init__(options, logger)
        if options is None:
            options = {}
        self.filename = os.path.expandvars(options.get("csv_send_file", "%appdata%\\StreamerConsole\\game_events.csv"))
        self.encoding = options.get("encoding", "utf-8")
        self.newline = options.get("newline", "")
        self.max_retries = options.get("max_retries", 5)
        self.retry_delay = options.get("retry_delay", 0.5)

    def send(self, message: str) -> bool:
        """Дописывает сообщение как строку в CSV-файл."""
        try:
            # row = [message.strip()]
            for attempt in range(self.max_retries):
                try:
                    # Открываем в append-режиме — даже если файл занят, это чаще работает при дозаписи
                    with open(self.filename, 'a', newline=self.newline, encoding=self.encoding) as f:
                        # writer = csv.writer(f)
                        # writer.writerow(row)
                        f.write(message + '\n')
                    self.log(_("Сообщение записано в CSV: {}...").format(message[:100]))
                    return True
                except (PermissionError, OSError) as e:
                    self.log(_("[Попытка {}/{}] Ошибка записи в {}: {}").format(attempt + 1, self.max_retries, self.filename, e))
                    time.sleep(self.retry_delay)
                except Exception as e:
                    self.log(_("Неожиданная ошибка при записи в CSV: {}").format(e))
                    break
            return False
        except Exception as e:
            self.log(_("Ошибка подготовки сообщения для CSV: {}").format(e))
            return False


class CSVFileReceiver(BaseReceiver):
    def __init__(self, options=None, on_message=None, logger=None):
        super().__init__(options, on_message, logger)
        if options is None:
            options = {}
        self.filename = os.path.expandvars(options.get("csv_receive_file", "%appdata%\\StreamerConsole\\game_responses.csv"))
        self.poll_interval = options.get("poll_interval", 1.0)
        self.max_retries = options.get("max_retries", 3)
        self.retry_delay = options.get("retry_delay", 0.5)
        self.running = False
        self.thread = None
        self.offset = 0  # Байтовое смещение, где закончили читать

    def start(self):
        """Запускает фоновый поток для опроса CSV-файла."""
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._poll, daemon=True)
        self.thread.start()
        self.log(_("Начинаем опрос файла: {}").format(self.filename))

    def _poll(self):
        """Периодически проверяет файл на новые строки."""
        while self.running:
            try:
                self._read_new_lines()
                time.sleep(self.poll_interval)
            except Exception as e:
                self.log(_("Ошибка в цикле опроса CSV: {}").format(e))
                time.sleep(self.poll_interval)

    def _read_new_lines(self):
        """Читает новые строки, начиная с self.offset."""
        if not os.path.exists(self.filename):
            # Создадим пустой файл, чтобы игра могла к нему подключиться
            try:
                open(self.filename, 'w', newline='', encoding='utf-8').close()
                self.log(_("Создан пустой файл: {}").format(self.filename))
            except Exception as e:
                self.log(_("Не удалось создать файл: {}").format(e))
            return

        current_size = 0
        for attempt in range(self.max_retries):
            try:
                current_size = os.path.getsize(self.filename)
                break
            except (OSError, PermissionError) as e:
                time.sleep(self.retry_delay)
        else:
            self.log(_("Не удалось получить размер файла: {}").format(self.filename))
            return

        # Если файл не вырос — новых данных нет
        if current_size == self.offset:
            return

        # Если уменьшился - перезаписали
        if current_size < self.offset:
            self.offset = 0

        lines = []
        for attempt in range(self.max_retries):
            try:
                with open(self.filename, 'r', encoding='utf-8') as f:
                    f.seek(self.offset)
                    content = f.read(current_size - self.offset)
                    if content:
                        reader = csv.reader([line for line in content.splitlines()])
                        for row in reader:
                            if row:
                                lines.append(row[0])  # Берём первое поле — само сообщение
                # Успешно прочитали — обновляем offset
                self.offset = current_size
                break
            except (PermissionError, OSError) as e:
                self.log(_("[Чтение] Попытка {}: файл занят — {}").format(attempt + 1, e))
                time.sleep(self.retry_delay)
            except Exception as e:
                self.log(_("[Чтение] Ошибка парсинга CSV: {}").format(e))
                self.offset = current_size  # Пропускаем повреждённые данные
                break
        else:
            self.log(_("Не удалось прочитать новые данные из CSV."))
            return

        # Отправляем каждое сообщение
        for line in lines:
            self.on_message(line.strip())

    def stop(self):
        """Останавливает опрос файла."""
        self.running = False
        if self.thread:
            self.thread.join(timeout=3)
        self.log(_("Опрос CSV-файла остановлен."))