import queue
import sounddevice as sd
from vosk import Model, KaldiRecognizer
import json
import os
import threading
import time
from .base_context_source import BaseContextSource


class VoskRecognizer(BaseContextSource):
    def __init__(self, options=None, logger=None):
        super().__init__(options, logger)
        if options is None:
            options = {}
        self.models_path = options.get('models_path', 'context_sources/vosk_models/')
        self.default_model =  options.get('default_model', 'vosk-model-small-ru-0.22')
        self.model_path = os.path.join(self.models_path, self.default_model)
        self.sample_rate = options.get('sample_rate', 16000)
        self.model = None
        self.q = queue.Queue()
        self.recognizer = None

    def get_models_list(self):
        if os.path.exists(self.models_path):
            return [f for f in os.listdir(self.models_path) if os.path.isdir(os.path.join(self.models_path, f))]
        else:
            return []

    def get_required_fields(self):
        """Возвращает список полей, которые требуются для запуска"""
        models = self.get_models_list()
        if self.default_model not in models:
            self.default_model = models[0] if models else ""
        return [
            {
                "id": "model_path",
                "label": _("Путь к модели Vosk"),
                "placeholder": "",
                "type": "combobox",
                "values": models,
                "default": self.default_model,
                "help": _("Укажите путь к распакованной модели Vosk на диске")
            }
        ]

    def is_ready(self):
        """Проверяет, готов ли источник к запуску"""
        return os.path.exists(self.model_path)

    def load_model(self):
        """Загружает модель Vosk"""
        if not os.path.exists(self.model_path):
            self.log(_("❌ Модель не найдена: {}").format(self.model_path))
            self.log(_("Проверьте путь к модели или скачайте модель с {}").format('https://alphacephei.com/vosk/models'))
            self.log(_("и распакуйте в папку {}").format(self.model_path))
            return False

        try:
            self.log(_("Загружаем модель {}...").format(self.model_path))
            self.model = Model(self.model_path)
            self.recognizer = KaldiRecognizer(self.model, self.sample_rate)
            self.log(_("✅ Модель загружена"))
            return True
        except Exception as e:
            self.log(_("❌ Ошибка загрузки модели: {}").format(e))
            return False

    def init(self):
        """Инициализация распознавателя"""
        self.log(_("Инициализация модуля распознавания речи..."))
        return self.load_model()

    def set_config(self, config):
        self.model_path = os.path.join(self.models_path, config.get("model_path", "").strip())
        self.init()

    def start(self, callback=None):
        """Запускает распознавание речи в фоновом потоке"""
        if self.running:
            self.log(_("Уже запущено"))
            return

        self.callback = callback
        if not self.model:
            self.log(_("Модель не загружена"))
            return

        self.running = True
        thread = threading.Thread(target=self._recognition_thread, daemon=True)
        thread.start()
        self.log(_("🎙 Распознавание речи запущено"))

    def stop(self):
        """Останавливает распознавание"""
        if not self.running:
            return
        self.running = False
        self.log(_("🛑 Распознавание остановлено"))

    def _recognition_thread(self):
        """Фоновый поток для записи и распознавания"""
        try:
            with sd.RawInputStream(samplerate=self.sample_rate, blocksize=8000, dtype="int16",
                                   channels=1, callback=self._audio_callback):
                self.log(_("Ожидание речи..."))
                while self.running:
                    if not self.q.empty():
                        data = self.q.get()
                        if self.recognizer.AcceptWaveform(data):
                            result = self.recognizer.Result()
                            try:
                                text = json.loads(result).get("text", "").strip()
                                if text:
                                    self._on_recognized(text)
                            except Exception as e:
                                self.log(_("Ошибка разбора результата: {}").format(e))
                        # else:
                        #   partial = self.recognizer.PartialResult()
                    time.sleep(0.1)
        except Exception as e:
            self.log(_("Ошибка в потоке распознавания: {}").format(e))
        finally:
            self.stop()

    def _audio_callback(self, indata, frames, time, status):
        """Коллбэк записи аудио"""
        if status:
            self.log(_("Статус записи: {}").format(status))
        self.q.put(bytes(indata))

    def _on_recognized(self, text):
        """Вызывается при успешном распознавании"""
        if hasattr(self, 'activity_callback'):
            self.activity_callback(True)
        #     на форме:
        #     if active:
        #         self.mic_indicator.itemconfig(self.mic_indicator_circle, fill="red")
        #         # Через 500 мс вернём в зелёный (пока идёт сессия)
        #         self.voice_frame.after(500, lambda: self.mic_indicator.itemconfig(self.mic_indicator_circle, fill="green"))
        if self.callback:
            self.callback(self, text)
        else:
            self.log(_("Распознано: {}").format(text))


# === Утилита для проверки микрофона ===
def test_microphone():
    """Простая проверка доступности микрофона"""
    try:
        devices = sd.query_devices()
        default_input = sd.default.device[0]
        device_info = devices[default_input]
        print(f"Используется микрофон: {device_info['name']} (входные каналы: {device_info['max_input_channels']})")
        return device_info['max_input_channels'] > 0
    except Exception as e:
        print(f"Ошибка при проверке микрофона: {e}")
        return False