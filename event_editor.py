import json
import yaml
import tkinter as tk
from tkinter import ttk, messagebox
from chlorophyll import CodeView
from pygments.lexers.data import JsonLexer, YamlLexer


class EventEditorDialog:
    def __init__(self, parent, event_id, event_data, on_save, text_format='json'):
        self.parent = parent
        self.event_id = event_id
        self.event_data = event_data.copy()
        self.format = text_format
        self.on_save = on_save
        self.result = None
        self._setup_window()

    def _setup_window(self):
        self.window = tk.Toplevel(self.parent)
        self.window.title(_("Редактирование события: {}").format(self.event_id))
        self.window.geometry("700x500")
        self.window.transient(self.parent)
        self.window.grab_set()
        self.window.focus_force()

        # Центрируем окно
        self.window.update_idletasks()
        x = self.parent.winfo_x() + (self.parent.winfo_width() // 2) - (700 // 2)
        y = self.parent.winfo_y() + (self.parent.winfo_height() // 2) - (500 // 2)
        self.window.geometry(f"+{x}+{y}")

        # Текстовое поле с подсветкой JSON
        self.code_view = CodeView(self.window, lexer=YamlLexer if self.format == 'yaml' else JsonLexer, color_scheme="dracula", font="Consolas 11", default_context_menu=True, undo=True)
        self.code_view.tk.call("catch", "tcl_wordBreakAfter", "", 0)
        self.code_view.tk.call("set", "tcl_wordchars", r"[a-zA-Zа-яА-ЯёЁ0-9_-]")
        self.code_view.tk.call("set", "tcl_nonwordchars", r"[^a-zA-Zа-яА-ЯёЁ0-9_-]")
        self.code_view.pack(fill="both", expand=True, padx=10, pady=(10, 0))

        btn_frame = ttk.Frame(self.window)
        btn_frame.pack(pady=10)

        ttk.Button(btn_frame, text=_("Сохранить"), command=self._on_save).pack(side="left", padx=5)
        ttk.Button(btn_frame, text=_("Отмена"), command=self._on_cancel).pack(side="left", padx=5)

        if self.format == 'yaml':
            text_data = yaml.dump(self.event_data, allow_unicode=True, sort_keys=False)
        else:
            text_data = json.dumps(self.event_data, ensure_ascii=False, indent=4)
        self.code_view.insert("1.0", text_data)

    def _on_save(self):
        try:
            text_content = self.code_view.get("1.0", "end-1c").strip()
            if not text_content:
                messagebox.showwarning(_("Пусто"), _("Содержимое не может быть пустым."))
                return
            if self.format == 'yaml':
                parsed = yaml.safe_load(text_content)
            else:
                parsed = json.loads(text_content)
            for key in ['id', 'name']:
                if not parsed.get(key):
                    messagebox.showwarning(_("Ошибка"), _("Отсутствует обязательное поле '{}'.").format(key))
                    return
            if parsed.get('price') is None:
                messagebox.showwarning(_("Ошибка"), _("Отсутствует обязательное поле 'price'."))
                return
            parsed['modified'] = True
            result = self.on_save(self.event_id, parsed)
            if isinstance(result, str):
                messagebox.showerror(_("Ошибка"), result)
                return
            self.window.destroy()
        except (json.JSONDecodeError, yaml.YAMLError) as e:
            messagebox.showerror(
                _("Ошибка формата"),
                _("Некорректный {}:\n{}").format(self.format.upper(), e)
            )

    def _on_cancel(self):
        self.window.destroy()