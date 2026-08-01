from jinja2 import Environment, FileSystemLoader, Template
import tkinter as tk
from tkinter import ttk
import os
import sys

if getattr(sys, 'frozen', False):  # PyInstaller EXE
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

TEMPLATE_DIR = os.path.join(BASE_DIR, 'templates')

def load_template(template_name, profile=None, logger=None):
    env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))

    template_path = os.path.join(TEMPLATE_DIR, profile, template_name) if profile else os.path.join(TEMPLATE_DIR, template_name)
    default_profile_path = os.path.join(TEMPLATE_DIR, profile, "default.j2") if profile else None
    default_global_path = os.path.join(TEMPLATE_DIR, "default.j2")

    try:
        if os.path.exists(template_path):
            with open(template_path, 'r', encoding='utf-8') as f:
                template_content = f.read()
            return Template(template_content)

        if default_profile_path and os.path.exists(default_profile_path):
            with open(default_profile_path, 'r', encoding='utf-8') as f:
                template_content = f.read()
            return Template(template_content)

        if os.path.exists(default_global_path):
            with open(default_global_path, 'r', encoding='utf-8') as f:
                template_content = f.read()
            return Template(template_content)

        error_msg = _("Не найден файл шаблона {}").format(template_path)
        if logger:
            logger(error_msg, 'error')
        else:
            print(f"Ошибка: {error_msg}")
        return None

    except Exception as e:
        error_msg = _("Ошибка при загрузке шаблона {} для профиля {}: {}").format(template_name, profile, e)
        if logger:
            logger(error_msg, 'error')
        else:
            print(error_msg)
        return None

def apply_mapping(data, mapping, global_context):
    result = {}
    for key, value in mapping.items():
        if isinstance(value, str) and "{{" in value:
            # Это шаблон
            tmpl = Template(value)
            result[key] = tmpl.render(data=data, **global_context)
        elif isinstance(value, dict):
            result[key] = apply_mapping(data, value, global_context)
        else:
            result[key] = value
    return result


def open_template_editor(self):
    editor = tk.Toplevel(self)
    editor.title(_("Редактор шаблонов"))
    editor.geometry("800x600")

    # Выбор шаблона
    template_var = tk.StringVar()
    templates = [f for f in os.listdir("templates") if f.endswith(".j2")]
    combo = ttk.Combobox(editor, textvariable=template_var, values=templates)
    combo.pack(pady=5)

    text_area = tk.Text(editor, wrap=tk.WORD, font=("Consolas", 10))
    text_area.pack(expand=True, fill='both', padx=10, pady=5)

    preview = tk.Text(editor, height=6, state='disabled', bg="lightgray")
    preview.pack(fill='x', padx=10, pady=5)

    def load_template():
        name = template_var.get()
        if name and os.path.exists(f"templates/{name}"):
            with open(f"templates/{name}", 'r', encoding='utf-8') as f:
                text_area.delete(1.0, tk.END)
                text_area.insert(tk.END, f.read())

    def preview_template():
        try:
            tmpl = Template(text_area.get(1.0, tk.END))
            example_data = {"mission_name": "Бой у реки", "units": [{"name": "T-72"}]}
            result = tmpl.render(**example_data)
            preview.config(state='normal')
            preview.delete(1.0, tk.END)
            preview.insert(tk.END, result)
            preview.config(state='disabled')
        except Exception as e:
            preview.config(state='normal')
            preview.delete(1.0, tk.END)
            preview.insert(tk.END, f"Ошибка: {e}")
            preview.config(state='disabled')

    ttk.Button(editor, text=_("Загрузить"), command=load_template).pack(side='left', padx=10)
    ttk.Button(editor, text=_("Предпросмотр"), command=preview_template).pack(side='left')

# Использование
# template = load_template("dcs_reinforcement.j2")
# if template:
#     text = template.render(
#         mission_name="Атака на аэродром",
#         brief="Группа F-16 атакует цель в районе горы А.",
#         units=[{"name": "F-16C", "type": "Fighter"}],
#         donation={"username": "Viewer123", "amount": 500}
#     )