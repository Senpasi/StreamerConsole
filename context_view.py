import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json
import os


class ContextView:
    def __init__(self, parent, logger):
        self.parent = parent
        self.logger = logger
        self._context_window = tk.Toplevel(self.parent)
        self._context_window.title(_("Контекст"))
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

        ttk.Label(left_frame, text=_("Ключи контекста"), font=("Helvetica", 10, "bold")).pack(anchor="nw", pady=(0, 5))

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

        ttk.Label(right_frame, text=_("Значение"), font=("Helvetica", 10, "bold")).pack(anchor="nw", pady=(0, 5))

        self.context_value_text = tk.Text(right_frame, wrap=tk.WORD, state='disabled', font=("Consolas", 9))
        self.context_value_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        value_scroll = ttk.Scrollbar(right_frame, orient=tk.VERTICAL, command=self.context_value_text.yview)
        value_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.context_value_text.config(yscrollcommand=value_scroll.set)

        # --- Кнопки ---
        button_frame = ttk.Frame(self._context_window)
        button_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=5, pady=5)

        btn_refresh = ttk.Button(button_frame, text=_("Обновить"), command=self.update_context_listbox)
        btn_refresh.pack(side=tk.LEFT, padx=(0, 5))

        btn_save = ttk.Button(button_frame, text=_("Сохранить как..."), command=self._save_context_to_file)
        btn_save.pack(side=tk.LEFT, padx=(0, 5))

        btn_load = ttk.Button(button_frame, text=_("Загрузить"), command=self._load_context_from_file)
        btn_load.pack(side=tk.LEFT, padx=(0, 5))

        btn_clear = ttk.Button(button_frame, text=_("Очистить"), command=self._clear_context)
        btn_clear.pack(side=tk.LEFT)

        # Если есть ключи — выбрать первый
        if self.context_listbox.size() > 0:
            self.context_listbox.selection_set(0)
            self._on_context_key_select()

    def log(self, message, level="info"):
        if self.logger:
            self.logger(f"[{self.__class__.__name__}] {message}", level)

    def update_context_listbox(self):
        """Обновляет список ключей контекста"""
        if not hasattr(self, 'context_listbox'):
            return
        self.context_listbox.delete(0, tk.END)
        keys = sorted(self.parent.context.get_all().keys())
        for key in keys:
            self.context_listbox.insert(tk.END, key)

    def _on_context_key_select(self, event=None):
        """Отображает значение для выбранного ключа в формате JSON или YAML"""
        selected = self.context_listbox.curselection()
        if not selected:
            return
        key = self.context_listbox.get(selected[0])
        value = self.parent.context.get(key)

        # Определяем формат отображения
        fmt = self.parent.config_data.get('context_view_format', 'json').lower()

        self.context_value_text.config(state='normal')
        self.context_value_text.delete(1.0, tk.END)

        try:
            if fmt == 'json':
                import json
                formatted = json.dumps(value, ensure_ascii=False, indent=2)
            elif fmt == 'yaml':
                import yaml
                formatted = yaml.dump(value, allow_unicode=True, default_flow_style=False, sort_keys=False, indent=2)
            else:  # fallback
                import pprint
                pp = pprint.PrettyPrinter(indent=2)
                formatted = pp.pformat(value)
        except Exception as e:
            formatted = _("[Ошибка форматирования: {}]\n").format(e) + str(value)

        self.context_value_text.insert(tk.END, formatted)
        self.context_value_text.config(state='disabled')

    def _save_context_to_file(self):
        """Сохраняет текущий контекст в файл JSON или YAML"""
        filename = filedialog.asksaveasfilename(
            title=_("Сохранить контекст как..."),
            defaultextension=".yaml",
            filetypes=[
                ("YAML files", "*.yaml;*.yml"),
                ("JSON files", "*.json"),
                ("All files", "*.*")
            ]
        )
        if not filename:
            return

        context_data = self.parent.context.get_all()

        try:
            if filename.endswith('.json'):
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump(context_data, f, ensure_ascii=False, indent=4)
            elif filename.endswith('.yaml') or filename.endswith('.yml'):
                import yaml
                with open(filename, 'w', encoding='utf-8') as f:
                    yaml.dump(context_data, f, allow_unicode=True, default_flow_style=False, sort_keys=False, indent=2)
            else:
                # Попробуем угадать по расширению, иначе — YAML по умолчанию
                import yaml
                with open(filename, 'w', encoding='utf-8') as f:
                    yaml.dump(context_data, f, allow_unicode=True, default_flow_style=False, sort_keys=False, indent=2)

            self.log(_("Контекст сохранён в файл: {}").format(filename))
        except Exception as e:
            self.log(_("Ошибка при сохранении контекста: {}").format(e), "error")
            messagebox.showerror("Ошибка", _("Не удалось сохранить файл:\n{}").format(e))

    def _load_context_from_file(self):
        """Загружает контекст из файла JSON или YAML"""
        filename = filedialog.askopenfilename(
            title=_("Загрузить контекст из файла"),
            filetypes=[
                ("JSON and YAML files", "*.json;*.yaml;*.yml"),
                ("JSON files", "*.json"),
                ("YAML files", "*.yaml;*.yml"),
                ("All files", "*.*")
            ]
        )
        if not filename:
            return

        if not messagebox.askyesno(_("Подтверждение"),
                                   _("Вы уверены, что хотите загрузить этот контекст?\nТекущий контекст будет заменён.")):
            return

        try:
            data = None
            if filename.endswith('.json'):
                with open(filename, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            elif filename.endswith('.yaml') or filename.endswith('.yml'):
                import yaml
                with open(filename, 'r', encoding='utf-8') as f:
                    data = yaml.safe_load(f) or {}
            else:
                # Попробуем определить по содержимому
                with open(filename, 'r', encoding='utf-8') as f:
                    content = f.read()
                if content.strip().startswith('{'):
                    data = json.loads(content)
                else:
                    import yaml
                    data = yaml.safe_load(content) or {}

            self.parent.context.clear()
            for key, value in data.items():
                self.parent.context.set(key, value)

            self.update_context_listbox()
            self._on_context_key_select()
            self.log(_("Контекст загружен из файла: {}").format(filename))
        except Exception as e:
            self.log(_("Ошибка при загрузке контекста: {}").format(e), "error")
            messagebox.showerror(_("Ошибка"), _("Не удалось загрузить файл:\n{}").format(e))

    def _clear_context(self):
        """Очищает весь контекст"""
        if not messagebox.askyesno(_("Подтверждение"), _("Вы действительно хотите очистить весь контекст?")):
            return

        self.parent.context.clear()
        self.update_context_listbox()
        self.context_value_text.config(state='normal')
        self.context_value_text.delete(1.0, tk.END)
        self.context_value_text.config(state='disabled')
        self.log(_("Контекст очищен пользователем."))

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
