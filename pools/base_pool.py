import tkinter as tk
from datetime import datetime
from tkinter import ttk


class BasePool:
    def __init__(self, options=None, logger=None):
        self._on_finish = None
        self._on_close = None
        if options is None:
            options = {}
        self._id = options.get('id', self.__class__.__name__)
        self._title = options.get('title', self._id)
        self._question = options.get('question', '')
        self._is_finished = False
        self.logger = logger
        self._vote_log = []
        self.poll_window = None
        self.vote_log_text = None
        self.poll_options_frame = None
        self.poll_question_label = None
        self.finish_btn = None

    def on_game_message(self, data):
        pass

    def on_context_message(self, data):
        pass

    def on_donation_message(self, data):
        pass

    def on_new_poll(self, data):
        self._is_finished = False
        if self.finish_btn:
            self.finish_btn.config(state='normal')
        pass

    def getTitle(self):
        return self._title

    def getQuestion(self):
        return self._question

    def log(self, message, level="info"):
        if self.logger:
            self.logger(f"[{self.getTitle()}] {message}", level)

    def getForm(self, parent: tk.Tk, on_close=None, on_finish=None):
        """Создает и возвращает окно опроса."""
        self._on_close = on_close
        self._on_finish = on_finish

        # Создаем новое окно
        self.poll_window = tk.Toplevel(parent)
        self.poll_window.title(_("Активный опрос"))
        self.poll_window.geometry("800x600")
        self.poll_window.transient(parent)
        self.poll_window.resizable(True, True)

        # Центрирование
        self.poll_window.update_idletasks()
        x = parent.winfo_x() + 20 + (parent.winfo_width() // 2) - (self.poll_window.winfo_width() // 2)
        y = parent.winfo_y() + 20 + (parent.winfo_height() // 2) - (self.poll_window.winfo_height() // 2)
        self.poll_window.geometry(f"+{x}+{y}")

        # Заголовок
        title_label = ttk.Label(self.poll_window, text=self.getTitle(), font=("Helvetica", 12, "bold"))
        title_label.pack(pady=10)

        # Вопрос
        self.poll_question_label = ttk.Label(self.poll_window, text=self.getQuestion(), font=("Helvetica", 10, "italic"))
        self.poll_question_label.pack(pady=5)

        # Фрейм для вариантов
        self.poll_options_frame = ttk.Frame(self.poll_window)
        self.poll_options_frame.pack(fill="both", expand=True, padx=20, pady=10)

        # Фрейм для журнала
        log_frame = ttk.Frame(self.poll_window, padding=0)
        log_frame.pack(fill="both", expand=True, padx=20, pady=10)

        # Text widget для журнала (только чтение)
        self.vote_log_text = tk.Text(log_frame, height=8, state="disabled", wrap="word", font=("Courier", 9))
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.vote_log_text.yview)
        self.vote_log_text.configure(yscrollcommand=scrollbar.set)

        self.vote_log_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Кнопка закрытия
        buttons_frame = ttk.Frame(self.poll_window)
        buttons_frame.pack(fill="x", padx=10, pady=10)
        self.finish_btn = ttk.Button(buttons_frame, text=_("Закончить голосование"), command=self.on_finish)
        self.finish_btn.pack(side="left", padx=10, pady=10)
        self.finish_btn.config(state='disabled' if self._is_finished else 'normal')
        close_btn = ttk.Button(buttons_frame, text=_("Закрыть"), command=self.on_close)
        close_btn.pack(side="right", padx=10, pady=10)

        self.poll_window.protocol("WM_DELETE_WINDOW", self.on_close)

        return self.poll_window

    def get_finish_data(self):
        return {
            'id': self._id,
            'is_finished': self._is_finished,
            'vote_log': self._vote_log,
            'title': self.getTitle(),
        }

    def add_vote_to_log(self, vote_info: str):
        """Добавляет запись в журнал голосования с задержкой через after() для потоковой безопасности."""
        current_time = datetime.now().strftime("%H:%M:%S")
        self._vote_log.append(f"{current_time}: {vote_info}")
        # Планируем обновление интерфейса в основном потоке
        if self.vote_log_text:
            self.vote_log_text.master.after(0, self._update_vote_log_display)

    def _update_vote_log_display(self, event=None):
        """Обновляет отображение журнала голосования."""
        if not self.vote_log_text:
            return
        self.vote_log_text.config(state="normal")
        self.vote_log_text.delete(1.0, tk.END)
        self.vote_log_text.insert(tk.END, "\n".join(self._vote_log[-1000:]))  # Показываем последние 1000 записей
        self.vote_log_text.see(tk.END)  # Автопрокрутка вниз
        self.vote_log_text.config(state="disabled")

    def update_poll_display(self):
        """Обновляет отображение опроса."""
        pass

    def on_close(self):
        # todo: refactor
        self.poll_question_label = None
        self.poll_options_frame = None
        self.vote_log_text = None
        self.finish_btn = None
        if self._on_close:
            self._on_close()

    def on_finish(self):
        self._is_finished = True
        if self.finish_btn:
            self.finish_btn.config(state='disabled')
        if self._on_finish:
            self._on_finish()