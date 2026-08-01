from .base_pool import BasePool
import tkinter as tk
from tkinter import ttk

class SimpleChosePool(BasePool):
    def __init__(self, options=None, logger=None):
        super().__init__(options, logger)
        self.choices = options.get("choices", [])
        for i in range(0, len(self.choices)):
            setattr(self, f"choice{i}_votes", 0)

    def on_donation_message(self, data):
        action = data.get("action")
        if action == "vote":
            choice = data.get("choice")
            user = data.get("user", "Unknown")
            try:
                idx = int(choice)
                if 0 <= idx <= len(self.choices)-1:
                    setattr(self, f"choice{idx}_votes", getattr(self, f"choice{idx}_votes") + 1)
                    self.add_vote_to_log(_("Голос {} за вариант {}: {}").format(user, idx, self.choices[idx]))
            except (ValueError, TypeError):
                if choice in self.choices:
                    idx = self.choices.index(choice)
                    setattr(self, f"choice{idx}_votes", getattr(self, f"choice{idx}_votes") + 1)
                    self.add_vote_to_log(_("Голос {} за вариант {}: {}").format(user, idx, choice))
        self.update_poll_display()

    def on_new_poll(self, data):
        self.choices = data.get("choices", [])
        self.reset_votes()
        self.update_poll_display()
        super().on_new_poll(data)

    def reset_votes(self):
        """Сброс голосов"""
        for i in range(0, len(self.choices)):
            setattr(self, f"choice{i}_votes", 0)
        self.update_poll_display()

    def increment_vote(self, idx):
        """Увеличить голос вручную"""
        current = getattr(self, f"choice{idx}_votes", 0)
        setattr(self, f"choice{idx}_votes", current + 1)
        self.add_vote_to_log(_("Ручное добавление голоса за вариант {}: {}").format(idx, self.choices[idx]))
        self.update_poll_display()

    def decrement_vote(self, idx):
        """Уменьшить голос вручную (минимум 0)"""
        current = getattr(self, f"choice{idx}_votes", 0)
        if current > 0:
            setattr(self, f"choice{idx}_votes", current - 1)
            self.add_vote_to_log(_("Ручное удаление голоса за вариант {}: {}").format(idx, self.choices[idx]))
            self.update_poll_display()

    def get_finish_data(self):
        return super().get_finish_data() | {
            'choices': self.choices,
            'votes': {i: getattr(self, f'choice{i}_votes', 0) for i in range(0, len(self.choices))}
        }

    def update_poll_display(self):
        """Обновляет отображение опроса."""
        if not self.poll_options_frame:
            return

        for widget in self.poll_options_frame.winfo_children():
            widget.destroy()

        total_votes = sum(getattr(self, f'choice{i}_votes', 0) for i in range(0, len(self.choices)))

        for i, choice in enumerate(self.choices):
            votes = getattr(self, f'choice{i}_votes', 0)
            percent = (votes / total_votes * 100) if total_votes > 0 else 0

            frame = ttk.Frame(self.poll_options_frame)
            frame.pack(fill="x", pady=2)

            # Кнопка уменьшения
            btn_minus = ttk.Button(frame, text="−", width=2, command=lambda i=i: self.decrement_vote(i))
            btn_minus.pack(side="left", padx=(0, 5))

            # Кнопка увеличения
            btn_plus = ttk.Button(frame, text="+", width=2, command=lambda i=i: self.increment_vote(i))
            btn_plus.pack(side="right", padx=(5, 0))

            # Прогресс и текст по центру
            center_frame = ttk.Frame(frame)
            center_frame.pack(side="left", fill="x", expand=True)

            label_text = f"{choice}: {votes} ({percent:.1f}%)"
            label = ttk.Label(center_frame, text=label_text)
            label.pack(anchor="w")

            bar = ttk.Progressbar(center_frame, orient="horizontal", length=150, mode="determinate", value=percent)
            bar.pack(fill="x", expand=True, pady=1)
