import random
import tkinter as tk
from tkinter import ttk
import re
from chlorophyll import CodeView
from pygments.lexers import get_lexer_by_name


def get_nested_value(data, path: str, default=None):
    """
    Рекурсивно извлекает значение из словаря или списка по пути с поддержкой:
    - .ключ — доступ к dict
    - [n] — индекс в списке
    - [] — раскрытие всех элементов списка
    Работает с вложенными списками: "a[].b[].c"
    """
    if not path or not isinstance(path, str):
        return default

    # Разбираем путь на токены: key, [n], []
    tokens = _tokenize_path(path)
    if not tokens:
        return default

    return _get_by_tokens(data, tokens, default)


def _tokenize_path(path: str):
    """Разбивает путь на токены: 'a[0].b[].c' → ['a', '[0]', 'b', '[]', 'c']"""
    tokens = []
    token = ""
    i = 0
    while i < len(path):
        char = path[i]
        if char == '[':
            if token:
                tokens.append(token)
                token = ""
            bracket = ""
            while i < len(path):
                bracket += path[i]
                if path[i] == ']':
                    break
                i += 1
            else:
                tokens.append(bracket)
                continue
            tokens.append(bracket)
        elif char == '.':
            if token:
                tokens.append(token)
                token = ""
        else:
            token += char
        i += 1
    if token:
        tokens.append(token)
    return tokens


def _get_by_tokens(data, tokens, default):
    """Рекурсивно обрабатывает токены с поддержкой списков и []"""
    if not tokens:
        return data

    token = tokens[0]
    rest = tokens[1:]

    if isinstance(data, dict):
        if token in data:
            return _get_by_tokens(data[token], rest, default)
        else:
            return default

    elif isinstance(data, (list, tuple)):
        if token == "[]":
            # Раскрыть все элементы списка, рекурсивно обработать каждый
            result = []
            for item in data:
                val = _get_by_tokens(item, rest, default)
                if val is not default:
                    # Если результат — список, распакуем его (чтобы избежать вложенности [ [...], [...] ])
                    if isinstance(val, (list, tuple)):
                        result.extend(val)
                    else:
                        result.append(val)
            return result if result else default
        elif re.match(r"^\\[(\d+)\\]$", token):
            match = re.match(r"[(\d+)]", token)
            idx = int(match.group(1))
            if 0 <= idx < len(data):
                return _get_by_tokens(data[idx], rest, default)
            else:
                return default
        else:
            return default

    else:
        return default


