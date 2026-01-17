import tkinter as tk
from tkinter import ttk
import re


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
        self.window.title(f"Параметры события {event_id}")
        self.window.geometry(config.get("default_geometry", "400x300"))
        self.window.resizable(False, False)

        # Центрирование
        self.window.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() // 2) - (self.window.winfo_width() // 2)
        y = parent.winfo_y() + (parent.winfo_height() // 2) - (self.window.winfo_height() // 2)
        self.window.geometry(f"+{x}+{y}")

        # Фрейм для полей
        frame = tk.Frame(self.window)
        frame.pack(padx=20, pady=20, fill="both", expand=True)

        # Создаём поля
        for i, (key, opts) in enumerate(self.parameters.items()):
            label_text = opts.get("label", key.replace("_", " ").title())
            tk.Label(frame, text=label_text).grid(row=i, column=0, sticky="w", pady=5)

            param_type = opts.get("type", "text").lower()
            default = opts.get("default", "")
            value = data.get(key, default)
            if value is None:
                value = ""

            if param_type == "checkbox":
                var = tk.BooleanVar(value=bool(value))
                entry = tk.Checkbutton(frame, variable=var)
                entry.var = var
            elif param_type == "number":
                var = tk.StringVar(value=str(value) if value != "" else "")
                entry = tk.Entry(frame, textvariable=var)
                entry.var = var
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
                var = tk.StringVar(value=str(value) if str(value) in values else (values[0] if values else ""))
                only_options = opts.get("only_options", False)
                entry = ttk.Combobox(frame, textvariable=var, values=values, state="readonly" if only_options else "normal")
                entry.var = var
            else:  # text
                var = tk.StringVar(value=str(value) if value is not None else "")
                entry = tk.Entry(frame, textvariable=var)
                entry.var = var

            entry.grid(row=i, column=1, padx=(10, 0), pady=5, sticky="ew")
            self.entries[key] = entry

        frame.grid_columnconfigure(1, weight=1)

        btn_frame = tk.Frame(self.window)
        btn_frame.pack(pady=(0, 20))

        tk.Button(btn_frame, text="✅ Отправить", width=10, command=self.submit).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Отмена", width=10, command=self.cancel).pack(side="left", padx=5)

        self.window.protocol("WM_DELETE_WINDOW", self.cancel)

    def submit(self):
        result = {}
        for key, widget in self.entries.items():
            try:
                if isinstance(widget, tk.Checkbutton):
                    result[key] = widget.var.get()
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