import tkinter as tk
from tkinter import ttk

class ContextSourcesUI:
    def __init__(self, parent, sources, on_start, on_stop, on_log):
        """
        :param parent: родительский виджет (обычно Frame)
        :param sources: список источников контекста
        :param on_start: callback(source, config) для запуска источника
        :param on_stop: callback(source) для остановки
        :param on_log: функция логирования
        """
        self.parent = parent
        self.sources = sources
        self.on_start = on_start
        self.on_stop = on_stop
        self.on_log = on_log

        self.entries = {}
        self.widgets = {}

        self.frame = tk.Frame(parent)
        self.frame.grid(row=1, column=0, columnspan=2, padx=10, pady=10, sticky="ew")
        self.frame.grid_remove()  # Скрыто по умолчанию
        self.frame.grid_columnconfigure(0, weight=1)

        self._build_ui()

    def _build_ui(self):
        """Создаёт интерфейс для всех источников"""
        for widget in self.frame.winfo_children():
            widget.destroy()
        self.entries.clear()
        self.widgets.clear()

        if not self.sources:
            self.frame.grid_remove()
            return

        for source in self.sources:
            self._create_source_panel(source)

        self.frame.grid()

    def _create_source_panel(self, source):
        """Создаёт панель управления для одного источника"""
        try:
            fields = source.get_required_fields() or []
        except Exception as e:
            self.on_log(_("[ERROR] Ошибка при получении полей для {}: {}").format(source.getTitle(), e))
            fields = []

        panel = ttk.LabelFrame(self.frame, text=source.getTitle())
        panel.grid(sticky="ew", padx=5, pady=2, column=0, row=len(self.frame.grid_slaves()))
        panel.grid_columnconfigure(1, weight=1)

        # Заголовок
        # tk.Label(panel, text=f"{source.getTitle()}:").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 5))

        # Поля ввода
        row_frame = tk.Frame(panel)
        row_frame.grid(row=1, column=0, columnspan=2, sticky="ew", padx=5, pady=(0, 5))
        row_frame.grid_columnconfigure(1, weight=1)

        entries = {}
        for i, field in enumerate(fields):
            fid = field["id"]
            label = field.get("label", fid)
            help_text = field.get("help", "")
            field_type = field.get("type", "text")  # по умолчанию текстовое поле

            ttk.Label(row_frame, text=label + ":", width=15, anchor="w").grid(row=i, column=0, sticky="w", padx=(0, 5))

            if field_type == "combobox":
                values = field.get("values", [])
                default = field.get("default", "")
                combobox = ttk.Combobox(row_frame, values=values, state="readonly", width=25)
                combobox.grid(row=i, column=1, padx=(0, 5), sticky="ew")
                if default in values:
                    combobox.set(default)
                else:
                    combobox.set(values[0] if values else "")
                entries[fid] = combobox
            else:  # обычное текстовое поле
                placeholder = field.get("placeholder", "")
                entry = tk.Entry(row_frame, width=25)
                entry.grid(row=i, column=1, padx=(0, 5), sticky="ew")
                entry.insert(0, placeholder)
                entries[fid] = entry

                if help_text:
                    tip = tk.Label(row_frame, text="❓", fg="blue", cursor="hand2")
                    tip.grid(row=i, column=2, sticky="w")
                    tip.bind("<Button-1>", lambda e, msg=help_text: self._show_tooltip(msg))

        # Кнопки
        btn_frame = tk.Frame(panel)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=(5, 0))

        start_btn = ttk.Button(btn_frame, text="Start", width=10,
                              command=lambda: self._start_source(source, entries))
        start_btn.pack(side=tk.LEFT, padx=(0, 5))

        stop_btn = ttk.Button(btn_frame, text="Stop", width=10,
                             command=lambda: self._stop_source(source))

        stop_btn.pack(side=tk.LEFT)

        # Сохраняем ссылки
        self.widgets[source] = {"start_btn": start_btn, "stop_btn": stop_btn}
        self.entries[source] = entries

        if source.running:
            self.widgets[source]["start_btn"].config(state="disabled")
            self.widgets[source]["stop_btn"].config(state="normal")
        else:
            self.widgets[source]["start_btn"].config(state="normal")
            self.widgets[source]["stop_btn"].config(state="disabled")

    def _start_source(self, source, entries):
        config = {fid: entry.get().strip() for fid, entry in entries.items()}
        try:
            self.on_start(source, config)
            self.widgets[source]["start_btn"].config(state="disabled")
            self.widgets[source]["stop_btn"].config(state="normal")
        except Exception as e:
            self.on_log(_("[ERROR] Не удалось запустить {}: {}").format(source.getTitle(), e))

    def _stop_source(self, source):
        try:
            self.on_stop(source)
            if source in self.widgets:
                self.widgets[source]["start_btn"].config(state="normal")
                self.widgets[source]["stop_btn"].config(state="disabled")
        except Exception as e:
            self.on_log(_("[ERROR] Ошибка при остановке {}: {}").format(source.getTitle(), e))

    def _show_tooltip(self, text):
        tooltip = tk.Toplevel(self.parent)
        tooltip.wm_overrideredirect(True)
        tooltip.geometry(f"+{self.parent.winfo_pointerx()+10}+{self.parent.winfo_pointery()+10}")
        label = tk.Label(tooltip, text=text, bg="lightyellow", relief="solid", borderwidth=1,
                         font=("TkDefaultFont", 9))
        label.pack()
        tooltip.after(3000, tooltip.destroy)

    def update_sources(self, sources):
        """Обновляет список источников и перестраивает UI"""
        self.sources = sources
        self._build_ui()

    def destroy(self):
        """Удаляет фрейм из интерфейса"""
        self.frame.destroy()