class ParametersDialog:
    def __init__(self, parent, event_id, parameters, on_submit, data, config=None, context=None):
        if config is None:
            config = {}
        if context is None:
            context = {}
        self.event_id = event_id
        self.parameters = parameters  # Словарь: {name: {label, type, default, options?}}
        self.on_submit = on_submit
        self.entries = {}
        self.window = tk.Toplevel(parent)
        self.window.transient()  # Не всплывает поверх всех окон
        self.window.grab_set()   # Но захватывает события пока открыто (локально модальное)
        self.window.title(_("Параметры события {}").format(event_id))
        self.window.geometry(config.get("default_geometry", "400x300"))
        self.window.resizable(False, False)

        # Центрирование
        self.window.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() // 2) - (self.window.winfo_width() // 2)
        y = parent.winfo_y() + (parent.winfo_height() // 2) - (self.window.winfo_height() // 2)
        self.window.geometry(f"+{x}+{y}")

        # Собираем все ключи в порядке добавления для навигации
        self.param_keys = list(self.parameters.keys())

        # Фрейм для полей
        frame = tk.Frame(self.window)
        frame.pack(padx=20, pady=20, fill="both", expand=True)
        frame.grid_columnconfigure(1, weight=1)

        # Создаём поля
        row = 0
        for i, (key, opts) in enumerate(self.parameters.items()):
            label_text = opts.get("label", key.replace("_", " ").title())
            tk.Label(frame, text=label_text).grid(row=row, column=0, sticky="w", pady=5)

            param_type = opts.get("type", "text").lower()
            default = opts.get("default", "")
            value = data.get(key, default)
            if value is None:
                value = ""

            on_enter = opts.get("on_enter", "auto")

            if param_type == "checkbox":
                var = tk.BooleanVar(value=bool(value))
                entry = ttk.Checkbutton(frame, variable=var)
                entry.var = var

            elif param_type == "number":
                var = tk.StringVar(value=str(value) if value != "" else "")
                entry = tk.Entry(frame, textvariable=var)
                entry.var = var
                self._bind_enter_key(entry, on_enter, key)

            elif param_type == "select":
                options_source = opts.get("options", [])
                if isinstance(options_source, str):
                    raw_options = get_nested_value(context, options_source, [])
                else:
                    raw_options = options_source
                if isinstance(raw_options, (list, tuple)):
                    values = [str(item) for item in raw_options]
                else:
                    values = []

                weights_source = opts.get("weights", None)
                weights = None
                if weights_source is not None:
                    if isinstance(weights_source, str):
                        raw_weights = get_nested_value(context, weights_source, [])
                    else:
                        raw_weights = weights_source
                    if isinstance(raw_weights, (list, tuple)) and len(raw_weights) == len(values):
                        try:
                            weights = [float(w) for w in raw_weights]
                        except (ValueError, TypeError):
                            weights = None

                if value != "" and value is not None:
                    selected_value = str(value)
                else:
                    if opts.get("default_random", False) and values:
                        if weights:
                            selected_value = random.choices(values, weights=weights)[0]
                        else:
                            selected_value = random.choice(values)
                    else:
                        selected_value = values[0] if values else ""

                var = tk.StringVar(value=selected_value)
                only_options = opts.get("only_options", False)
                entry = ttk.Combobox(frame, textvariable=var, values=values, state="readonly" if only_options else "normal")
                entry.var = var
                self._bind_enter_key(entry, on_enter, key)

            elif param_type == "textarea":
                text_frame = tk.Frame(frame)
                text_frame.grid(row=row, column=1, padx=(10, 0), pady=5, sticky="ew")
                height = opts.get("height", 5)
                # row += height-1
                text_widget = tk.Text(text_frame, height=height, width=40)
                scrollbar = ttk.Scrollbar(text_frame, orient="vertical", command=text_widget.yview)
                text_widget.configure(yscrollcommand=scrollbar.set)

                text_widget.pack(side="left", fill="both", expand=True)
                scrollbar.pack(side="right", fill="y")

                if value:
                    text_widget.insert("1.0", str(value))

                entry = text_widget
                entry.widget_type = "textarea"

            elif param_type == "code":
                # Используем ChlorophyllText
                text_frame = tk.Frame(frame)
                text_frame.grid(row=row, column=1, padx=(10, 0), pady=5, sticky="ew")

                lexer = opts.get("lexer", "text")  # например: "python", "sql", "json"
                font_name = opts.get("font", "Consolas")
                font_size = opts.get("font_size", 10)
                height = opts.get("height", 5)
                # row += height-1

                code_widget = CodeView(
                    text_frame,
                    lexer=get_lexer_by_name(lexer),
                    color_scheme="dracula",
                    font=f"{font_name} {font_size}",
                    default_context_menu=True,
                    undo=True
                )
                code_widget.configure(height=height)
                code_widget.pack(fill="both", expand=True)

                if value:
                    code_widget.content = str(value)

                entry = code_widget
                entry.widget_type = "code"
                # self.entries[key] = entry

            else:  # text
                var = tk.StringVar(value=str(value) if value is not None else "")
                entry = tk.Entry(frame, textvariable=var)
                entry.var = var
                self._bind_enter_key(entry, on_enter, key)

            if param_type != "textarea" and  param_type != "code":
                entry.grid(row=row, column=1, padx=(10, 0), pady=5, sticky="ew")
            self.entries[key] = entry
            row += 1

        btn_frame = tk.Frame(self.window)
        btn_frame.pack(pady=(0, 20))

        tk.Button(btn_frame, text=_("✅ Отправить"), width=10, command=self.submit).pack(side="left", padx=5)
        tk.Button(btn_frame, text=_("Отмена"), width=10, command=self.cancel).pack(side="left", padx=5)

        self.window.protocol("WM_DELETE_WINDOW", self.cancel)

    def _bind_enter_key(self, widget, on_enter, current_key):
        """Привязывает Enter-событие к виджету в зависимости от on_enter."""
        if not on_enter:
            return

        def handle_enter(event=None):
            if on_enter == "auto":
                # Авто: если последнее поле — submit, иначе next
                current_idx = self.param_keys.index(current_key)
                if current_idx == len(self.param_keys) - 1:
                    self.submit()
                else:
                    self.focus_next_field(current_key)
            elif on_enter == "submit":
                self.submit()
            elif on_enter == "next":
                self.focus_next_field(current_key)
            elif on_enter in self.entries:
                self.entries[on_enter].focus_set()

        widget.bind("<Return>", handle_enter)

    def focus_next_field(self, current_key):
        """Фокусируется на следующем поле ввода."""
        try:
            idx = self.param_keys.index(current_key)
            next_key = self.param_keys[idx + 1]
            next_widget = self.entries[next_key]

            if hasattr(next_widget, 'widget_type') and next_widget.widget_type in ("textarea", "code"):
                next_widget.focus_set()
            elif isinstance(next_widget, (tk.Entry, ttk.Combobox)):
                next_widget.focus_set()
            else:
                # Если это не фокусируемое поле — попробуем всё равно установить фокус
                next_widget.focus_set()
        except (IndexError, KeyError):
            pass

    def submit(self):
        result = {}
        for key, widget in self.entries.items():
            try:
                widget_type = widget.widget_type if hasattr(widget, "widget_type") else None
                if isinstance(widget, tk.Checkbutton):
                    result[key] = widget.var.get()
                elif widget_type == "textarea":
                    result[key] = widget.get("1.0", "end-1c").strip() or None
                elif widget_type == "code":
                    raw = widget.content.strip()
                    result[key] = raw if raw else None
                else:
                    if self.parameters[key].get("type") == "number":
                        result[key] = float(widget.var.get())
                    else:
                        result[key] = widget.var.get()
            except ValueError:
                result[key] = None

        self.on_submit(result)
        self.window.destroy()

    def cancel(self):
        self.on_submit(None)
        self.window.destroy()