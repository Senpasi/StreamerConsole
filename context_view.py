import tkinter as tk
from tkinter import ttk, messagebox


class ContextView:
    def __init__(self, parent):
        self.parent = parent
        self._context_window = tk.Toplevel(self.parent)
        self._context_window.title("Контекст")
        self._context_window.geometry("800x500")
        self._context_window.transient(self.parent)
        self._context_window.grab_set()
        self._context_window.protocol("WM_DELETE_WINDOW", self._on_context_window_close)

        # Фрейм для разделения: слева — ключи, справа — значение
        split_frame = ttk.PanedWindow(self._context_window, orient=tk.HORIZONTAL)
        split_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # --- Левая часть: список ключей ---
        left_frame = ttk.Frame(split_frame)
        split_frame.add(left_frame, weight=1)

        ttk.Label(left_frame, text="Ключи контекста", font=("Helvetica", 10, "bold")).pack(anchor="nw", pady=(0, 5))

        listbox_frame = ttk.Frame(left_frame)
        listbox_frame.pack(fill=tk.BOTH, expand=True)

        self.context_listbox = tk.Listbox(listbox_frame, exportselection=False)
        self.context_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        listbox_scroll = ttk.Scrollbar(listbox_frame, orient=tk.VERTICAL, command=self.context_listbox.yview)
        listbox_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.context_listbox.config(yscrollcommand=listbox_scroll.set)

        # Заполняем ключи
        self.update_context_listbox()

        # Привязка выбора ключа
        self.context_listbox.bind("<<ListboxSelect>>", self._on_context_key_select)

        # --- Правая часть: значение ---
        right_frame = ttk.Frame(split_frame)
        split_frame.add(right_frame, weight=3)

        ttk.Label(right_frame, text="Значение", font=("Helvetica", 10, "bold")).pack(anchor="nw", pady=(0, 5))

        self.context_value_text = tk.Text(right_frame, wrap=tk.WORD, state='disabled', font=("Consolas", 9))
        self.context_value_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        value_scroll = ttk.Scrollbar(right_frame, orient=tk.VERTICAL, command=self.context_value_text.yview)
        value_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.context_value_text.config(yscrollcommand=value_scroll.set)

        # Кнопка обновить
        btn_refresh = ttk.Button(self._context_window, text="Обновить", command=self.update_context_listbox)
        btn_refresh.pack(side=tk.BOTTOM, pady=5)

        # Если есть ключи — выбрать первый
        if self.context_listbox.size() > 0:
            self.context_listbox.selection_set(0)
            self._on_context_key_select()

    def update_context_listbox(self):
        """Обновляет список ключей контекста"""
        if not hasattr(self, 'context_listbox'):
            return
        self.context_listbox.delete(0, tk.END)
        keys = sorted(self.parent.context.get_all().keys())
        for key in keys:
            self.context_listbox.insert(tk.END, key)

    def _on_context_key_select(self, event=None):
        """Отображает значение для выбранного ключа"""
        selected = self.context_listbox.curselection()
        if not selected:
            return
        key = self.context_listbox.get(selected[0])
        value = self.parent.context.get(key)

        self.context_value_text.config(state='normal')
        self.context_value_text.delete(1.0, tk.END)

        import pprint
        pp = pprint.PrettyPrinter(indent=2)
        formatted_value = pp.pformat(value)

        self.context_value_text.insert(tk.END, formatted_value)
        self.context_value_text.config(state='disabled')

    def _on_context_window_close(self):
        """Закрытие окна контекста"""
        if hasattr(self, '_context_window'):
            self._context_window.destroy()
            self._context_window = None
        if self.parent and hasattr(self.parent, '_context_view'):
            if self.parent._context_view == self:
                self.parent._context_view = None
                self.parent.focus_force()

    def lift(self):
        if hasattr(self, '_context_window'):
            self._context_window.lift()
            self._context_window.focus_force()
