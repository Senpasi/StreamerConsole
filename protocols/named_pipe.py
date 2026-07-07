import threading
import time
import win32file
import win32pipe
import win32event
import pywintypes
from .base import BaseSender, BaseReceiver

class PipeSender(BaseSender):
    def __init__(self, options=None, logger=None):
        super().__init__(options, logger)
        if options is None:
            options = {}
        self.pipe_path = options.get("pipe_path", r'\\.\pipe\game-event-pipe')
        self.buffer_size = options.get("buffer_size", 65536)
        self.max_retries = options.get("max_retries", 5)

    def send(self, message: str) -> bool:
        """Отправляет сообщение в named pipe. Возвращает True при успехе."""
        if isinstance(message, str):
            message_bytes = (message + '\n').encode('utf-8')
        else:
            message_bytes = message

        if len(message_bytes) > self.buffer_size:
            self.log(f"Сообщение слишком большое: {len(message_bytes)} байт")
            return False

        for attempt in range(self.max_retries):
            handle = None
            try:
                handle = win32file.CreateFile(
                    self.pipe_path,
                    win32file.GENERIC_WRITE,        # Только запись — мы отправляем
                    0,                              # Нет совместного доступа
                    None,                           # Без атрибутов безопасности
                    win32file.OPEN_EXISTING,        # Пайп уже должен существовать
                    win32file.FILE_FLAG_OVERLAPPED, # Поддержка асинхронных операций (опционально)
                    None
                )
                win32file.WriteFile(handle, message_bytes)
                self.log(f"Сообщение отправлено: {message[:100]}...")
                return True
            except pywintypes.error as e:
                error_code = e.args[0]
                if error_code == 2:
                    error_msg = f"Пайп {self.pipe_path} не существует (игра не запущена?)"
                elif error_code == 231:
                    error_msg = f"Все экземпляры пайпа {self.pipe_path} заняты"
                elif error_code == 109:
                    error_msg = f"Канал {self.pipe_path} разорван"
                else:
                    error_msg = f"Win32 ошибка {error_code}"
                self.log(f"[Попытка {attempt + 1}/{self.max_retries}] {error_msg}")
                time.sleep(1)
            except Exception as e:
                self.log(f"Ошибка отправки: {e}")
                break
            finally:
                if handle:
                    try:
                        win32file.CloseHandle(handle)
                    except:
                        pass
        return False


class PipeReceiver(BaseReceiver):
    def __init__(self, options=None, on_message=None, logger=None):
        super().__init__(options, on_message, logger)
        if options is None:
            options = {}
        self.pipe_path = options.get("pipe_path_receive", r'\\.\pipe\game-event-pipe-response')
        self.buffer_size = options.get("buffer_size", 65536)
        self.running = False
        self.stopped = True
        self.thread = None
        self.pipe = None
        self.stop_event = None

    def start(self):
        """Запускает фоновый поток для приёма сообщений."""
        if self.running:
            return
        self.running = True
        self.stopped = False
        self.stop_event = win32event.CreateEvent(None, True, False, None)
        self.thread = threading.Thread(target=self._listen, daemon=False)
        self.thread.start()

    def _listen(self):
        self.log(f"Создание сервера пайпа {self.pipe_path} для приема сообщений от игры...")
        self.pipe = None

        while self.running:
            try:
                # Создаём именованный канал
                self.pipe = win32pipe.CreateNamedPipe(
                    self.pipe_path,
                    win32pipe.PIPE_ACCESS_DUPLEX | win32file.FILE_FLAG_OVERLAPPED,
                    win32pipe.PIPE_TYPE_BYTE | win32pipe.PIPE_READMODE_BYTE | win32pipe.PIPE_WAIT,
                    1,  # max instances
                    self.buffer_size, self.buffer_size,
                    10000,  # timeout
                    None
                )

                # Асинхронная структура
                overlapped = pywintypes.OVERLAPPED()
                overlapped.hEvent = win32event.CreateEvent(None, True, False, None)

                # Подключаемся — асинхронно
                try:
                    win32pipe.ConnectNamedPipe(self.pipe, overlapped)
                except pywintypes.error as e:
                    if e.args[0] != 997:  # ERROR_IO_PENDING — нормально
                        raise

                # Ожидаем либо подключение, либо stop_event
                wait_handles = [overlapped.hEvent, self.stop_event]
                result = win32event.WaitForMultipleObjects(wait_handles, False, win32event.INFINITE)

                if result == win32event.WAIT_OBJECT_0 + 1:  # stop_event
                    self.log("Приём остановлен. Отмена подключения...")
                    # Отмена операции
                    if self.pipe:
                        windll.kernel32.CancelIoEx(self.pipe, c_void_p(0))
                    break

                # Проверяем, успешно ли подключились
                try:
                    win32file.GetOverlappedResult(self.pipe, overlapped, True)
                except pywintypes.error as e:
                    if e.args[0] == 995:  # ERROR_OPERATION_ABORTED
                        self.log("Подключение отменено.")
                        break
                    else:
                        self.log(f"Ошибка подключения: {e}")
                        continue

                self.log("Клиент (C++) подключён.", "debug")

                # Цикл чтения
                while self.running:
                    try:
                        result, data = win32file.ReadFile(self.pipe, self.buffer_size)
                        if result == 0:
                            try:
                                message = data.decode('utf-8').strip()
                                self.on_message(message)
                            except UnicodeDecodeError:
                                self.on_message("[BINARY DATA]")
                        else:
                            self.log(f"Ошибка чтения из пайпа: код {result}")
                            break
                    except pywintypes.error as e:
                        if e.args[0] in (109, 232):  # PIPE_BROKEN, ERROR_NO_DATA
                            self.log("Клиент отключился.", "debug")
                        else:
                            self.log(f"Ошибка чтения: {e}")
                        break
                    except Exception as e:
                        self.log(f"Неизвестная ошибка read: {e}")
                        pass

                # Закрываем после отключения клиента
                try:
                    win32file.CloseHandle(self.pipe)
                except:
                    pass
                self.pipe = None

            except pywintypes.error as e:
                error_code = e.args[0]
                if error_code == 109:
                    self.log("Клиент закрыл соединение во время подключения.")
                elif error_code == 2:
                    self.log("Ошибка создания пайпа: не найден (возможно, занят). Ждём...")
                else:
                    self.log(f"Ошибка пайпа: {e} (код {error_code})")
                time.sleep(2)
            except Exception as e:
                self.log(f"Неизвестная ошибка: {e}")
                time.sleep(2)
            finally:
                if self.pipe:
                    try:
                        win32file.CloseHandle(self.pipe)
                    except:
                        pass
                    self.pipe = None
                time.sleep(0.5)

        self.stopped = True
        self.log("Приём данных остановлен.")

    def stop(self):
        """Останавливает прослушивание."""
        self.log(f"Прием данных через пайп {self.pipe_path} останавливается...")
        self.running = False
        if self.stop_event:
            win32event.SetEvent(self.stop_event)  # Прерываем ожидание
        if self.thread:
            self.thread.join(5)  # Даем время на завершение
        self.log("Приёмник остановлен.")
